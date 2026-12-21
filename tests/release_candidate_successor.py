"""Authenticate the current release while retaining frozen remote-main predecessors.

This is a versioned successor for historical test routing. It never substitutes
current data for an earlier transaction; it verifies current bytes first, then
allows existing predecessor-specific tests to inspect their pinned revision.
"""
from collections import Counter,defaultdict
from functools import lru_cache
import csv,hashlib,io,json,re,subprocess
from pathlib import Path

MANIFEST = 'tests/fixtures/release_candidate_successor.json'
MANIFEST_SHA256 = 'c644d137796841bb0f6e90d5a8a664174c7419a11c1f6884b974668b92f52b28'
BASELINE = 'c3585347f94d2edc5496237744eb86c997559fbd'
REVIEW = 'data/curated/review_decisions.csv'
EXCLUSIONS = 'data/curated/paper_exclusions.csv'
PAPERS = 'web/data/public_preview_papers.json'
MAPS = 'web/data/public_preview_map_data.json'
TAXONOMY = 'data/curated/paper_taxonomy.csv'
ADMIN_JS = 'web/admin.js'
ADMIN_FIX_COMMIT = 'a2f8ba2cf55c48983560a2725e58acfdf03ca3d8'

def sha(raw):return hashlib.sha256(raw).hexdigest()
@lru_cache(maxsize=None)
def baseline_bytes(root,relative):
 return subprocess.check_output(['git','--no-optional-locks','show',BASELINE+':'+relative],cwd=root)
def rows(raw):return list(csv.DictReader(io.StringIO(raw.decode('utf-8-sig'),newline='')))
def records(raw):return json.loads(raw)['records']
def clean(value):return ' '.join(str(value or '').casefold().split())
def doi(value):return re.sub(r'^https?://(?:dx\.)?doi\.org/','',clean(value))
def paper_keys(record):
 return [('paper_id',clean(record.get('paper_id'))),('doi',doi(record.get('doi'))),
  ('openalex',clean(record.get('openalex_url'))),('arxiv',clean(record.get('arxiv_id'))),
  ('title_year',clean(record.get('title'))+'|'+clean(record.get('year') or record.get('publication_year'))),
  ('title',clean(record.get('title')))]
def unmatched_papers(before,after):
 index=defaultdict(list)
 for position,record in enumerate(after):
  for key,value in paper_keys(record):
   if value and value!='|':index[(key,value)].append(position)
 used=set();missing=[]
 for record in before:
  match=None
  for key,value in paper_keys(record):
   candidates=[n for n in index[(key,value)] if n not in used] if value and value!='|' else []
   if len(candidates)==1:match=candidates[0];break
  if match is None:missing.append(record)
  else:used.add(match)
 return missing,[record for n,record in enumerate(after) if n not in used]

