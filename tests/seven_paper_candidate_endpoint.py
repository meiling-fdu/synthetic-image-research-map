"""Authenticate the scoped December literature candidate and its predecessor."""
from collections import Counter
import csv,hashlib,io,json,subprocess
import stat
from functools import lru_cache
from pathlib import Path

BASELINE='c158068ae618a69aaf1f52de23ea17613faec80c'
PUBLISHED_INTEGRATION = 'ee1c0757ded835b72ecddbd509faed5739acdb65'
MANIFEST='tests/fixtures/seven_paper_candidate_successor.json'
MANIFEST_SHA256='f17324a705b9a9509a686be0d73f422ef29841d76d7d59c9d9f92cc4e6927d19'
PAPERS=frozenset({'curated:aca41ddb71b6e72e7693','curated:30e9161b076c6588fae2','curated:6e0e6183190d2de7fb57','curated:c716a861cf2c9782a440'})
MAPPED=frozenset({'curated:aca41ddb71b6e72e7693','curated:30e9161b076c6588fae2'})
MAP_IDS=frozenset({'mapping:270803487bd9854f718a','mapping:6bbe649b3c525f6cac72','mapping:5a44f4b6b41966701be3','mapping:a9977adbe66e5136cfed'})
_SEMANTICS_VERIFIED=set()
# These new files have no predecessor bytes in the paired-file manifest.
# OPS sees them in its tracked diff now that the integration is committed.
INTEGRATION_ADDITIONS = (
    'docs/seven_paper_literature_integration_2026_12_19.md',
    'scripts/integrate_december_2026_attribution_papers.py',
    'scripts/integrate_december_2026_bibliography_papers.py',
    'scripts/seven_paper_scoped_export.py',
)
ALLOWED_CHANGED=frozenset({
 'data/curated/papers.csv','data/curated/paper_taxonomy.csv','data/curated/author_institution_mappings.csv',
 'data/curated/venue_aliases.csv','data/curated/publication_details.json',
 'web/data/public_preview_papers.json','web/data/public_preview_map_data.json',
 'docs/key_paper_coverage_report.md','docs/public_preview_report.md',
 *INTEGRATION_ADDITIONS,'tests/seven_paper_candidate_endpoint.py',
 'tests/fixtures/seven_paper_candidate_successor.json','tests/ops_successor.py',
 'tests/release_candidate_successor.py','tests/three_paper_historical_test_context.py','tests/conftest.py',
 'tests/test_seven_paper_candidate_endpoint.py',
 'tests/seven_paper_live_expectations.py','tests/test_repository_baseline.py',
 'tests/test_frontend_published_only_filter.py','tests/november_review_bindings.py',
 'tests/test_november_publication_versions.py','tests/test_paper_metadata_consistency_audit.py',
})

def sha(b):return hashlib.sha256(b).hexdigest()
def git(root,*args):return subprocess.check_output(['git','--no-optional-locks',*args],cwd=root)
@lru_cache(maxsize=None)
def baseline_bytes(root,path):
 # Git objects at the pinned commit are immutable; only live candidate files
 # need to be reread and rehashed on every authentication call.
 return git(root,'show',BASELINE+':'+path)
def rows(b):return list(csv.DictReader(io.StringIO(b.decode('utf-8-sig'))))
def records(b):return json.loads(b)['records']
def identity(r):return r.get('paper_id') or r.get('doi') or r.get('arxiv_id') or (r.get('title'),r.get('year') or r.get('publication_year'))
def relationship(r):return identity(r),r.get('institution_id'),r.get('location_id')

def verify_semantics(before,after,policy):
 assert before['data/curated/review_decisions.csv']==after['data/curated/review_decisions.csv'],'Changed historical review decisions'
 for name,number,key in [('papers.csv',4,'paper_id'),('paper_taxonomy.csv',4,'paper_id'),('author_institution_mappings.csv',4,'mapping_id'),('venue_aliases.csv',1,'venue_id')]:
  path='data/curated/'+name;old=rows(before[path]);new=rows(after[path])
  assert after[path].startswith(before[path]) and new[:len(old)]==old and len(new)-len(old)==number,path
  added=new[len(old):]
  if name=='author_institution_mappings.csv':assert {r['mapping_id'] for r in added}==MAP_IDS and {r['paper_id'] for r in added}==MAPPED
  elif name=='venue_aliases.csv':assert added[0]['venue_id']=='venue:iconip'
  else:assert {r['paper_id'] for r in added}==PAPERS
 facts=json.loads(after['data/curated/publication_details.json']);prior=json.loads(before['data/curated/publication_details.json'])
 assert facts[:len(prior)]==prior and len(facts)==len(prior)+1
 assert facts[-1]['identity']['paper_id']=='curated:c716a861cf2c9782a440' and facts[-1]['fields']['publication_status']=='accepted' and facts[-1]['acceptance_source']=='https://neurips.cc/Downloads/2026'
 for path,expected,ids,key in [('web/data/public_preview_papers.json',4,PAPERS,identity),('web/data/public_preview_map_data.json',4,MAPPED,relationship)]:
  old=records(before[path]);new=records(after[path]);oldkeys=Counter(map(key,old));newkeys=Counter(map(key,new))
  assert not oldkeys-newkeys,'Removed predecessor public record'
  added=newkeys-oldkeys
  assert sum(added.values())==expected and {k[0] if path.endswith('map_data.json') else k for k in added}==ids
  current={key(r):r for r in new}
  assert all(current[key(r)]==r for r in old),'Changed unrelated public record'
  assert {k:v for k,v in json.loads(before[path]).items() if k not in ('records','metadata')}=={k:v for k,v in json.loads(after[path]).items() if k not in ('records','metadata')},'Changed public header'
  a=json.loads(before[path])['metadata'];b=json.loads(after[path])['metadata']
  assert {k:v for k,v in a.items() if k!='public_preview_generated_at'}=={k:v for k,v in b.items() if k!='public_preview_generated_at'},'Changed public metadata'
 papers=records(after['web/data/public_preview_papers.json']);maps=records(after['web/data/public_preview_map_data.json'])
 assert len(papers)==710 and len(maps)==1444
 targets={r['paper_id']:r for r in papers if r.get('paper_id') in PAPERS};assert set(targets)==PAPERS
 assert targets['curated:c716a861cf2c9782a440']['publication_status']=='accepted'
 assert all(not targets[p].get('has_map_location') for p in PAPERS-MAPPED)
 assert {r['mapping_id'] for r in maps if r.get('paper_id') in MAPPED}==MAP_IDS
 assert len(rows(after['data/curated/review_decisions.csv']))==205

STAGING_DIR = 'data/processed/neurips_2026_targeted_gap_fill_2026_10/staged'
STAGING_INPUTS = frozenset(f'{STAGING_DIR}/{filename}' for filename in (
    'author_institution_mappings.csv', 'institution_location_review.csv',
    'institutions.csv', 'paper_taxonomy.csv', 'papers.csv',
))


