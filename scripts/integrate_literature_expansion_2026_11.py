"""Apply the reviewed November bibliography transaction to its exact baseline."""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys

try:
    from .curated_export import PaperIdentityCache, PaperIdentityIndex
    from .curated_papers import normalize_paper_draft
    from .curated_schema import PAPERS_COLUMNS, PAPER_TAXONOMY_COLUMNS, AUTHOR_INSTITUTION_MAPPING_COLUMNS
    from .migrate_systematic_gap_2026_10_03 import csv_delta_bytes
    from .paper_exclusions import normalized_title_year_key
    from .paper_links import normalize_doi
    from .title_normalization import canonical_paper_title
    from .venues import resolve_venue, read_venue_aliases
except ImportError:
    from curated_export import PaperIdentityCache, PaperIdentityIndex
    from curated_papers import normalize_paper_draft
    from curated_schema import PAPERS_COLUMNS, PAPER_TAXONOMY_COLUMNS, AUTHOR_INSTITUTION_MAPPING_COLUMNS
    from migrate_systematic_gap_2026_10_03 import csv_delta_bytes
    from paper_exclusions import normalized_title_year_key
    from paper_links import normalize_doi
    from title_normalization import canonical_paper_title
    from venues import resolve_venue, read_venue_aliases

ROOT = Path(__file__).resolve().parents[1]
BASE = 'fb650d87280571f7fcfd1986cb4d58bb20b5294f'
AUDIT = ROOT / 'data/processed/literature_expansion_2026_11'
CUR = ROOT / 'data/curated'
STAMP = '2026-11-28T00:00:00Z'


def original(path):
    return subprocess.check_output(['git', 'show', BASE + ':' + str(path.relative_to(ROOT))], cwd=ROOT)


def read_rows(content):
    return list(csv.DictReader(io.StringIO(content.decode(), newline='')))


def encoded(value):
    return (json.dumps(value, indent=2, ensure_ascii=False) + '\n').encode()