def verify(root):
 root=Path(root).resolve()
 path=root/MANIFEST
 assert path.is_file() and not path.is_symlink(),'Missing release successor manifest'
 raw=path.read_bytes();assert sha(raw)==MANIFEST_SHA256,'Unreviewed release successor manifest'
 policy=json.loads(raw)
 assert policy['schema']=='curation_release_candidate_successor_v1' and policy['baseline_commit']==BASELINE
 assert subprocess.run(['git','merge-base','--is-ancestor',BASELINE,'HEAD'],cwd=root,capture_output=True).returncode==0
 from tests import ops_successor as ops
 # The original manifest remains authoritative for the published release.
 # Authenticate all successor files before reading a single predecessor operand.
 from tests.seven_paper_candidate_endpoint import BASELINE as literature_baseline
 live_ops = root == Path(__file__).resolve().parents[1] or (
  subprocess.check_output(['git','--no-optional-locks','rev-parse','HEAD'],cwd=root,text=True).strip()==literature_baseline
 )
 literature = ops.authenticate(root) if live_ops else None
 before={};current={}
 for relative,proof in policy['files'].items():
  path=root/relative
  assert path.is_file() and not path.is_symlink(),relative
  prior=baseline_bytes(str(root),relative)
  if live_ops and relative in ops.APPROVED:
   live=ops.published(root,relative)
  elif literature:
   from tests.seven_paper_candidate_endpoint import BASELINE as literature_baseline
   live=(subprocess.check_output(['git','--no-optional-locks','show',literature_baseline+':'+relative],cwd=root)
         if relative in literature['files'] else path.read_bytes())
  else:
   live=path.read_bytes()
  assert sha(prior)==proof['baseline_sha256'],'Changed remote predecessor: '+relative
  assert sha(live)==proof['candidate_sha256'],'Unauthorized current change: '+relative
  before[relative]=prior;current[relative]=live
 assert before[TAXONOMY]==current[TAXONOMY],'Remote taxonomy changed'
 assert current[ADMIN_JS]==subprocess.check_output(
  ['git','--no-optional-locks','show',ADMIN_FIX_COMMIT+':'+ADMIN_JS],cwd=root), 'Changed validated Admin fix'
 changed=set(subprocess.check_output(
  ['git','--no-optional-locks','diff','--name-only',BASELINE,'--','web'],cwd=root,text=True).splitlines())
 if literature:
  from tests.seven_paper_candidate_endpoint import PERFORMANCE_FILES
  # Only remove authenticated frontend files from this historical comparison.
  changed -= {path for path in PERFORMANCE_FILES if path.startswith('web/') and path in literature['files']}
 assert changed=={ADMIN_JS,PAPERS,MAPS},'Unexpected publication web changes'
 review=policy['review_decisions'];old=before[REVIEW];live=current[REVIEW]
 assert sha(old)==review['remote_sha256'] and sha(live)==review['candidate_sha256']
 assert live.startswith(old),'Changed original 180-decision prefix'
 assert len(rows(old))==review['remote_row_count']==180
 candidate_rows=rows(live);assert len(candidate_rows)==review['candidate_row_count']==204
 assert len({x['decision_id'] for x in candidate_rows})==204,'Duplicate review decision ID'
 expected_ids=review['local_only_ids']+[x['successor_id'] for x in review['conflict_successors']]+[review['deduplicated_exclusion_successor']['decision_id']]
 assert [x['decision_id'] for x in candidate_rows[180:]]==expected_ids,'Unexpected review successor order'
 assert sha(live[len(old):])==review['appended_rows_sha256'],'Changed review successor rows'
 scope=policy['scope_exclusions'];old_ex=before[EXCLUSIONS];new_ex=current[EXCLUSIONS]
 assert new_ex.startswith(old_ex),'Changed remote exclusion prefix'
 original_ex=rows(old_ex);candidate_ex=rows(new_ex)
 assert len(original_ex)==scope['remote_row_count']==107
 assert len(candidate_ex)==scope['candidate_row_count']==110
 assert [x['exclusion_id'] for x in candidate_ex[107:]]==scope['added_ids']
 assert len({x['exclusion_id'] for x in candidate_ex})==110
 assert all(x['is_active']=='true' for x in candidate_ex[107:])
 for later in scope['duplicate_ids_reconciled']:
  assert later['local_exclusion_id'] not in {x['exclusion_id'] for x in candidate_ex}
  assert later['remote_exclusion_id'] in {x['exclusion_id'] for x in original_ex}
  assert any(sha(x['review_note'].encode())==later['review_note_sha256']
             for x in candidate_rows[180:]),'Lost deduplicated exclusion evidence'
 deferred=review['deduplicated_exclusion_successor']
 new_decision=next(x for x in candidate_rows if x['decision_id']==deferred['decision_id'])
 assert new_decision['action']=='exclude_paper_scope' and new_decision['review_queue']=='other'
 assert sha(new_decision['review_note'].encode())==deferred['review_note_sha256']
 old_papers=records(before[PAPERS]);papers=records(current[PAPERS])
 missing,extra=unmatched_papers(old_papers,papers)
 public=policy['public']
 assert len(old_papers)==public['remote_papers']==709 and len(papers)==public['candidate_papers']==706
 assert not extra and sorted(x['title'] for x in missing)==sorted(public['removed_paper_titles']),'Unexpected public paper membership'
 old_maps=records(before[MAPS]);maps=records(current[MAPS])
 assert len(old_maps)==public['remote_markers']==1444 and len(maps)==public['candidate_markers']==1439
 old_ids={x['id'] for x in old_maps};new_ids={x['id'] for x in maps}
 assert len(old_ids)==len(old_maps) and len(new_ids)==len(maps)
 assert not new_ids-old_ids and sorted(old_ids-new_ids)==sorted(public['removed_marker_ids']),'Unexpected public marker identity'
 old_mapping={x['mapping_id'] for x in old_maps if x.get('mapping_id')}
 new_mapping={x['mapping_id'] for x in maps if x.get('mapping_id')}
 assert old_mapping==new_mapping and len(new_mapping)==public['public_mapping_ids']==1190,'Published mapping identity changed'
 targets=set(public['preserved_three_paper_ids'])
 for name in (PAPERS,MAPS):
  first=[x for x in records(before[name]) if x.get('paper_id') in targets]
  last=[x for x in records(current[name]) if x.get('paper_id') in targets]
  assert first==last,'Previously published three-paper record changed: '+name
 return {'files':policy['files'],'baseline':BASELINE,'candidate_review_rows':204,
  'public_papers':706,'public_markers':1439}

def current_successor(root):
 root=Path(root)
 from tests.seven_paper_candidate_endpoint import verify as literature_verify
 literature = literature_verify(root) if (root/'tests/fixtures/seven_paper_candidate_successor.json').exists() else None
 if (root/MANIFEST).exists():
  proof = verify(root)
  if root.resolve() == Path(__file__).resolve().parents[1] or (
   subprocess.check_output(['git','--no-optional-locks','rev-parse','HEAD'],cwd=root,text=True).strip()
   == 'c158068ae618a69aaf1f52de23ea17613faec80c'
  ):
   from tests.ops_successor import APPROVED
   for name, digest in APPROVED.items():
    proof['files'][name] = {'candidate_sha256': digest}
  if literature:
   proof['files'].update(literature['files'])
  return proof
 from tests.three_paper_candidate_endpoint import verify as three_paper_verify
 return three_paper_verify(root)


