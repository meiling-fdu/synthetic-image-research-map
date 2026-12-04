"""Fail-closed sparse historical source access; no restricted fixture is copied."""
from copy import deepcopy
import hashlib
import io
from pathlib import Path
import subprocess
from unittest.mock import patch

import pytest
from scripts import safe_historical_inputs as safe
from scripts import safe_key_paper_input as key


ROOT = Path(__file__).resolve().parents[1]
COMMIT = '2932b9a5b58a8c84761e381668925a765ca9719e'


def test_exact_authority_and_allowlists_exclude_restricted_paths():
    manifest = safe.authority()
    assert len(manifest['views']) == 3
    for revision, selected in manifest['views'].items():
        entries = safe.inventory(ROOT, revision)
        assert 0 < len(selected['materialized']) < len(entries)
        assert not set(selected['materialized']) & set(manifest['restricted_paths'])
        assert all(entries[p] == oid for p, oid in selected['materialized'].items())


def test_changed_authority_rejected_even_if_hash_constant_is_recomputed(monkeypatch, tmp_path):
    original = Path.read_bytes
    manifest_path = safe.ROOT / safe.MANIFEST
    def changed(path):
        raw = original(path)
        return raw + b'\n' if path == manifest_path else raw
    monkeypatch.setattr(Path, 'read_bytes', changed)
    with pytest.raises(AssertionError, match='authority'):
        safe.authority()


@pytest.mark.parametrize('path', ['/etc/passwd','../x','data/../x',''])
def test_invalid_paths_rejected(path):
    with pytest.raises(AssertionError):
        safe.relative_path(path)


def test_unregistered_missing_safe_file_never_falls_back_to_git(tmp_path):
    with pytest.raises(FileNotFoundError):
        safe.file_digest(tmp_path, 'data/curated/papers.csv')


def test_existing_bytes_and_injected_reader_remain_authoritative(tmp_path):
    path = 'data/curated/papers.csv'
    target = tmp_path / path
    target.parent.mkdir(parents=True)
    target.write_bytes(b'original')
    assert safe.file_digest(tmp_path,path) == hashlib.sha256(b'original').hexdigest()
    assert safe.file_digest(tmp_path,path,lambda _: b'changed') == hashlib.sha256(b'changed').hexdigest()


def test_unregistered_object_operands_are_rejected(tmp_path):
    with pytest.raises(AssertionError,match='registered'):
        safe.opaque_operand(tmp_path, key.KEY)


def test_same_paths_with_changed_index_object_are_rejected(tmp_path, monkeypatch):
    path='data/curated/papers.csv';oid='1'*40
    tree={path:oid}
    view=safe.SafeView(tmp_path/'source',tmp_path/'view',COMMIT,tree,tree)
    monkeypatch.setattr(safe,'inventory',lambda *_:tree)
    monkeypatch.setattr(safe,'authority',lambda:{'views':{COMMIT:{'materialized':tree}}})
    def git(root,*args):
        if args==('rev-parse','HEAD'):return (COMMIT+'\n').encode()
        if args==('ls-files','-z'):return (path+'\0').encode()
        if args==('ls-files','--stage','-z'):return ('100644 '+'2'*40+' 0\t'+path+'\0').encode()
        raise AssertionError('Unreviewed test read')
    monkeypatch.setattr(safe,'git',git)
    with pytest.raises(AssertionError,match='historical index objects'):
        view.verify()


@pytest.fixture
def sparse_source(tmp_path):
    root = tmp_path / 'sparse'
    root.mkdir()
    metadata = root / '.git'
    (metadata / 'objects/info').mkdir(parents=True)
    (metadata / 'refs').mkdir()
    common = safe.git(ROOT, 'rev-parse', '--path-format=absolute', '--git-common-dir').decode().strip()
    (metadata / 'objects/info/alternates').write_text(str(Path(common) / 'objects') + '\n')
    (metadata / 'HEAD').write_text(safe.authority()['sparse_current_baseline'] + '\n')
    (metadata / 'config').write_text('[core]\nrepositoryformatversion = 0\nbare = false\n')
    subprocess.run(['git','read-tree',safe.authority()['sparse_current_baseline']],cwd=root,check=True)
    subprocess.run(['git','update-index','--skip-worktree','--',key.KEY],cwd=root,check=True)
    return root