def apply(*, audit=None, predecessor=None):
    audit = AUDIT if audit is None else Path(audit)
    read_baseline = original
    versions = []
    version_path = CUR / 'publication_details.json'
    prior_versions = b''
    if predecessor is not None:
        def read_baseline(path):
            relative = path.relative_to(ROOT).as_posix()
            return subprocess.check_output(['git', 'show', f'{predecessor}:{relative}'], cwd=ROOT)
        prior_versions = read_baseline(version_path)
        versions = json.loads(prior_versions)

    papers_file = CUR / 'papers.csv'
    tax_file = CUR / 'paper_taxonomy.csv'
    mappings_file = CUR / 'author_institution_mappings.csv'
    sources = {p: read_baseline(p) for p in (papers_file, tax_file, mappings_file)}
    papers = {r['paper_id']: r for r in read_rows(sources[papers_file])}
    tax_rows = read_rows(sources[tax_file])
    tax_index = PaperIdentityIndex(tax_rows, PaperIdentityCache())
    public = json.loads(read_baseline(ROOT / 'web/data/public_preview_papers.json'))['records']
    pub_index = PaperIdentityIndex(public, PaperIdentityCache())
    institutions = read_rows(read_baseline(CUR / 'institutions.csv'))
    aliases = read_rows(read_baseline(CUR / 'institution_aliases.csv'))
    institution_names = {}
    for r in institutions:
        if r['institution_status'] == 'active':
            institution_names.setdefault(r['canonical_name'].casefold(), set()).add(r['institution_id'])
    active = {r['institution_id']:r for r in institutions if r['institution_status']=='active'}
    for r in aliases:
        if r.get('institution_id') in active and r.get('alias_name') and r.get('review_status')=='confirmed':
            institution_names.setdefault(r['alias_name'].casefold(),set()).add(r['institution_id'])
    adds = {p: [] for p in sources}
    edits = {p: [] for p in sources}
    receipt = []
    if predecessor is not None:
        try:
            from .audit_key_paper_coverage import PaperIndex
        except ImportError:
            from audit_key_paper_coverage import PaperIndex
        alias_indices = []
        for records in (public, list(papers.values())):
            index = PaperIndex(records)
            index.add_reviewed_publication_aliases(versions)
            alias_indices.append(index)
    venue_aliases = read_venue_aliases()
    for review in json.loads((audit/'reviewed_changes.json').read_bytes()):
        pid = review.get('record_id','')
        reviewed_at = review.get('reviewed_at', STAMP)
        old = papers.get(pid, {})
        ident = {'paper_id':pid, 'openalex_url':review.get('openalex_url',''), 'arxiv_id':review.get('arxiv_id','')}
        fields = dict(review['fields'])
        if fields.get('title'):
            fields['title'] = canonical_paper_title(fields['title'])
        if pid.startswith('openalex:W'):
            ident['openalex_url'] = 'https://openalex.org/' + pid.split(':')[1]
        if not pid:
            ident.update({k:fields[k] for k in ('title','year','doi') if fields.get(k)})
        matches = pub_index.matches(ident)
        new = not pid
        if len(matches)>1 or (new and matches) or (pid and not old and not matches):
            raise ValueError(f"Nonunique or missing paper identity {ident}")
        if predecessor is not None and new:
            for index in alias_indices:
                existing, _, conflict = index.match(ident)
                if existing is not None or conflict:
                    raise ValueError(f'Existing or ambiguous reviewed identity {ident}')
        before = matches[0] if matches else old
        if 'venue' in fields:
            venue = resolve_venue(fields['venue'],publication_type=fields['publication_type'],aliases=venue_aliases)
            if venue.ambiguity_status == 'resolved':
                fields.update(venue=venue.venue_name, venue_name=venue.venue_name, venue_id=venue.venue_id,
                              venue_acronym=venue.venue_acronym, venue_type=venue.venue_type)
            elif (venue.ambiguity_status == 'unmapped' and fields['publication_type'] == 'journal'
                  and review.get('verified_raw_journal', {}).get('name') == fields['venue']):
                # Preserve the publisher's journal text without registering an alias for other papers.
                fields['raw_venue'] = fields['venue']
            else:
                raise ValueError('Unconfirmed venue: '+fields['venue'])
            if venue.venue_type!='conference': fields['venue_track']=''
        if new:
            draft = normalize_paper_draft({**fields,**review['taxonomy'],'authors':review['authors'],'abstract':review['abstract'],'source_database':'arxiv' if fields['publication_type']=='preprint' else 'manual','review_status':'reviewed'})
            pid = review.get('reserved_id') or 'curated:'+hashlib.sha256(normalized_title_year_key(draft).encode()).hexdigest()[:20]
            ident = {'paper_id':pid,'arxiv_id':review.get('arxiv_id',''),'doi':fields.get('doi','')}
            row = {k:draft.get(k,'') for k in PAPERS_COLUMNS}
        else:
            row = dict(old)
        if new or (old and (predecessor is None or any(k in PAPERS_COLUMNS for k in fields))):
            row.update({k:str(v) for k,v in fields.items() if k in PAPERS_COLUMNS})
            row.update(paper_id=pid,updated_at=reviewed_at)
            if new: row['created_at']=reviewed_at
            if review.get('arxiv_id'): row['arxiv_id']=review['arxiv_id']
            prior = old.get('metadata_source','')
            row['metadata_source']='Primary-source review '+reviewed_at[:10]+': '+review['sources'][0]+('. Prior provenance: '+prior if prior else '')
            if new: adds[papers_file].append(row)
            else: edits[papers_file].append(dict(key='paper_id',identity=pid,before=old,after=row))
        tax = tax_index.matches(before or ident)
        if new:
            if tax: raise ValueError('Existing historical taxonomy identity: '+pid)
            t = {k:row.get(k,'') for k in PAPER_TAXONOMY_COLUMNS}
            t.update(taxonomy_id='paper_id:'+pid,taxonomy_status='reviewed',audited_at=reviewed_at)
            for dim in ('tasks','image_scopes','research_types'):
                t.update({dim+'_status':'reviewed',dim+'_evidence_source':'; '.join(review['sources']),dim+'_evidence_tier':review.get('evidence_tier','abstract'),dim+'_review_reason':('November primary-source review' if predecessor is None else 'Primary manuscript review'),dim+'_evidence_excerpt':review['scope_reason']})
            adds[tax_file].append(t)
        elif len(tax)==1:
            t=tax[0]; updated={**t,**{k:str(v) for k,v in fields.items() if k in ('title','doi','year')}}
            confirmation = review.get('task_confirmation')
            if confirmation:
                if confirmation['tasks'] != t['tasks'] or t['tasks'] != old['tasks']:
                    raise ValueError('Confirmation disagrees with existing taxonomy: '+pid)
                updated.update(tasks_status='reviewed', tasks_evidence_tier='full_text',
                               tasks_evidence_source=confirmation['source'], tasks_review_reason='T1 full-manuscript review',
                               tasks_evidence_excerpt=confirmation['reason'], audited_at=reviewed_at)
            if t!=updated: edits[tax_file].append(dict(key='taxonomy_id',identity=t['taxonomy_id'],before=t,after=updated))
        source_aff = review.get('affiliations',[])
        mapped = {}
        if new:
            for affiliation in source_aff:
                name=affiliation['institution']; ids=institution_names.get(name.casefold(),set())
                iid=affiliation.get('institution_id') or (next(iter(ids)) if len(ids)==1 else '')
                author=affiliation['author']
                if iid in active and author in review['authors']:
                    item=mapped.setdefault(iid,{'authors':[],'raw':[]})
                    if author not in item['authors']: item['authors'].append(author)
                    if name not in item['raw']: item['raw'].append(name)
            for order,(iid,item) in enumerate(mapped.items(),1):
                m=dict.fromkeys(AUTHOR_INSTITUTION_MAPPING_COLUMNS,'')
                m.update(mapping_id='mapping:'+hashlib.sha256((pid+'|'+iid).encode()).hexdigest()[:20],paper_id=pid,title=row['title'],year=row['year'],doi=row['doi'],institution=active[iid]['canonical_name'],institution_id=iid,institution_authors='; '.join(item['authors']),affiliation_order=str(order),raw_affiliation='; '.join(item['raw']),provenance_source='curated_import',mapping_status='active',created_at=reviewed_at,updated_at=reviewed_at)
                adds[mappings_file].append(m)
        version_fields = {k:v for k,v in fields.items() if k != 'raw_venue'}
        version_fields['publication_status'] = review['status']
        if review.get('arxiv_id'): version_fields['arxiv_id']=review['arxiv_id']
        if review.get('preprint_date'): version_fields['preprint_date']=review['preprint_date']
        if review.get('publication_date'): version_fields['publication_date']=review['publication_date']
        elif before.get('publication_type')=='preprint' and review['status']!='preprint': version_fields['publication_date']=''
        if review.get('track_detail'): version_fields['venue_track_detail']=review['track_detail']
        if 'year' in version_fields: version_fields['year']=int(version_fields['year'])
        fact=dict(identity={k:v for k,v in ident.items() if v},fields=version_fields,sources=review['sources'],known_dois=sorted({normalize_doi(x) for x in (fields.get('doi'),before.get('doi'),old.get('doi'),review.get('previous_doi'),'')}))
        previous_identity = {k: before[k] for k in ('title', 'doi')
                             if not new and before.get(k) and k in fields and before[k] != fields[k]}
        if previous_identity:
            fact['previous_identity'] = previous_identity
        versions.append(fact)
        receipt.append(dict(record_id=pid,candidate_id=review.get('candidate_id',''),added=new,title=fields.get('title') or before['title'],before={k:before.get(k) for k in version_fields},after=version_fields,mapped_institution_ids=list(mapped)))
    outputs={p:csv_delta_bytes(raw,adds[p],edits[p]) for p,raw in sources.items()}
    outputs[version_path] = encoded(versions)
    sources[version_path] = prior_versions
    if len({r['record_id'] for r in receipt})!=len(receipt): raise ValueError('Duplicate work in reviewed transaction')
    fingerprints=audit/'applied_hashes.json'
    prior=json.loads(fingerprints.read_bytes()) if fingerprints.exists() else {}
    for p,content in outputs.items():
        observed=p.read_bytes() if p.exists() else b''
        if observed not in (content,sources.get(p,b'')) and hashlib.sha256(observed).hexdigest()!=prior.get(p.name):
            raise ValueError(f'Independent local edits detected in {p}')
    for p,content in outputs.items(): p.write_bytes(content)
    fingerprints.write_bytes(encoded({p.name:hashlib.sha256(b).hexdigest() for p,b in outputs.items()}))
    (audit/'applied_changes.json').write_bytes(encoded(receipt))


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--audit', type=Path)
    parser.add_argument('--predecessor', help='Full commit of a previously reviewed release with publication details')
    args = parser.parse_args()
    if bool(args.audit) != bool(args.predecessor):
        parser.error('--audit and --predecessor must be specified together')
    apply(audit=args.audit, predecessor=args.predecessor)