def reviewed_rows(root):
    """Read source spellings and verified author order before publication reconciliation."""
    return rows(subprocess.check_output([
        'git', 'show', '1205d4b314010ebeb1cdf0eddbc1dfbd5dec28ca:data/curated/papers.csv'
    ], cwd=root))


# Only reviewed source changes present in the two September inventories.
RELEASE_SOURCES = {
    'tests/test_public_preview_sync.py': 'b57777f5a6a988dceaebc19c81e0e7c0d15ff9471fb0b3ec9391d5d2f361d38c',
    'scripts/audit_public_institution_consistency.py': '5530159fd90792d38eb78500f46e9e9f96e8c9a06ad7a797323f64db68504783',
    'scripts/curated_export.py': '170129062bd00408a01e15791088eb08ddd915b769592d1d8e87354846f84087',
    'scripts/export_public_preview.py': '986afe4dd73a229481e10aef6382c9eb6b40249788ad98c1cae6c40709670f02',
    'scripts/report_public_relationship_location_completeness.py': '45f8c3a8f47d5701cd1be58d13eb72cb922a50c400579118d99f7633454c5d75',
    'scripts/serve_admin.py': 'cad20c14cb7e3ba69fb2d9ffd393648827bd829911c64502798b98b7e113f8ce',
    'scripts/venue_audit.py': '4a923daf21f60ef61a7b4b1c021a91448eacadf89f8577a0309886efb4c398e2',
    'tests/test_admin_paper_categories_frontend.py': '130dab62439b210d7e65fbffc260b5d5b0e2c31dc3e2d62640d297b598977387',
    'tests/test_admin_public_evidence_consistency.py': '5600786588d8b99146eb1011f903228b706af860c54eed9820ba34411e6d17b0',
    'tests/test_frontend_venue_filters.py': '63eaddb32fdb49944d9c4eecefaa3c51619f153c3f59a1384fed5c2573da85aa',
    'tests/test_paper_metadata_consistency_audit.py': '3ce3851e795efbd7769ca52152361790484d42adb717695138fdc4a81c697bcc',
    'tests/test_paper_metadata_editing.py': '4768ec1f3d030c6d8253b72d514b4c06cd4150ef220f3302cd3855cf57200fba',
    'tests/test_preliminary_institution_map_eligibility.py': 'c37ae851d4b30cc79741c3bd6abdd6692ebc875f44c0ab2b8f2f32d91e963681',
    'tests/test_public_institution_consistency.py': '058a39467440f1928dea0eec1ef6f67085c7bebe757460c293bca343c457fbf5',
    'tests/test_publication_venue_audit.py': '13a6ede64fde92ca69a4f5a3d1d1daa4e2d42ec66a0e786ebae066621cfa3fe4',
    'tests/test_repository_baseline.py': '6f142d75c7500c14318b2ba67256ea4b22fe59cb28e2265768742305747be306',
    'tests/test_title_normalization.py': 'a4535c1e900bd7e989775bc1eb0fd871a03b70593ede921583ded605c8061cb0',
}


def reviewed_sources(root):
    for relative, expected in RELEASE_SOURCES.items():
        path = Path(root) / relative
        if (relative in {'scripts/export_public_preview.py', 'tests/test_repository_baseline.py',
                         'tests/test_public_institution_consistency.py',
                         'tests/test_paper_metadata_consistency_audit.py'}
                and Path(root).resolve() == Path(__file__).resolve().parents[1]
                and (Path(root) / 'tests/fixtures/seven_paper_candidate_successor.json').exists()):
            # The historical sources remain pinned at c158068. Their live
            # successors include the candidate identity review and are
            # byte-authenticated before the older receipt is replayed.
            from tests.seven_paper_candidate_endpoint import BASELINE, verify as verify_literature
            old = subprocess.check_output(['git', '--no-optional-locks', 'show',
                                           BASELINE + ':' + relative], cwd=root)
            assert sha(old) == expected, relative
            proof = verify_literature(root)
            assert sha(path.read_bytes()) == proof['files'][relative]['candidate_sha256'], relative
            continue
        assert not path.is_symlink() and sha(path.read_bytes()) == expected, relative
    reviewed = dict(RELEASE_SOURCES)
    for relative, commit in (
        ('docs/data_schema.md', ADMIN_FIX_COMMIT),
        ('docs/data_collection.md', '0b931abebaff50ead3b6c85ad7a6538d94fa2041'),
    ):
        expected = subprocess.check_output(['git', 'show', commit + ':' + relative], cwd=root)
        path = Path(root) / relative
        assert not path.is_symlink() and path.read_bytes() == expected, relative
        reviewed[relative] = sha(expected)
    return reviewed