@lru_cache(maxsize=None)
def restored_staging_inputs(root):
    """Read both historical authorities from the pinned predecessor Git tree."""
    preflight = 'data/processed/literature51_2026_10_16/followup/commit_preflight.json'
    inputs = json.loads(baseline_bytes(str(root), preflight))['reproduction_inputs']
    history = json.loads(baseline_bytes(str(root), 'data/raw/systematic_gap_migration_2026_10_03/baseline.json'))
    protected = history['protected_105'] | history['frozen_sha256']
    for name in STAGING_INPUTS:
        assert inputs[name]['kind'] == 'historical_protected_input', name
        assert inputs[name]['original_sha256'] == protected[name], name
    return {name: protected[name] for name in STAGING_INPUTS}


def verified_staging_paths(root):
    """Check materialized copies even when local Git exclusions hide them."""
    expected = restored_staging_inputs(root)
    assert not git(root, 'ls-files', '--cached', '--', *expected), 'Tracked historical staging input'
    directory = root
    for part in Path(STAGING_DIR).parts:
        directory /= part
        try:
            mode = directory.lstat().st_mode
        except FileNotFoundError:
            return set()  # Historical replays may omit restoration entirely.
        assert stat.S_ISDIR(mode), f'Invalid fixture directory: {directory}'

    verified = set()
    for name, digest in expected.items():
        path = root / name
        try:
            mode = path.lstat().st_mode
        except FileNotFoundError:
            continue
        assert stat.S_ISREG(mode) and sha(path.read_bytes()) == digest, (
            'Invalid restored literature fixture: ' + name)
        verified.add(name)
    return verified


@lru_cache(maxsize=None)
def published_digest(root, name):
    return sha(git(root, 'show', PUBLISHED_INTEGRATION + ':' + name))


def verify(root):
 root=Path(root).resolve();raw=(root/MANIFEST).read_bytes();assert sha(raw)==MANIFEST_SHA256,'Changed literature successor evidence'
 policy=json.loads(raw);assert policy['schema']=='december-literature-successor-v1' and policy['baseline_commit']==BASELINE
 changed=set(git(root,'diff','--name-only',BASELINE).decode().splitlines())
 generated_reports={'ci-results/pytest.xml','ci-results/fr3-policy.json'}
 restored = verified_staging_paths(root)
 changed.update(name for name in git(root,'ls-files','--others','--exclude-standard').decode().splitlines()
                if name not in generated_reports and name not in restored)
 performance = verify_performance_scope(root, changed)
 assert git(root,'rev-parse',BASELINE+'^{tree}').decode().strip()==policy['baseline_tree']
 git(root,'merge-base','--is-ancestor',BASELINE,'HEAD')
 assert set(policy['paper_ids'])==PAPERS and set(policy['mapping_ids'])==MAP_IDS
 before={};after={}
 for path,proof in policy['files'].items():
  live=root/path;assert live.is_file() and not live.is_symlink(),path
  before[path]=baseline_bytes(str(root),path);after[path]=live.read_bytes()
  if path in COUNTRY_FILES and path in performance:
   # The replay can be a clean Phase 4A clone. Use the digest selected
   # by the verified commit and complete changed-file inventory above.
   assert sha(after[path]) == performance[path], 'Unauthorized current change: ' + path
   after[path] = phase_35_bytes(str(root), path)
  elif path in performance:
   assert path == 'tests/november_review_bindings.py'
   after[path] = performance_predecessor(root, path)
  assert sha(before[path])==proof['baseline_sha256'],'Changed predecessor Git object: '+path
  assert sha(after[path])==proof['candidate_sha256'],'Unauthorized current change: '+path
 # Every call rehashes live bytes. Immutable Git operands and parsed semantics
 # need only be checked once for that exact authenticated byte signature.
 signature=(str(root),sha(raw),tuple((path,proof['candidate_sha256']) for path,proof in policy['files'].items()))
 if signature not in _SEMANTICS_VERIFIED:
  verify_semantics(before,after,policy)
  _SEMANTICS_VERIFIED.add(signature)
 # Extend the returned proof only after verifying the original manifest.
 for name in INTEGRATION_ADDITIONS:
  path = root / name
  digest = published_digest(root, name)
  assert path.is_file() and path.resolve() == path and sha(path.read_bytes()) == digest, (
      'Unauthorized current change: ' + name)
  policy['files'][name] = {'candidate_sha256': digest}
 for name, digest in performance.items():
  if name in COUNTRY_FILES and name in policy['files']:
   policy['files'][name]['candidate_sha256'] = digest
  else:
   policy['files'].setdefault(name, {'candidate_sha256': digest})
 return policy


# Public performance successor
PERFORMANCE_BASE = "85a13685798cb7c7476f08a50269c3c204b39dc7"
PHASE_TWO_FILES = {
    "index.html": "41c333879a168af828b4f3a6fd4f9ca097b7000ee763238a5c53791b8b8eda9a",
    "scripts/build_public_site.py": "dc9d06181324b9b980245e99679c309a80be57b66c20150567c4f7f3d19bbf3a",
    "scripts/version_public_assets.py": "79e8fe9f822ce1b568b89a3caed15c2f7b2047783ae527e817019021f36d15de",
    "tests/conftest.py": "fb67728fdbfe5b7cd2b4e04057bc8b75ff4f3d170d1415acdb4730812cce91a3",
    "tests/november_review_bindings.py": "75ad801452b8bb56123e1a3fb021d8a1befba7e73a6ba938d097ac9d4a466842",
    "tests/public_performance_benchmark.cjs": "13a22cdf7b5ecb355ee4fc4fbe6bcfbb4c81e798a102cb76e96ce8c6f7519b4d",
    "tests/public_performance_browser.cjs": "4cd6f9dc3d9a2f74178b48fb9a2965e92d457e95366587761539855603471bf5",
    "tests/release_candidate_successor.py": "5dd14823cea7f03f5fbd1e6c63f8e95822dcd7ab9f54933e9f237ad73ff6591d",
    "tests/test_frontend_desktop_audit.py": "b3f80301b74368ae370868d5514e3d8fade72138f5e2c354f3063a930e67c4be",
    "tests/test_frontend_filter_terminology.py": "85f94835aaf017022c5bad886ec884256144f445ba7338f729a3b5b9ff7d3568",
    "tests/test_frontend_interaction_model.py": "6c65b563e032d109568c0019a6c33fb30fce7675a7883c8804b2f57769504faa",
    "tests/test_frontend_keyword_suggestions.py": "758ef3983e33daf0526c0bce420ba55aff4ccf5b71958e577723e61a7d074c4e",
    "tests/test_frontend_leaflet_assets.py": "82054e61797d730dd7e8ad6b86f7184ba4d620a7a121249e429eb8c2e5da750c",
    "tests/test_frontend_marker_sizing.py": "c90a938a43b575da41c7493f2ead41dbdb639f1bc318818b7ecfc27a2b5e5339",
    "tests/test_frontend_performance.py": "cf491410890502fd3e6b010ed67ab9cf42c948f64ea6c880c1c35f6e01d8a4b5",
    "tests/test_frontend_result_cards.py": "b8ceb9b08a4055a2572651b961e883422951a573ce3de0eaba833aac29b842b5",
    "web/app.js": "dd90927b9c03714cc43f07a6573eac37ff17127c74da4c79d6fa84af2f949237",
    "web/assets/mark-216.webp": "2bfec8c53cc9d3f3a829c8ae63d36144897a31acb77039c60049a99ca569bf72",
    "web/assets/mark-96.webp": "60711f44138a280e3f48588e24d6f85bc3110909815e69cb1fd7bc3bf0d0f9a8",
    "web/index.html": "88f6b9fc1673b9c589d21838d6399bf6b4d3cd7fff0546fb136ec19897e7384e",
    "web/methodology.html": "d755202c349c2c8dcf6f45d17d4fd4904dd5c31fd04b0f2183b267525ff8c94f",
    "web/style.css": "d3e22908a88739cf808a71e2e07451287bcd4367ad560ca0d3f0f7ab2acb5bac",
    "web/vendor/leaflet-1.9.4/LICENSE": "53e8dc25862014e4324741ca18fbe3611e11d42ef69f59f86ea8c5389647d4cb",
    "web/vendor/leaflet-1.9.4/images/layers-2x.png": "066daca850d8ffbef007af00b06eac0015728dee279c51f3cb6c716df7c42edf",
    "web/vendor/leaflet-1.9.4/images/layers.png": "1dbbe9d028e292f36fcba8f8b3a28d5e8932754fc2215b9ac69e4cdecf5107c6",
    "web/vendor/leaflet-1.9.4/images/marker-icon-2x.png": "00179c4c1ee830d3a108412ae0d294f55776cfeb085c60129a39aa6fc4ae2528",
    "web/vendor/leaflet-1.9.4/images/marker-icon.png": "574c3a5cca85f4114085b6841596d62f00d7c892c7b03f28cbfa301deb1dc437",
    "web/vendor/leaflet-1.9.4/images/marker-shadow.png": "264f5c640339f042dd729062cfc04c17f8ea0f29882b538e3848ed8f10edb4da",
    "web/vendor/leaflet-1.9.4/leaflet.css": "a7837102824184820dfa198d1ebcd109ff6d0ff9a2672a074b9a1b4d147d04c6",
    "web/vendor/leaflet-1.9.4/leaflet.js": "db49d009c841f5ca34a888c96511ae936fd9f5533e90d8b2c4d57596f4e5641a",
}


