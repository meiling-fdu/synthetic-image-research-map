"""Preservation operands are scoped, opaque and reject real source changes."""
import hashlib
from pathlib import Path
import pytest
from tests import b4_08_historical_operands as history


def test_opaque_values_cannot_be_used_as_scientific_text(tmp_path):
    value=history.OpaquePath(tmp_path,'data/manual/key_papers.csv')
    with pytest.raises(AssertionError,match='scientific text'):value.read_text()
    with pytest.raises(AssertionError,match='cannot be parsed'):value.open()


def test_normal_paths_are_delegated_without_substitution(tmp_path):
    path=tmp_path/'policy.json';path.write_bytes(b'policy')
    proxy=history.SelectedOpaquePaths(tmp_path)
    assert (proxy/'policy.json')==path
    assert (proxy/'policy.json').read_bytes()==b'policy'


def test_physical_ci_source_uses_actual_bytes_and_rejects_tampering(tmp_path,monkeypatch):
    name='data/manual/key_papers.csv';path=tmp_path/name
    path.parent.mkdir(parents=True);path.write_bytes(b'public test sentinel')
    digest=hashlib.sha256(path.read_bytes()).hexdigest();oid='1'*40
    monkeypatch.setattr(history.safe,'authority',lambda:{'restricted_current_objects':{name:oid}})
    def git(root,*args):
        if args[0]=='rev-parse':return (oid+'\n').encode()
        return ('100644 '+oid+' 0\t'+name+'\n').encode()
    monkeypatch.setattr(history.safe,'git',git)
    monkeypatch.setattr(history.safe,'object_digest',lambda *_:digest)
    assert history.operand(tmp_path,name)==history.safe.ObjectIdentity(digest)
    path.write_bytes(b'tampered public test sentinel')
    with pytest.raises(AssertionError,match='actual preservation bytes'):
        history.operand(tmp_path,name)


def test_scopes_are_ten_exact_immutable_assertions():
    import ast
    assert len(history.SCOPES)==10
    assert all('*' not in scope and scope.startswith('tests/test_corpus_quality_batch_b_wave_')
               and '::test_' in scope for scope in history.SCOPES)
    for scope in history.SCOPES:
        filename, name = scope.split('::')
        definitions = ast.parse((history.ROOT/filename).read_text()).body
        assert any(isinstance(node,ast.FunctionDef) and node.name==name for node in definitions), scope


def test_unbound_digest_cannot_replace_real_hashing():
    hashes=history.BoundHashes({})
    with pytest.raises(AssertionError,match='Unbound'):
        hashes.sha256(history.safe.ObjectIdentity('0'*64))
    assert hashes.sha256(b'public test sentinel').hexdigest()==hashlib.sha256(b'public test sentinel').hexdigest()
