"""Positive and negative controls for the December literature successor."""
import gzip
import json
import subprocess
from pathlib import Path
import pytest
from tests import seven_paper_candidate_endpoint as endpoint

ROOT=Path(__file__).resolve().parents[1]

def payloads():
 policy=endpoint.verify(ROOT)
 before={name:endpoint.git(ROOT,'show',endpoint.BASELINE+':'+name)
         for name,proof in policy['files'].items() if 'baseline_sha256' in proof}
 # verify() first authenticates the live geography successor. Exercise the
 # original literature transaction and its negative controls on its exact inputs.
 after={name:(endpoint.geography_predecessor(ROOT,name) if name in endpoint.COUNTRY_FILES
              and 'baseline_sha256' in proof else (ROOT/name).read_bytes())
        for name,proof in policy['files'].items()}
 return policy,before,after

def test_exact_candidate_and_predecessor():
 policy,before,after=payloads()
 endpoint.verify_semantics(before,after,policy)
 assert len(endpoint.records(after['web/data/public_preview_papers.json']))==710

def test_changed_manifest_is_rejected(monkeypatch):
 monkeypatch.setattr(endpoint,'MANIFEST_SHA256','0'*64)
 with pytest.raises(AssertionError,match='Changed literature successor evidence'):endpoint.verify(ROOT)

def test_unauthorized_changed_scope_is_rejected(monkeypatch):
 original=endpoint.git
 def changed(root,*args):
  value=original(root,*args)
  return value+b'unapproved.txt\n' if args[:2]==('ls-files','--others') else value
 monkeypatch.setattr(endpoint,'git',changed)
 with pytest.raises(AssertionError,match='changed-file scope'):endpoint.verify(ROOT)

@pytest.fixture(scope='module')
def replay(tmp_path_factory):
    # Use a separate Git index and the original archives, never the caller's
    # materialized files or its local .git/info/exclude rules.
    from scripts.restore_historical_test_fixtures import legacy_entries, PREFLIGHT
    root = tmp_path_factory.mktemp('literature-replay').resolve()
    subprocess.run(['git', 'clone', '--quiet', '--shared', str(ROOT), str(root)], check=True)
    entries = legacy_entries(root)
    archives = json.loads((root / PREFLIGHT).read_bytes())['reproduction_inputs']
    restored = {e['path']: gzip.decompress((root / archives[e['path']]['path']).read_bytes())
                for e in entries if e['path'].startswith(endpoint.STAGING_DIR + '/')}
    assert len(restored) == 5 and restored.keys() == endpoint.STAGING_INPUTS
    return root, restored


@pytest.fixture
def materialized(replay):
    root, restored = replay
    for name, raw in restored.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
    yield root
    for name in restored:
        (root / name).unlink(missing_ok=True)


def test_replay_without_materialized_inputs(replay):
    root, restored = replay
    assert all(not (root / name).exists() for name in restored)
    endpoint.verify(root)


def test_committed_integration_additions_are_verified_by_ops(replay):
    from tests.ops_successor import check_scope
    root, _ = replay
    check_scope(root)
    for name in endpoint.INTEGRATION_ADDITIONS:
        path = root / name
        raw = path.read_bytes()
        try:
            path.write_bytes(raw + b' ')
            with pytest.raises(AssertionError, match='Unauthorized current change'):
                check_scope(root)
        finally:
            path.write_bytes(raw)


@pytest.mark.parametrize('hidden', [False, True])
def test_clean_clone_restore_scope(materialized, monkeypatch, hidden):
    root = materialized
    untracked = ('ls-files', '--others', '--exclude-standard')
    original = endpoint.git
    assert set(original(root, *untracked).decode().splitlines()) == endpoint.STAGING_INPUTS
    if hidden:
        # Simulate only Git's visibility change. The real files remain readable.
        def excluded(cwd, *args):
            return b'' if args == untracked else original(cwd, *args)
        monkeypatch.setattr(endpoint, 'git', excluded)
    endpoint.verify(root)
    for name in endpoint.STAGING_INPUTS:
        target = root / name
        raw = target.read_bytes()
        target.write_bytes(raw + b' ')
        with pytest.raises(AssertionError, match='Invalid restored literature fixture'):
            endpoint.verify(root)
        target.write_bytes(raw)


def test_extra_staging_csv_is_rejected(materialized):
    extra = materialized / endpoint.STAGING_DIR / 'extra.csv'
    extra.write_bytes((extra.parent / 'papers.csv').read_bytes())
    try:
        with pytest.raises(AssertionError, match='changed-file scope'):
            endpoint.verify(materialized)
    finally:
        extra.unlink()


@pytest.mark.parametrize('directory', [False, True])
def test_fixture_link_is_rejected(materialized, tmp_path, directory):
    target = materialized / endpoint.STAGING_DIR
    if not directory:
        target /= 'papers.csv'
    outside = tmp_path / target.name
    target.rename(outside)
    try:
        target.symlink_to(outside, target_is_directory=directory)
        with pytest.raises(AssertionError, match='Invalid (fixture directory|restored literature fixture)'):
            endpoint.verify(materialized)
    finally:
        target.unlink(missing_ok=True)
        outside.rename(target)


def test_tracked_restored_bytes_are_rejected(materialized, tmp_path, monkeypatch):
    # Stage a valid copy in a throwaway index to exercise the tracked boundary.
    monkeypatch.setenv('GIT_INDEX_FILE', str(tmp_path / 'index'))
    endpoint.git(materialized, 'read-tree', 'HEAD')
    endpoint.git(materialized, 'add', '--', endpoint.STAGING_DIR + '/papers.csv')
    with pytest.raises(AssertionError, match='Tracked historical staging input'):
        endpoint.verify(materialized)


def test_changed_candidate_bytes_are_rejected(monkeypatch):
 target=ROOT/'web/data/public_preview_papers.json';read=Path.read_bytes
 def corrupted(path):
  value=read(path)
  return value+b' ' if Path(path)==target else value
 monkeypatch.setattr(Path,'read_bytes',corrupted)
 with pytest.raises(AssertionError,match='Unauthorized current change'):endpoint.verify(ROOT)

def test_extra_public_paper_is_rejected():
 policy,before,after=payloads();path='web/data/public_preview_papers.json'
 data=json.loads(after[path]);data['records'].append({**data['records'][-1],'paper_id':'curated:unauthorized'})
 after[path]=json.dumps(data).encode()
 with pytest.raises(AssertionError):endpoint.verify_semantics(before,after,policy)

def test_unrelated_public_change_is_rejected():
 policy,before,after=payloads();path='web/data/public_preview_papers.json'
 data=json.loads(after[path]);data['records'][0]['title']='Corrupted title';after[path]=json.dumps(data).encode()
 with pytest.raises(AssertionError,match='Changed unrelated public record'):endpoint.verify_semantics(before,after,policy)

def test_removed_relationship_is_rejected():
 policy,before,after=payloads();path='web/data/public_preview_map_data.json'
 data=json.loads(after[path]);data['records'].pop(0);after[path]=json.dumps(data).encode()
 with pytest.raises(AssertionError,match='Removed predecessor'):endpoint.verify_semantics(before,after,policy)

def test_review_history_change_is_rejected():
 policy,before,after=payloads();after['data/curated/review_decisions.csv']+=b'\nunauthorized\n'
 with pytest.raises(AssertionError,match='historical review decisions'):endpoint.verify_semantics(before,after,policy)