# The local clone tests also exercise the exact, published Phase 2 checkout.
PHASE_TWO = "6acbeb35f7a69849ab0b43dd342e683b7f643126"
PHASE_THREE_FILES = {
    **PHASE_TWO_FILES,
    "docs/public_runtime.md": "1442b1e16af73adac26dc239d8e22c3cf2b85c34699732cad6b1da40e75bd97b",
    "index.html": "9ac832485488ce2a1c6d6d4dd3c7e3af53e3ba39743b15e34b5f8bf71d376ad1",
    "scripts/build_public_site.py": "942593dc6c4a1c8357e7951dd9c9afb9d1e2f39d0f106ab961524a195162d3ef",
    "scripts/public_runtime.py": "aee6431c8bd59ee3c6e1abcfcea5ce09874f10e6b3d6b2dbdfee3aa8ae954482",
    "scripts/version_public_assets.py": "3f8b54f5d1cb5f5d0c72736f8e9e2e94795e801fadf3b3eb851ecec3142440ee",
    "tests/conftest.py": "f126ac1a0710efa0920c4597a769d6bd04c011183bd01afc2dd22b4354ec7450",
    "tests/public_performance_benchmark.cjs": "b84b0511ed0c1494b9a435230e8e02021ebe0407562ff20f92fc546d5b4177fa",
    "tests/public_performance_browser.cjs": "94b0985077b5bf136ff717c514506b2e7de8dc83ac70dd495b31739b96352f91",
    "tests/test_public_runtime.py": "d07c0fed17c106664c0c07bcfa5ec5cf23cba8d01582f002a5d1ac130371b164",
    "tests/test_public_site.py": "7aef4a112c320349836899d35bdf36a984b9aa79c9fbaf6cc90a3bcf9495bea8",
    "web/app.js": "088d5e6a17dbd7bcab36b9eb89a68d02cddbc6122089c650207fac862565715f",
    "web/index.html": "84016373d9423075247758c0ae036c8eda2180e8191ad1c70d7e6730313353d7",
    "web/methodology.html": "e169574d244fe6e65580f40b19af38a8a9ded432fbe4fd47f40f44e369400e63",
}


PHASE_THREE = "02b1475863ad7a7a267acd5bfbe4460ef698127c"
PHASE_35_FILES = {
    **PHASE_THREE_FILES,
    "docs/public_runtime.md": "4203896d1a27aa37dcabdaaa0b270dbcb8c5d71bdfaea0458f289828169f058a",
    "scripts/build_public_site.py": "39114d3fe88546fe2904c51ceb8365444fafb693f823e7d8b0d10e011b12337f",
    "scripts/public_runtime.py": "290433568cb0829cd87aeebcdd49c7d82ed82be4706431e9feb78445751c1f83",
    "tests/public_performance_benchmark.cjs": "e5b8ce20e13573442e3a48317f691c31674a46fb5733fdff8f2ff3b9c5780f4c",
    "tests/public_performance_browser.cjs": "69c02be858d59cc2ac9f19e00a6e5673d0e5ceb34f2caa4f34abd10aee0111ae",
    "tests/test_critical_loading.py": "69ccfdb59ee9151743cdec3ce644dbec8f8c3f8232644124cf29be9cf1e13d1d",
    "tests/test_public_site.py": "88dd9832ca5d1d9e1e1e17befd56a34ac59801c57b5544c93891a8ccf60b3cb8",
    "web/app.js": "66a387e406f2debc6ad226e5bf678dacaf31800e6282c75bb5b11a12fd858df6",
    "web/index.html": "c5d3fc1a1fc4619aadcf4b1fc3242a1dc6fd8a6b38dbc5e8aa0d0852067ff758",
}


