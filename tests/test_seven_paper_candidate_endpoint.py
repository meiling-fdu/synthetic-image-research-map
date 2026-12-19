"""Positive and negative controls for the December literature successor."""
import json
from pathlib import Path
import pytest
from tests import seven_paper_candidate_endpoint as endpoint

ROOT=Path(__file__).resolve().parents[1]

def payloads():
 policy=endpoint.verify(ROOT)
 before={name:endpoint.git(ROOT,'show',endpoint.BASELINE+':'+name) for name in policy['files']}
 after={name:(ROOT/name).read_bytes() for name in policy['files']}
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