def test_source_object_identity_is_pinned_and_not_a_copy(sparse_source):
    root = sparse_source
    oid = safe.restricted_current_object(root,key.KEY)
    assert oid == safe.authority()['restricted_current_objects'][key.KEY]
    assert not (root / key.KEY).exists()
    with patch.object(safe, 'git', return_value=b'S wrong\n'):
        with pytest.raises(AssertionError):
            safe.restricted_current_object(root,key.KEY)


def test_missing_unapproved_source_is_not_a_sparse_exception(tmp_path):
    with pytest.raises(AssertionError,match='not an authorized'):
        safe.restricted_current_object(tmp_path,'data/manual/unknown.csv')


def test_projected_key_input_preserves_exact_reconciliation_and_omits_url(sparse_source):
    from scripts.audit_key_paper_coverage import load_json_records
    decisions = load_json_records(ROOT / 'data/manual/key_paper_reconciliation.json')
    keys, projected = key.projected_inputs(sparse_source,decisions)
    assert keys and len(projected) == len(decisions)
    assert all('paper_url' not in row for row in keys)
    assert all('paper_url' not in row['checklist'] for row in projected)
    assert decisions != projected
    from scripts.key_paper_reconciliation import apply_decisions
    assert len(apply_decisions(keys,projected)) == len(keys)
    assert not (sparse_source / key.KEY).exists()


def test_projected_key_input_rejects_stale_complete_row_even_in_omitted_field(sparse_source):
    from scripts.audit_key_paper_coverage import load_json_records
    decisions = deepcopy(load_json_records(ROOT / 'data/manual/key_paper_reconciliation.json'))
    decisions[0]['checklist']['paper_url'] = 'https://example.invalid/changed'
    with pytest.raises(ValueError,match='Stale authenticated'):
        key.projected_inputs(sparse_source,decisions)


@pytest.fixture(scope='module')
def published_safe_view(tmp_path_factory):
    from tests.b5_04_published_inputs import build_published_inputs
    return build_published_inputs(ROOT,tmp_path_factory.mktemp('b408f-safe-negative') / 'snapshot')


def test_required_materialized_input_missing_is_rejected(published_safe_view):
    view = published_safe_view
    path = view.root / 'data/curated/papers.csv'
    saved = path.with_suffix('.csv.test-backup')
    path.replace(saved)
    try:
        with pytest.raises(AssertionError,match='Missing required historical input'):
            view.verify()
    finally:
        saved.replace(path)
    assert view.verify()


def test_required_materialized_input_tamper_is_rejected(published_safe_view):
    view = published_safe_view
    path = view.root / 'data/curated/papers.csv'
    original = path.read_bytes()
    path.write_bytes(original + b'\nchanged')
    try:
        with pytest.raises(AssertionError,match='Changed required historical input'):
            view.verify()
    finally:
        path.write_bytes(original)
    assert view.verify()


def test_omitted_file_cannot_be_silently_materialized(published_safe_view):
    view = published_safe_view
    registered = safe.view_for(view.root)
    omitted = set(registered.tree) - set(registered.materialized) - set(safe.authority()['restricted_paths'])
    relative = next(p for p in sorted(omitted) if p.endswith('.md'))
    path = view.root / relative
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_bytes(b'not historical content')
    try:
        with pytest.raises(AssertionError,match='Unexpected omitted historical input'):
            view.verify()
    finally:
        path.unlink()
    assert view.verify()


def test_object_content_is_rehashed_not_accepted_from_a_mutable_cache(tmp_path):
    import zlib
    subprocess.run(['git','init','--quiet',str(tmp_path)],check=True)
    oid = subprocess.check_output(['git','hash-object','-w','--stdin'],cwd=tmp_path,input=b'original').decode().strip()
    assert safe.verify_object_digests(tmp_path,[oid])[oid] == hashlib.sha256(b'original').hexdigest()
    path = tmp_path / '.git/objects' / oid[:2] / oid[2:]
    # This is this test's own disposable object, created immediately above.
    path.chmod(0o600)
    path.write_bytes(zlib.compress(b'blob 7\0changed'))
    with pytest.raises(AssertionError):
        safe.verify_object_digests(tmp_path,[oid])