PHASE_35 = "f9cb1abdeda6ba61eb68346f30b2b9c0a7517b4f"
PHASE_4A_FILES = {
    "data/curated/institution_location_audit_log.csv": "29e126593a943115959266e0c9a4090e3eac492ef12fe4baa5c6fcf10d7fa360",
    "data/curated/institution_locations.csv": "d7d86449a7980e2af2831427ad21e1611e70de271b01a47dccca877cb80a5387",
    "docs/key_paper_coverage_report.md": "ce0a9a9a391f931dbb6da02a5e6da3822ddf15db018e972c6f82fcad29569565",
    "docs/public_preview_report.md": "6aa3f1f457b1eda483f24e71449c42d8c5708a721a1266b660b0aa9dcef49c8f",
    "scripts/country_normalization.py": "bcaedb436336f4bc491c099f0790393c6195226e31127efb39abd5d1880e453d",
    "scripts/report_public_preview.py": "72cb5ea5d7be72f6a4db19f2d07e70c4f91b930d30dc2fab87fa7844178ad789",
    "scripts/validate_curated_database.py": "0c7c00265a509fd865c77d4bc6f9c5d43b11d08ba6b8dc908bc929cbf855499c",
    "scripts/validate_public_preview.py": "3b2cb5f0728e39764db286f1844438b3d02ec47b2628b9b9e0f77f6f259acd96",
    "tests/conftest.py": "c89f89addb002debb05eca944dedd902894dff63206abdbb84a35fde0012ad26",
    "tests/november_publication_endpoint.py": "3d9b78a4f45a9b3856e07c2d1e2d5e1fe6224232c4d7aa2f4195474548c4f5b5",
    "tests/release_candidate_successor.py": "e69827f322f16909e23319c72be7dcbc82d1be4f3a0d2420072f00b9baa4081c",
    "tests/test_country_identity.py": "d99e2a2a2a4808645625b1d43878892b76f894a4acdccba414c240c3570fcbf8",
    "tests/test_public_institution_consistency.py": "66a7839a06c5fa949335cdd5e40c8cd8f6fccc5936a8ba02f05676de0b71f10c",
    "tests/test_seven_paper_candidate_endpoint.py": "9cf30452047c663ad51da04743381d51e86246c11512f211f6bcb9680f3d26df",
    "web/app.js": "619f1fa898d64a1dae8c59ffd96905c64bb234e0667d0ed49776f2aa4cc75ee9",
    "web/data/public_preview_map_data.json": "e4d897bd08c6d8741edeab9fa5a638414f5564e1d2e27174de0243aee286fbcd",
    "web/data/public_preview_papers.json": "2cf14a73825f55a34f672426e5cc4139256a695a0b399f7021ac4738399e1776",
    "web/index.html": "4e13f7601ad56422900cb4030ce36b6a442d2c020b1fb2300a0bbb159c97a50c",
}
PHASE_4A = "be4d775239016dbd94df31caf6e22d46be4ced0e"
IDENTITY_FILES = {
    "data/curated/institution_audit_log.csv": "a50d3683d41cb2bb96a264c2efa760368bcb9dcac9447bd8010214961f14d267",
    "docs/key_paper_coverage_report.md": "a42f08cb6695a41113be2f43da2c4a023ace5472b8260956d6eef15f4b10e7fe",
    "docs/public_preview_report.md": "f88f60d144e3978b16a37900260f0699ff4c6f08402d97520ea22eace295866c",
    "scripts/candidate_identity.py": "45b5532b5921a3cc0a1e8632acd66dbbc7787d8300ffb0d048f6c555f27916c1",
    "scripts/export_public_preview.py": "2e0284ec575ccd068542ad31a254aec33aba8f3f7406a692795cec6c1590928d",
    "scripts/validate_curated_database.py": "8ae3a43756aba0f5700bc4c87facd8b7005ed9e74d299112d0a7cee94ffa5a5c",
    "tests/conftest.py": "976be8aa86779fd1ae77ab1467cb72b2298de7d79cf864f9903080bb200397a3",
    "tests/release_candidate_successor.py": "27d16e15d68d5843afc4f1554b79f892a0c6c190c0889c496fbec0176f19d682",
    "tests/test_candidate_affiliation_identity.py": "67e6a54899d2db6f792dae02dedafbbbf228ee209c17623a753b30b8814d223b",
    "web/app.js": "8c0c0b0d951741ff63d03d43a81c1081e3db817e29a485e0d3fdd33bd08a7a50",
    "web/data/public_preview_map_data.json": "b6f2a88dc8f2bd61807c8128ec62557d8f2824d363264ce471cb9910add5013c",
    "web/data/public_preview_papers.json": "406404cae3769b244e48c62c1cf6dce43b40776f3d9bb89ad077c24d6792ff39",
    "web/index.html": "7ceaa2eb1739707dd79fa5e682b46abf65a0c66d6623df714a935816739b1a98",
}
# Keep the country predecessor independently replayable. Identity successor
# files use the same checked path to the earlier historical operands.
PHASE_4B1 = "cdffebc4a2b6253b78058e4f065a22beea15f35d"
AFFILIATION_FILES = {
    "data/curated/author_institution_mappings.csv": "f65c70e43eda67aeb6b193dbd9c2eecbabeb57821d1bdfce21c198de607fe9e0",
    "data/curated/institution_location_review.csv": "2e11e9f57f3a5c5273462b242a72f388c32b06a15a363342308e0904a2fb4fba",
    "data/curated/institution_locations.csv": "decf9811e2ee16a9f11ed17028df63adf364b2ca42bfe6f83ac68a91638ad984",
    "data/curated/institutions.csv": "1575faab4584353a18fcf4c5414cea010d68ee70a84d2d82dbf1d03affb6e748",
    "data/processed/key_paper_coverage_report.csv": "cf6956c55cd632b5f0b5e63c171094128703af28eebba6af09d01a625c8146da",
    "docs/key_paper_coverage_report.md": "dd345b0bab6ff04780fb49cfa9b7f3a34eb2bb0a67981b8362824d72277c0ef4",
    "docs/public_preview_report.md": "f986467614f80b6d5edd9085b97546d64e78af928c4039615ae6544a6b0cd230",
    "tests/conftest.py": "b15c6904195cc45ceb967ab994d037ca21c0007de08668caa0b8e9578fdff2b4",
    "tests/public_performance_browser.cjs": "68ae96ab96c5cad6deeb1814a41611b2df04976f3fd59bd764748bc56a2198ee",
    "tests/seven_paper_live_expectations.py": "af7cec690499a8cf9c6cf0541aabbc0289fcb228efec2bd118ffcfb66052a161",
    "tests/test_manual_location_audit_20260827.py": "b9bada46807ef608083c3c38a4cdecaa1484660f951bf9637bd5937e4091cc64",
    "tests/test_primary_paper_curation.py": "96f50648c7b143476138073b78b0f6b3cbbb66e23a67ca782e993ffcf1a8862c",
    "tests/test_public_runtime.py": "67842e698f4a471753d05ff2ba05e4c7368728e1d9ce28875f13b7c26074a9c4",
    "tests/test_verified_affiliations.py": "b8990ad6f9e4fc9c5ee15c63855a9bc98707de66c95658828d69288e29dea0c5",
    "web/data/public_preview_map_data.json": "a8dfd33552203fb90642bfec3949dfbd70d83ebb2dc2afd8c262dec8a10278f7",
    "web/data/public_preview_papers.json": "7e6b6c9360050875ec62db262e7924790b15d2b7610f9c0865b412a785d89f68",
}
PHASE_4B3A = "d4558ccc393ac06afedceda6000821285e8acbda"
REDIRECT_FILES = {
    "web/index.html": "31fe82f21ae696438612da4fbb1e94006b6bf5b3885bea215c8f05e63cb3ede9",
    "tests/test_candidate_affiliation_identity.py": "1651b5f7d35b73a50fb1bd113591de20531dbeba7c69b17e2b88dd5fcd65a56c",
    "docs/key_paper_coverage_report.md": "6ace6a93ae810091a30bd2b9c749a45708f67e869c350a5d3e74b978b08ba364",
    "docs/public_preview_report.md": "ae34aba075f2e4d30036cf04d85549e5b9ed258780d9404a1ade4680e55a0d5a",
    "scripts/export_public_preview.py": "fe0b0eebb043df4459d02c17d16d7b5189d2b5a692ffd77ff70d3e1ea4fc00fd",
    "tests/identity_browser.cjs": "dc29eb9e3cd63a803af085c7b13456ce4e9edfaf72f25546dfbbe1411d39373c",
    "tests/test_frontend_url_state.py": "b8ca8fdd002c2668eaa97c47d3a826dee6e9777b214c5eeb2915259bf17b647b",
    "tests/test_registry_redirects.py": "2a97f6a7eb455f5a94da6cc9f212ebbd1065bd2f356243ed6165175f2fe17d34",
    "web/app.js": "9c6a1c6460bef35ffde575d1f363db612811e8e44d058637307d7f3359de8fd0",
    "web/data/public_preview_map_data.json": "627d9de4be295c9cf1fd4e6a14ae7edb234275b11423fb4afe8e000ba77c74b6",
    "web/data/public_preview_papers.json": "ee720f0b99e4958244a99509d1f448437406254543cc8f4c6239e1fcca17b840",
}
SORBONNE = "975a8f4042280e2864c1cb1f7805c0b15784e5ea"
AMITY_FILES = {
    "data/curated/author_institution_mappings.csv": "af5c87735ca25eda4e0dda1d9caf75bd6e76ec77930810c502552fffd3feacbe",
    "data/curated/institution_audit_log.csv": "e06632921945f48fd27cae7f6a3e97ce0b89f2975cf220f389e19a58d18a4366",
    "data/curated/institution_location_audit_log.csv": "7d15bb71400b3670fa4954d2eefadfd84ae79f44082326c4ed67210ec7915985",
    "data/curated/institution_location_review.csv": "2d625dcf26b9d06c7ea8881129b2f9d3c31d5bc19a1f21360c29f2649167aaac",
    "data/curated/institution_locations.csv": "19918b66427342d79065959bae6358a8fb388a962e5f5239895f4ff524d62ddb",
    "data/curated/institutions.csv": "88d3fcf3f92e7b122c6045eeafb9c73a49a6665730ec0f1b18a2ece897a8715b",
    "docs/key_paper_coverage_report.md": "3f926edb5c481741ed5ea1eeed8937e76805aee18ad935472f8a3a5053f35bcc",
    "docs/public_preview_report.md": "2150c3a21610833586238333959499dffc689ea3e37f7fb8492ed299f9a62dde",
    "scripts/candidate_identity.py": "afcc0f4874c49c08e8bc9ea3bfd1792dd2e460fcd14ada122f8385bcef15061f",
    "scripts/export_public_preview.py": "5e45e17eeec149f79de2615cb5f46d6f99585ef6ed242286d389598652a6d0e7",
    "tests/identity_browser.cjs": "531e143e9fd9ba5bc3bf31690cac154f650ed78cc4ca1baf90aa16fdbc162e4d",
    "tests/seven_paper_live_expectations.py": "a69334e5891ec7c22b5a99634b9861191c26892895dcd835d4a0f58b73f60b29",
    "tests/test_amity_identity.py": "6b30d58bc442869628bd55d03ae48e02f27585baeae998e7de70e2d3c72d64b1",
    "tests/test_manual_location_audit_20260827.py": "d95bab31b12f65100a48ed8b64bf363fb49aec6971849176b66af0cf4e3a3b9f",
    "tests/test_verified_affiliations.py": "dbf94c91b8dd986aced7c4697028b858b04aee6577c94cee2de01826b4db2dc7",
    "web/app.js": "3f0141419eb330610385f176a831a1fce6d72dded2f1e15136291f5e54deeba9",
    "web/data/public_preview_map_data.json": "43144a4c9db89d8eaa5b435c9513e72ce1b14eff9edda541e82c24efcf183c90",
    "web/data/public_preview_papers.json": "6442b7de55223aa20d89e23e8c82853160d6e93c37211a1ad01943692f08afc9",
    "web/index.html": "584ff36a186dff54ad39ac2b5590a7c19a5f58f0d14560fa93e64cec64b76a83",
}
PHASE_4B3B = "f239a36389698de52459eee5875111a23d4350d4"
REVIEW_FILES = {
    "data/curated/institution_aliases.csv": "de66114e79d2bd4690642b049e4269faacbcc24cec9123bb642882615bf82e6a",
    "data/curated/institution_audit_log.csv": "b959ae9b3b819470bc7356a29631428c74feb9ba2ab1ca183b35acb8348d4aae",
    "data/curated/institutions.csv": "1bccf9364742bef2657c46c78070046d6947c05e0281671068d29c2ee117537f",
    "data/processed/key_paper_coverage_report.csv": "ea688a8d6f3beb6fb80d97e18a631b762d83e8cbba1ce242540208d4f6a120e9",
    "docs/key_paper_coverage_report.md": "104ef3db2c9cfbc334ae50326f89bad4fd36294bcad4be43133841d996cd94b1",
    "docs/public_preview_report.md": "9ccd738a19f6946a828fc608f607f9c69ffcb1872c2bb4fb38e11380b67683e9",
    "scripts/candidate_identity.py": "2c5498a4204ad2709d3559d6eca238cafe3e8859c682bf5702af589f76fee3a6",
    "scripts/curated_institutions.py": "39cd02f622e54a597a956e1f41965c92dd41b6a21f2cb5c4005615b49b078d34",
    "scripts/export_public_preview.py": "40fd15e4767092cc4bacd0c7f16386655fbd4c2da3963f28004784e092bcf269",
    "scripts/public_export_guard.py": "cca5ade393848b35a7fdc55b1c7ea3a293b3800936a331c953204e8d6ed704a5",
    "scripts/validate_curated_database.py": "5ad60a1a2d802e507f3786a6aad880d69a9bdd40420e8393332336cd6b1d714c",
    "tests/conftest.py": "c92ab39a0afc069955ae2b270379f24d9758c3237257589357e9f8b71de0766b",
    "tests/seven_paper_live_expectations.py": "ca1183735e661873e4bf1aca119e77252ed6343b5177ac5e2451a6771af9f814",
    "tests/test_frontend_keyword_suggestions.py": "ff765e2f84f754a6654216243013a9a90b5c96372da53f6e1c2c108e446486a4",
    "tests/test_scoped_candidate_reviews.py": "b21e83531832bc887c7cb7dcf50f5763fedced2f16148bc4b979b1c9781c2302",
    "tests/test_verified_affiliations.py": "eea9acf0df7ca25ec9e27ebc43009985a0ca82d9c27e171a682742d0d85c7d05",
    "web/app.js": "789851ea7effd3fad411f7f0c2ce9001366e21b255dc266d8dbdfc4af1e41e1c",
    "web/data/public_preview_map_data.json": "fad399928549c609e5514108167f9b73ff3af3e340a8eaee7c20033c50f3ebf9",
    "web/data/public_preview_papers.json": "14a17603ae36fcff0787167484a44ef77162bda7136df0e638a80734857649ff",
    "web/index.html": "41ae55c1ce21ce5fb9d8dbd60c28b1e750ac8ff2fd32e8b10b5238ed275fe9bf",
    "web/keyword_suggestions.js": "90b3f0ef09a43d6f10a9d9d74ee6c7b04333003086f7ef5febbb47e1a643e30c",
}
# The institution and artwork releases share the Amity parent. The merged
# header keeps the artwork and both institution script version references.
INSTITUTION_RELEASE = "eb6b1b0945e82188cf6fbe1c1c8dfc6b0f4cb031"
ARTWORK_FILES = {
    "index.html": "1bba42964c47da90c270483e2972ca22692d8531f1cf153f8ddf926beefa2633",
    "web/assets/mark-216.webp": "88583626523de450641db2e479811b7342d1ebb46b0107e2b1f7e4866018f6f4",
    "web/assets/mark-96.webp": "bcb5ed863768c40fc78456c8e68a4630687954910cfd67d05da798b9aff5ba15",
    "web/assets/synthetic-image-forensics-mark.png": "f5403766e6fb661a7c41aab18d4ec5c00ac5d9a8d059b7483926caf732ef44a0",
    "web/index.html": "cb30a962251d91627870f56f4980276f848190492514b64f51a2aeaaa3afeb86",
    "web/methodology.html": "1cba7328a8cdfc06cfeffaed77bbc2842dca9bddb765af304bd49277a7beabbb",
    "web/style.css": "ac74dd45276de666c31887d6d20b9a544c630894aa5fb7f29e4ce0035c8f5ef8"
}
TARGETED_FILES = {
    "data/curated/author_institution_mappings.csv": "214645e9add59ba90da6395b145f797d925950b0c6c70f62b6cc3108ea7b6f6d",
    "data/curated/institution_locations.csv": "b1d4fa0cd243268a313a3ada40330a00d5235daa62529f5a9b72565870d15c29",
    "data/curated/institutions.csv": "8e6a8c83b86a4aab156465edda1ae1ba5b6f8ad1e2e4b13fc6f5e97a588efe3f",
    "data/curated/paper_exclusions.csv": "84335ae843d81931c08360c5ba90fe6c74a2beb91201a052f58b60a08e10ae67",
    "data/curated/paper_taxonomy.csv": "f36591f07b3c917418d62ac664cd1ceb422a2d9ed65f5321773df3fdbd846118",
    "data/curated/papers.csv": "9c4bc5960fcb1cfe77c91c11cb827e40bc7cdd6709da14fa663629a786a9570f",
    "data/curated/publication_details.json": "7441f667e1c44bfaed72110f034db94a1d946bafa3ef31d196c285572b7a49cd",
    "data/curated/review_decisions.csv": "a091308a2239431f49c7ac847138641fb1ad1b4efb5a0b0dffb6932a79cf5e34",
    "docs/key_paper_coverage_report.md": "777eca28763da40560e01c34dd18791c80fa02887820fca1de1f4712aa88bdeb",
    "docs/public_preview_report.md": "f926800e26429bc802bbe4cc2b9dab330deb6e0a5bb5c8be7f1709b2a19ada83",
    "docs/targeted_literature_2026_12_23.md": "e5c7a33fbb5219a12fe4dcb463ec265896258894251f387562b385e7ada89749",
    "tests/conftest.py": "1abe6fc77a550e673ab7f9775eee28e3ad12200d6afff199dc04f4fa68a4b5d8",
    "tests/seven_paper_live_expectations.py": "7cb268ab53186a4b72f713970a805a958ba9d6a63f0faca892da7e2d6f7cc2b6",
    "tests/test_release_candidate_successor.py": "0d92359d71d31e00e6d706786cab5f01f61d08da249eba5c3ed8ec90a2d6e95a",
    "tests/test_scoped_candidate_reviews.py": "16bb65e96eab009405e6d2db07c29536f446541556243c1c37cd08a245dbb482",
    "tests/test_targeted_literature.py": "d28617c453090fd0e0e601675b170d4dda147e1326e74ca9f95a911de80e7518",
    "tests/test_verified_affiliations.py": "95326fefcbf1bd73efd1e4e656a9833bdc59d219ab0973262b4720dbe404ac6d",
    "web/data/public_preview_map_data.json": "4540990c1e435f0edde1c40e206d898a1d2f924e7ffb57b52dc339625c537763",
    "web/data/public_preview_papers.json": "24e8be65b4e711df4a636a0a103c6575fa31d736c3ace461a6632f7cbf5848e6"
}
LITERATURE_RELEASE = "95be6a38f6cd7b877b58666444c10c55eeabaeac"
ROSTER_FILES = {
    "data/curated/institution_aliases.csv": "dbdd242b58e8758dd6da85651d6e7ff182bebd9acbd46d651d77f510ed26364a",
    "data/curated/institution_audit_log.csv": "ec8eb4bae69fb56f557dbde920e28cc95468933dace391ca64e9bb3c5ffb11b9",
    "data/curated/institution_locations.csv": "ef1d399a7a597ccecd735af644ed6cd47777c3c9ebcc092213f7cee576543cb0",
    "data/curated/institutions.csv": "618e1fd7c29ec42d6d0d00020a32c6f7309c1e8199591fc08b0f95f349381c7b",
    "docs/key_paper_coverage_report.md": "6afb8a7ba934ab805f8c210717973805ffe7279068de42d41883b6beff79a9de",
    "docs/public_preview_report.md": "2aee1c1dc9b032148d7c4a509046c3ca659f184f483216469f89a3fc95e405c5",
    "scripts/candidate_identity.py": "90cb1f21795c1fb0e7ff503e3270693eeb54e8d69201c51fc42f7f2ab0234a03",
    "scripts/export_public_preview.py": "7e8d12bdfd7133cbf139eda453e0f0b75f9a5f35214ef650cbf749c3f49bcb65",
    "scripts/validate_curated_database.py": "ab6f074bf2977fa24957080a56c1d649cf4225a3305e0d1bb0029ef2f7d4f59f",
    "tests/seven_paper_live_expectations.py": "ef357906a7f4e5a806112f060e0f626ff7fd75b6471210b541d9ace8412419fe",
    "tests/test_candidate_rosters.py": "87c67446d602135fe4c892ccf9e1a9e158023c854704204d19d34a8c3b4bc3aa",
    "tests/test_country_identity.py": "f4e9f933c08e81290aae19d0459d266bbfdb317cdb182cfed92908cb125c7acf",
    "tests/test_targeted_literature.py": "a9b90f6f3b8dc32c6d40e01f10e2a98847597a39f09ad93efee4abc5cdc1ecc2",
    "web/data/public_preview_map_data.json": "cff3159424ab46c2362a98c016a1b9f0a05b43c1e818cb259be841e60dfe1bfb",
    "web/data/public_preview_papers.json": "ae59ca6e05e429ca7ed07196328c9f8d479b691c044dbac408429161ae3843ff"
}
COUNTRY_FILES = {**PHASE_4A_FILES, **IDENTITY_FILES, **AFFILIATION_FILES, **REDIRECT_FILES, **AMITY_FILES, **REVIEW_FILES, **TARGETED_FILES, **ROSTER_FILES, "web/index.html": ARTWORK_FILES["web/index.html"]}
PERFORMANCE_FILES = {**PHASE_35_FILES, **ARTWORK_FILES, **{name: COUNTRY_FILES[name] for name in
                                       ("web/app.js", "web/index.html", "web/keyword_suggestions.js",
                                        "tests/test_frontend_keyword_suggestions.py", "tests/test_frontend_url_state.py")}}


