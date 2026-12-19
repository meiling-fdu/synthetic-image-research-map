import json
from pathlib import Path
import shutil
import subprocess

import pytest

from scripts.publication_details import apply_publication_details

ROOT = Path(__file__).resolve().parents[1]


def test_reviewed_acceptance_reaches_the_paper_and_its_marker(tmp_path):
    baseline = {'paper_id': 'curated:sample', 'arxiv_id': '2611.12345', 'publication_type': 'conference'}
    paper, marker = dict(baseline), dict(baseline, institution_id='test')
    facts = {'publication_status': 'accepted', 'year': 2027, 'preprint_date': '2026-11-12'}
    path = tmp_path / 'facts.json'
    path.write_text(json.dumps([{'identity': {'paper_id': baseline['paper_id']},
                                 'fields': facts, 'sources': ['https://wacv.thecvf.com/']}]))
    apply_publication_details([paper], [marker], path)
    for record in (paper, marker):
        assert record['publication_status'] == 'accepted'
        assert record['publication_year'] == 2027
        assert record['arxiv_id'] == baseline['arxiv_id']
    with pytest.raises(ValueError, match='Conflicting'):
        apply_publication_details([paper, dict(paper)], [], path)


def test_browser_filter_counts_year_sort_and_version_links():
    node = shutil.which('node')
    if not node:
        pytest.skip('Node is required for the browser helpers')
    app = (ROOT / 'web/app.js').read_text()
    def function(name):
        start = app.index('function ' + name + '(')
        return app[start:app.index('\n}',start)+2]
    code = '\n'.join(function(n) for n in ['isFormallyPublished', 'compareRecordsForSort', 'getRecordYear', 'compareTextValues'])
    subprocess.run([node, '-e', code + """
const assert = require('node:assert/strict');
const links = require('./web/paper_link_helpers.js');
const details = require('./web/paper_details_helpers.js');
const accepted = {publication_type:'conference', publication_status:'accepted', year:2027,
  paper_url:'https://openreview.net/forum?id=abc', arxiv_url:'https://arxiv.org/abs/2611.12345'};
const earlyAccess = {publication_type:'journal', publication_status:'published',year:2026};
const legacy = {publication_type:'conference', year:2024};
const preprint = {publication_type:'preprint', year:2025};
const corpus = [legacy, preprint, earlyAccess, accepted];
assert.deepEqual(corpus.filter(isFormallyPublished),[legacy,earlyAccess]);
assert.equal(corpus.sort((a,b)=>compareRecordsForSort(a,b,'year-desc'))[0],accepted);
assert.deepEqual(links.paperVersionLinks(accepted).map(x=>x.label),['Accepted','Preprint']);
assert.deepEqual(details.publicationMetadata(accepted,'WACV',2027),
                 {typeLabel:'Accepted · Conference', venue:'WACV',year:'2027'});
"""], cwd=ROOT, check=True)


@pytest.mark.parametrize('current', [
    {'doi': '10.1234/later-proceedings'},
    {'publication_status': 'published', 'paper_url': 'https://proceedings.mlr.press/example'},
])
def test_stale_acceptance_cannot_replace_new_publication_evidence(tmp_path, current):
    paper = {'paper_id': 'curated:example', **current}
    path = tmp_path / 'publication_details.json'
    path.write_text(json.dumps([{
        'identity': {'paper_id': paper['paper_id']},
        'fields': {'publication_status': 'accepted'},
        'known_dois': [''], 'sources': ['https://wacv.thecvf.com/'],
    }]))
    with pytest.raises(ValueError, match='New publication evidence'):
        apply_publication_details([paper], [], path)
    assert paper == {'paper_id': 'curated:example', **current}


