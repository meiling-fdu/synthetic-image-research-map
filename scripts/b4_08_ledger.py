"""Exact B4-08 ledger successor, retaining the immutable 171-row predecessor."""
import csv
import hashlib
import io
import json
from pathlib import Path
import subprocess

BASELINE = "676f66442cb383f1d3ad8484518d4c1629bad68b"
LEDGER = "data/curated/review_decisions.csv"
HISTORICAL_SHA256 = "c59d9fe6113ab33553e8423cde710d9230d82487bebf3d84e34fc3c4e0b938c9"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def rows(raw):
    return list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline="")))


def historical_ledger(root):
    raw = subprocess.check_output(["git", "--no-optional-locks", "show", BASELINE+":"+LEDGER], cwd=root)
    assert sha(raw) == HISTORICAL_SHA256, "Changed original 171-record ledger"
    assert len(rows(raw)) == 171, "Changed historical B5-05 decision accounting"
    return raw


def verify_candidate(root, raw):
    # A later release may append authenticated decisions while leaving this
    # transaction's exact 180-row candidate available to historical tests.
    if len(rows(raw)) != 180:
        from tests.release_candidate_successor import verify
        assert raw == (Path(root) / LEDGER).read_bytes(), "Injected current ledger operand"
        verify(root)
        return historical_ledger(root)
    from .publication_scoped_export import SCOPE_PATH, SCOPE_SHA256
    root = Path(root)
    scope_raw = (root / SCOPE_PATH).read_bytes()
    assert sha(scope_raw) == SCOPE_SHA256, "Changed B4-08 ledger authorization"
    scope = json.loads(scope_raw)
    assert scope["baseline"] == BASELINE, "Changed ledger predecessor revision"
    assert subprocess.run(["git", "merge-base", "--is-ancestor", BASELINE, "HEAD"],
                          cwd=root, capture_output=True).returncode == 0, "Unrelated candidate revision"
    historical = historical_ledger(root)
    assert raw.startswith(historical), "Changed original 171-record prefix"
    previous, candidate = rows(historical), rows(raw)
    assert len(candidate) == 180 and candidate[:171] == previous, "Changed candidate ledger accounting"
    assert len({r["decision_id"] for r in candidate}) == 180, "Duplicate candidate decision identities"
    actions = scope["actions"]
    assert len(actions) == len({a["review_id"] for a in actions}) == 9
    assert candidate[171:] == [a["formal_row"] for a in actions], "Unauthorized B4-08 appended decisions"
    assert sha(raw) == scope["candidate_sources"][LEDGER], "Changed candidate ledger bytes"
    assert {a["review_id"] for a in actions if a["formal_row"]["action"] == "unresolved"} == {"P224", "P369"}
    return historical