# Phase 5A reviewed files and original normalized local gate digest.
ROSTER_RELEASE = 'ceb3cf51ffeee116bbccd321b0398e59f2267e8c'
VISITS_FILES = {
    'tests/test_frontend_performance.py': '3ee3b744ff52d59ee14e2cd4c6725ead94c8524ca167439c8bec9ab7d7e75617',
    'scripts/build_public_site.py': '14ee3943e05a682620c8ed984ac741514a772c7ce1fcdfb88d240186c7913530',
    'web/index.html': '883001bed87fa6aa68fb08971af64fa4c2785eccea096d24d0223de24f0512d0',
    'web/assets/research-map-visits.js': '1165af9adcfad83845f540b2f5a01bbc8c0e844ce0bffefd1d537813cb68383b',
    'tests/map_visits.cjs': 'c4cbf3d13eca87beb23d1548b2e32ad561ab0ed337c46009d680d6647e69c1b0',
    'tests/test_map_visits.py': 'cce27be007bae8bb25a0ef7691bdfb06cfc7944dfc1b506405da095ed6b3af50',
}
GATE = 'tests/seven_paper_candidate_endpoint.py'
GATE_DIGEST = '6a795aaa883bf94c34e6bf20bd6442a4ea6a40d170a13ac29773e02d0b3c8d25'
RELEASE_GATE_DIGEST = '0570e2bbf6ba00809d2854516a93b6253beff5463d1ffb4634a0cf0fea8d9389'
PERFORMANCE_FILES = {**PERFORMANCE_FILES, **VISITS_FILES}