def test_public_export_agrees_with_version_receipts_and_reported_totals():
    from collections import Counter
    from scripts.curated_export import PaperIdentityCache, PaperIdentityIndex

    papers = json.loads((ROOT / 'web/data/public_preview_papers.json').read_text())['records']
    markers = json.loads((ROOT / 'web/data/public_preview_map_data.json').read_text())['records']
    facts = json.loads((ROOT / 'data/curated/publication_details.json').read_text())
    stats = json.loads((ROOT / 'data/processed/literature_expansion_2026_11/final_statistics.json').read_text())
    assert stats['published'] == 584
    stats = json.loads((ROOT / 'data/processed/targeted_provenance_2026_12/final_statistics.json').read_text())
    cache = PaperIdentityCache()
    pi, mi = PaperIdentityIndex(papers, cache), PaperIdentityIndex(markers, cache)
    inventory = json.loads((ROOT / 'data/processed/literature_expansion_2026_11/reconciliation.json').read_text())
    nonpublic = {r['record_id'] for r in inventory if not r['public']}
    for entry in facts:
        matches = pi.matches(entry['identity'])
        if entry['identity'].get('paper_id') in nonpublic:
            assert matches == []
            continue
        assert len(matches) == 1
        paper = matches[0]
        for record in [paper, *mi.matches(paper)]:
            for field in ('publication_status', 'year', 'publication_date', 'preprint_date', 'venue_track', 'venue_track_detail', 'doi', 'arxiv_id'):
                if field in entry['fields']:
                    assert record[field] == entry['fields'][field]
            if entry['fields']['publication_status'] == 'accepted':
                if record.get('paper_url'):
                    assert record['paper_url'] in entry['sources']
                else:
                    # DeepfakeGenome has verified acceptance and a readable
                    # manuscript, but no verified formal proceedings URL.
                    assert record['paper_id'] == 'curated:22ed9c750bcf1ff3c80c'
                    assert record['arxiv_url'] in entry['sources']
                    assert 'https://neurips.cc/Downloads/2026' in entry['sources']
            if record.get('arxiv_id'):
                assert record['arxiv_url'].endswith('/' + record['arxiv_id'])
    def status_counts(records):
        return Counter(p.get('publication_status') or (
            'preprint' if p['publication_type'] == 'preprint' else 'published'
        ) for p in records)
    baseline = json.loads(subprocess.check_output([
        'git', 'show', 'a206dcf82773f54904c80de18ce161db78cfdcd0:web/data/public_preview_papers.json'
    ], cwd=ROOT))['records']
    predecessor = status_counts(baseline)
    assert predecessor == {'accepted': stats['accepted_without_proceedings'],
                           'published': stats['published'], 'preprint': stats['preprint']}
    assert sum(predecessor.values()) == stats['public_papers']
    from tests.release_candidate_successor import baseline_bytes, records, PAPERS
    states = status_counts(records(baseline_bytes(str(ROOT), PAPERS)))
    assert states - predecessor == {'accepted': 1, 'published': 2}
    assert not predecessor - states
    assert sum(states.values()) == len(baseline) + 3
    # Three published exclusions and one preprint upgraded to proceedings.
    from tests.seven_paper_live_expectations import STATUS_ADDITIONS
    assert status_counts(papers) == states + Counter(published=-2, preprint=-1) + Counter(STATUS_ADDITIONS)


def test_online_journal_date_and_later_issue_year_match_independent_evidence():
    from scripts.audit_paper_metadata_consistency import audit, INTENTIONAL_TRANSFORMATION
    from scripts.publication_details import is_formally_published

    release = ROOT / 'data/processed/literature_expansion_2026_11/format_and_coverage_validation.json'
    evidence = json.loads(release.read_text())['online_publication']
    paper, = [p for p in json.loads((ROOT / 'web/data/public_preview_papers.json').read_text())['records']
              if p.get('doi') == evidence['doi']]
    assert is_formally_published(paper)
    assert paper['publication_date'] == evidence['publisher_online_date']
    assert paper['year'] == evidence['issue']['published-print']['date-parts'][0][0]
    rows, stats = audit()
    row, = [r for r in rows if r['paper_id'] == evidence['record_id'] and r['field'] == 'publication_date']
    assert row['classification'] == INTENTIONAL_TRANSFORMATION
    from tests.november_live_expectations import PREDECESSOR_CORPUS_COUNTS
    from tests.seven_paper_live_expectations import STATUS_ADDITIONS
    assert stats['published_only_papers'] == PREDECESSOR_CORPUS_COUNTS['formal'] + 2 - 3 + 1 + STATUS_ADDITIONS['published']


def test_deepfakegenome_acceptance_has_manuscript_without_formal_proceedings():
    papers = json.loads((ROOT / 'web/data/public_preview_papers.json').read_text())['records']
    markers = json.loads((ROOT / 'web/data/public_preview_map_data.json').read_text())['records']
    pid = 'curated:22ed9c750bcf1ff3c80c'
    paper, = [row for row in papers if row.get('paper_id') == pid]
    related = [row for row in markers if row.get('paper_id') == pid]
    assert len(related) == 4
    for row in [paper, *related]:
        assert row['publication_status'] == 'accepted'
        assert row['publication_type'] == 'conference'
        assert row['arxiv_url'] == 'https://arxiv.org/abs/2611.06046'
        assert not row.get('paper_url') and not row.get('doi')
    from scripts.publication_details import is_formally_published
    assert not is_formally_published(paper)


@pytest.mark.parametrize('current', [
    {'publication_type': 'preprint'},
    {'publication_type': 'conference', 'publication_status': 'preprint'},
])
def test_unreviewed_preprint_cannot_gain_acceptance(tmp_path, current):
    paper = {'paper_id': 'curated:unreviewed', 'arxiv_id': '2611.12345', **current}
    path = tmp_path / 'publication_details.json'
    path.write_text('[]')
    apply_publication_details([paper], [], path)
    assert paper.get('publication_status') == current.get('publication_status')
    path.write_text(json.dumps([{'identity': {'paper_id': paper['paper_id']},
                                 'fields': {'publication_status': 'accepted'},
                                 'sources': ['https://arxiv.org/abs/2611.12345']}]))
    with pytest.raises(ValueError, match='reviewed acceptance source'):
        apply_publication_details([paper], [], path)
    assert paper.get('publication_status') == current.get('publication_status')
    path.write_text(json.dumps([{'identity': {'paper_id': paper['paper_id']},
                                 'fields': {'publication_status': 'accepted'},
                                 'sources': ['https://arxiv.org/abs/2611.12345',
                                             'https://wacv.thecvf.com/Conferences/2027/AcceptedPapers'],
                                 'acceptance_source': 'https://wacv.thecvf.com/Conferences/2027/AcceptedPapers'}]))
    apply_publication_details([paper], [], path)
    assert paper['publication_status'] == 'accepted'
