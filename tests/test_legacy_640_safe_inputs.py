"""Retain all historical hashes without copying three restricted checklists."""
from copy import deepcopy
import json
from pathlib import Path
import pytest
from scripts import corpus_quality_history as history
from scripts import safe_historical_inputs as safe
from scripts.validate_corpus_quality_audit import changed_paths

ROOT = Path(__file__).resolve().parents[1]


def baseline():
    return json.loads((ROOT/'data/raw/systematic_gap_migration_2026_10_03/baseline.json').read_text())


def test_complete_safe_snapshot_api_and_restricted_object_proof():
    values=history.snapshot_bytes()
    assert len(values)==30
    restricted={'data/manual/'+n for n in ('key_papers.csv','key_papers_enriched.csv','key_paper_supplement_candidates.csv')}
    assert not restricted & set(values)
    with history.predecessor_root() as root:
        omissions={p:baseline()['protected_105'][p] for p in restricted}
        assert changed_paths(root,omissions)==[]
        for path,expected in omissions.items():
            assert not (root/path).exists()
            assert safe.file_digest(root,path)==expected
            with pytest.raises(FileNotFoundError):(root/path).read_bytes()
        assert root.resolve() in safe._ARCHIVE_OMISSIONS
    assert root.resolve() not in safe._ARCHIVE_OMISSIONS


def test_changed_predecessor_metadata_is_rejected(tmp_path):
    value=deepcopy(baseline());value['head']='0'*40
    with pytest.raises(AssertionError):safe.register_640_omissions(ROOT,tmp_path,value)
    assert tmp_path.resolve() not in safe._ARCHIVE_OMISSIONS


def test_wrong_source_object_hash_is_rejected(tmp_path,monkeypatch):
    monkeypatch.setattr(safe,'object_digest',lambda *_:'0'*64)
    with pytest.raises(AssertionError):safe.register_640_omissions(ROOT,tmp_path,baseline())
    assert tmp_path.resolve() not in safe._ARCHIVE_OMISSIONS


def test_existing_restricted_destination_is_not_overwritten(tmp_path):
    path=tmp_path/'data/manual/key_papers.csv';path.parent.mkdir(parents=True)
    path.write_bytes(b'not a source fixture')
    with pytest.raises(AssertionError):safe.register_640_omissions(ROOT,tmp_path,baseline())
    assert path.read_bytes()==b'not a source fixture'


def test_directory_replacing_a_protected_file_is_reported_changed(tmp_path):
    (tmp_path/'protected.csv').mkdir()
    assert changed_paths(tmp_path,{'protected.csv':'0'*64})==['protected.csv']