# Authenticate the Map Views candidate or its direct committed successor,
# then replay the original visits release from its immutable Git objects.
VISITS_RELEASE = '2780c872397d1b4eb36097a415389ca210c29229'
VIEWS_FILES = {
    'web/index.html': 'f509f0657072e5902804802018db5410061e0f911241d6522c299a6f1f6cbd38',
    'web/style.css': 'fdbe7f2d21e158ee4508cf7a78d4f1f20a06b1e5ceb30aee5e23dce6a0997d90',
    'web/methodology.html': '1f990a76ae528427efc331c7fc0961dcdeb756dd0ec3474430dc1a261c5860b2',
    'web/assets/research-map-visits.js': '3d3378c9378ee513e6628cf34e591a3b1bf92f321698f04bde9960815242ef76',
    'tests/map_visits.cjs': '891f093cd79a42e0785cdcbed24d3718d8a322b60bbdbe87d3c21ea593f4c217',
    'tests/test_map_visits.py': '27cd69d445be1c68a0599aeb29390e02249d150539a24ea41aab0182d2663b4b',
    'tests/test_frontend_performance.py': 'a52d37f0719ab744e7e7f1f566dd0b57000d6348620db2f1d1c3e369afd325e3',
}
VIEWS_GATE_DIGEST = 'ddbad856b79a008d26462b1c4b9a17394d52ce09a60f9b0ad1cc57ee137744b3'


