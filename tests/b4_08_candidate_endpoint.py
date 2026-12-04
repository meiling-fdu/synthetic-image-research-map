"""Authenticate B4-08 before presenting exact predecessor operands to history."""
import hashlib
import json
from pathlib import Path
import subprocess

BASELINE = "676f66442cb383f1d3ad8484518d4c1629bad68b"
DESCRIPTOR = "tests/fixtures/b4_08_candidate_endpoint.json"
DESCRIPTOR_SHA256 = "3909c5fe02b0e742efd123c0a1600dbf4f6d4d26178ff57a5b2a234a47a87bcc"
PATHS = frozenset({"data/curated/papers.csv", "data/curated/venue_aliases.csv",
    "data/curated/review_decisions.csv", "web/data/public_preview_papers.json",
    "web/data/public_preview_map_data.json", "docs/key_paper_coverage_report.md",
    "data/processed/key_paper_coverage_report.csv"})


def authenticate(root):
    from scripts.b4_08_ledger import verify_candidate
    raw = (root / DESCRIPTOR).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == DESCRIPTOR_SHA256, "Changed B4-08 candidate descriptor"
    value = json.loads(raw)
    assert value["baseline"] == BASELINE and set(value["sha256"]) == PATHS, "Changed candidate scope"
    for relative, expected in value["sha256"].items():
        path=root / relative
        assert path.is_file() and not path.is_symlink()
        assert hashlib.sha256(path.read_bytes()).hexdigest()==expected, "Changed actual B4-08 operand: "+relative
    verify_candidate(root,(root/"data/curated/review_decisions.csv").read_bytes())
    return value


def predecessor_operand(root, path, observed, expected):
    relative=str(path.relative_to(root))
    value=authenticate(root)
    assert relative in PATHS, "Unreviewed B4-08 historical operand"
    assert observed==path.read_bytes(), "Injected historical rollback or candidate mutation"
    assert hashlib.sha256(observed).hexdigest()==value["sha256"][relative]
    predecessor=subprocess.check_output(["git","--no-optional-locks","show",BASELINE+":"+relative],cwd=root)
    assert predecessor==expected, "Wrong publication predecessor operand"
    return predecessor