def verify_views_candidate(root, head, tracked, raw, *, replay=False):
    scope = VIEWS_FILES.keys() | {GATE}
    if head == VISITS_RELEASE:
        assert tracked == scope, 'Unauthorized visits changed-file scope'
    else:
        assert not tracked, 'Unauthorized current change: ' + str(sorted(tracked))
        assert git(root, 'show', '-s', '--format=%P', head).decode().split() == [VISITS_RELEASE]
        delta = git(root, 'diff', '--no-renames', '--name-only', VISITS_RELEASE, head)
        assert set(delta.decode().splitlines()) == scope, 'Unauthorized visits changed-file scope'
        for name, digest in {**VIEWS_FILES, GATE: sha(raw)}.items():
            assert git(root, 'ls-tree', head, '--', name).startswith(b'100644 blob '), name
            assert sha(git(root, 'show', head + ':' + name)) == digest, name
    assert raw.count(VIEWS_GATE_DIGEST.encode()) == 1
    assert sha(raw.replace(VIEWS_GATE_DIGEST.encode(), b'0' * 64)) == VIEWS_GATE_DIGEST
    for name, digest in VIEWS_FILES.items():
        path = root / name
        if replay:
            assert sha(git(root, 'show', head + ':' + name)) == digest, name
        else:
            assert path.resolve() == path and path.is_file() and sha(path.read_bytes()) == digest, (
                'Unauthorized current change: ' + name)
        assert sha(git(root, 'show', VISITS_RELEASE + ':' + name)) == PERFORMANCE_FILES[name], name
    assert not git(root, 'diff', '--summary', 'HEAD'), 'Unexpected file mode change'


# Phase 5D is a direct, byte-locked successor to the published Map Views release.
# Previous releases are replayed from immutable Git objects, not re-pinned.
VIEWS_RELEASE = '6ce7826b7bb29e0d2546447b6fd0c6af56b680f7'
HEADER_VISITS_FILES = {
    'web/index.html': 'b6d9f5aa22032d11f3199b1ddf84a88520f47a0e4e358e71cb27227faa2a7ffc',
    'web/style.css': 'f9312c3a440f5c65ba3d08c31ededa7acb56eff5970165d4f5d700901a238d1e',
    'web/methodology.html': '0139cd43724ade032b5b7de9a7320e5c92f63f9d38114ad5680022d4d5223872',
    'web/assets/research-map-visits.js': '8fb3c126dea15b446e2fd5531b1a09a10dfb166f5b27ffe526df19131f41a626',
    'tests/map_visits.cjs': '293eacde4f443f207e365bb7cbd12b99a5cc40bc1186fbc734c4aa54fac03513',
    'tests/test_map_visits.py': 'f00389406fb9db5923d085404c82ef817dfa9465857ebea432b56fa1bb4494c4',
}
HEADER_VISITS_GATE_DIGEST = 'a76ef428d8fecd7a0500c0648e1767d1b35ee076f778ef2a0200e9dea06c4d83'


def verify_header_visits_candidate(root, head, tracked, new, raw):
    scope = HEADER_VISITS_FILES.keys() | {GATE}
    assert not new, 'Unauthorized header visits changed-file scope'
    if head == VIEWS_RELEASE:
        assert tracked == scope, 'Unauthorized header visits changed-file scope'
    else:
        assert not tracked, 'Unauthorized current change: ' + str(sorted(tracked))
        assert git(root, 'show', '-s', '--format=%P', head).decode().split() == [VIEWS_RELEASE]
        delta = git(root, 'diff', '--no-renames', '--name-only', VIEWS_RELEASE, head)
        assert set(delta.decode().splitlines()) == scope, 'Unauthorized header visits changed-file scope'
        for name, digest in {**HEADER_VISITS_FILES, GATE: sha(raw)}.items():
            assert git(root, 'ls-tree', head, '--', name).startswith(b'100644 blob '), name
            assert sha(git(root, 'show', head + ':' + name)) == digest, name
    assert raw.count(HEADER_VISITS_GATE_DIGEST.encode()) == 1
    assert sha(raw.replace(HEADER_VISITS_GATE_DIGEST.encode(), b'0' * 64)) == HEADER_VISITS_GATE_DIGEST
    for name, digest in HEADER_VISITS_FILES.items():
        path = root / name
        assert path.resolve() == path and path.is_file() and sha(path.read_bytes()) == digest, (
            'Unauthorized current change: ' + name)
        assert sha(git(root, 'show', VIEWS_RELEASE + ':' + name)) == VIEWS_FILES[name], name
    assert not git(root, 'diff', '--summary', 'HEAD'), 'Unexpected file mode change'


def verify_visits_successor(root):
    """Bind the direct release to its parent, complete delta and reviewed blobs."""
    head = git(root, 'rev-parse', 'HEAD').decode().strip()
    scope = VISITS_FILES.keys() | {GATE}
    tracked = set(git(root, 'diff', '--name-only', 'HEAD').decode().splitlines())
    new = set(git(root, 'ls-files', '--others', '--exclude-standard').decode().splitlines())
    new -= verified_staging_paths(root) | {'ci-results/pytest.xml', 'ci-results/fr3-policy.json'}
    assert not git(root, 'diff', '--cached', '--name-only')
    gate = root / GATE
    assert gate.resolve() == gate
    raw = gate.read_bytes()
    header_visits = (head == VIEWS_RELEASE and GATE in tracked) or head not in (
        ROSTER_RELEASE, VISITS_RELEASE, VIEWS_RELEASE)
    if header_visits:
        verify_header_visits_candidate(root, head, tracked, new, raw)
        head = VIEWS_RELEASE
        raw = git(root, 'show', head + ':' + GATE)
        tracked = set()
    views = (head == VISITS_RELEASE and GATE in tracked) or head not in (ROSTER_RELEASE, VISITS_RELEASE)
    if views:
        verify_views_candidate(root, head, tracked, raw, replay=header_visits)
        head = VISITS_RELEASE
        raw = git(root, 'show', head + ':' + GATE)
    # Normalize only this release's self-reference. Keep the Phase 5A pin intact.
    assert raw.count(RELEASE_GATE_DIGEST.encode()) == 1
    assert sha(raw.replace(RELEASE_GATE_DIGEST.encode(), b'0' * 64)) == RELEASE_GATE_DIGEST
    if head == ROSTER_RELEASE:
        assert tracked | new == scope, 'Unauthorized visits changed-file scope'
    else:
        assert git(root, 'show', '-s', '--format=%P', head).decode().split() == [ROSTER_RELEASE]
        assert not new, 'Unauthorized visits changed-file scope'
        if not views:
            assert not tracked, 'Unauthorized current change: ' + str(sorted(tracked))
        delta = git(root, 'diff', '--no-renames', '--name-only', ROSTER_RELEASE, head)
        assert set(delta.decode().splitlines()) == scope, 'Unauthorized visits changed-file scope'
        for name, digest in {**VISITS_FILES, GATE: sha(raw)}.items():
            assert git(root, 'ls-tree', head, '--', name).startswith(b'100644 blob '), name
            assert sha(git(root, 'show', head + ':' + name)) == digest, name
    for name in ('scripts/build_public_site.py', 'web/index.html', 'tests/test_frontend_performance.py'):
        assert sha(git(root, 'show', ROSTER_RELEASE + ':' + name)) == {**PHASE_35_FILES, **ARTWORK_FILES}[name]
    return 2 if header_visits else views


@lru_cache(maxsize=None)
def phase_35_bytes(root, name):
    return git(root, 'show', PHASE_35 + ':' + name)


def geography_predecessor(root, name):
    """Authenticate live bytes before replaying the immutable pre-correction file."""
    path = Path(root) / name
    assert path.is_file() and path.resolve() == path and sha(path.read_bytes()) == COUNTRY_FILES[name], (
        'Unauthorized current change: ' + name)
    return phase_35_bytes(str(root), name)


def performance_predecessor(root, relative):
    """Require the reviewed live file before replaying its original bytes."""
    path = Path(root) / relative
    assert path.is_file() and path.resolve() == path, relative
    expected = PERFORMANCE_FILES[relative]
    if relative in VIEWS_FILES and sha(path.read_bytes()) != expected:
        version = verify_visits_successor(root)
        assert version
        expected = (HEADER_VISITS_FILES.get(relative, VIEWS_FILES[relative])
                    if version == 2 else VIEWS_FILES[relative])
    assert sha(path.read_bytes()) == expected, (
        'Unauthorized current change: ' + relative)
    return git(root, 'show', PERFORMANCE_BASE + ':' + relative)


def verify_performance_scope(root, changed):
    # Clones at the exact pre-optimization commit still exercise the original gate.
    if changed == ALLOWED_CHANGED:
        assert git(root, 'rev-parse', 'HEAD').decode().strip() == PERFORMANCE_BASE, (
            'Unauthorized literature successor changed-file scope')
        return {}
    phase_4a = {**PHASE_35_FILES, **PHASE_4A_FILES}
    phase_4b1 = {**phase_4a, **IDENTITY_FILES}
    phase_4b3a = {**phase_4b1, **AFFILIATION_FILES}
    sorbonne = {**phase_4b3a, **REDIRECT_FILES}
    phase_4b3b = {**sorbonne, **AMITY_FILES}
    reviewed = {**phase_4b3b, **REVIEW_FILES}
    literature = {**reviewed, **ARTWORK_FILES, **TARGETED_FILES}
    expected = {**literature, **ROSTER_FILES}
    for commit, files in ((PHASE_TWO, PHASE_TWO_FILES), (PHASE_THREE, PHASE_THREE_FILES),
                          (PHASE_35, PHASE_35_FILES), (PHASE_4A, phase_4a),
                          (PHASE_4B1, phase_4b1),
                          (PHASE_4B3A, phase_4b3a),
                          (SORBONNE, sorbonne),
                          (PHASE_4B3B, phase_4b3b),
                          (INSTITUTION_RELEASE, reviewed),
                          (LITERATURE_RELEASE, literature)):
        if changed == ALLOWED_CHANGED | files.keys():
            assert git(root, 'rev-parse', 'HEAD').decode().strip() == commit, (
                'Unauthorized literature successor changed-file scope')
            expected = files
            break
    else:
        git(root, 'merge-base', '--is-ancestor', LITERATURE_RELEASE, 'HEAD')
        git(root, 'merge-base', '--is-ancestor', INSTITUTION_RELEASE, LITERATURE_RELEASE)
        git(root, 'merge-base', '--is-ancestor', PHASE_4B3B, INSTITUTION_RELEASE)
        git(root, 'merge-base', '--is-ancestor', SORBONNE, PHASE_4B3B)
        git(root, 'merge-base', '--is-ancestor', PHASE_4B3A, SORBONNE)
        git(root, 'merge-base', '--is-ancestor', PHASE_4B1, PHASE_4B3A)
        git(root, 'merge-base', '--is-ancestor', PHASE_4A, PHASE_4B1)
        git(root, 'merge-base', '--is-ancestor', PHASE_35, PHASE_4A)
        git(root, 'merge-base', '--is-ancestor', PHASE_THREE, PHASE_35)
    if 'web/assets/research-map-visits.js' in changed:
        views = verify_visits_successor(root)
        expected = {**expected, **VISITS_FILES}
        if views:
            expected.update(VIEWS_FILES)
        if views == 2:
            expected.update(HEADER_VISITS_FILES)
    assert changed == ALLOWED_CHANGED | expected.keys(), (
        'Unauthorized literature successor changed-file scope')
    git(root, 'merge-base', '--is-ancestor', PHASE_TWO, 'HEAD')
    for name, digest in expected.items():
        path = root / name
        assert path.is_file() and path.resolve() == path and sha(path.read_bytes()) == digest, (
            'Unauthorized current change: ' + name)
    return expected
