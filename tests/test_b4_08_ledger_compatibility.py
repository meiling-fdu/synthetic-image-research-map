"""Exact candidate append acceptance without changing historical B5-05 truth."""
import csv
import io
import subprocess
from pathlib import Path
import pytest
from scripts import b4_08_ledger as ledger
from tests import b5_05_historical_fixtures as history

ROOT = Path(__file__).resolve().parents[1]


def render(rows):
    output=io.StringIO(newline="")
    writer=csv.DictWriter(output,fieldnames=list(rows[0]),lineterminator="\n")
    writer.writeheader();writer.writerows(rows)
    return output.getvalue().encode()


def test_exact_historical_and_candidate_checks_remain_distinct():
    old=ledger.historical_ledger(ROOT)
    current=(ROOT/ledger.LEDGER).read_bytes()
    assert len(ledger.rows(old))==171
    remote = subprocess.check_output(
        ['git', '--no-optional-locks', 'show',
         'c3585347f94d2edc5496237744eb86c997559fbd:data/curated/review_decisions.csv'],
        cwd=ROOT)
    assert len(ledger.rows(remote))==180
    assert ledger.verify_candidate(ROOT,remote)==old
    assert len(ledger.rows(current))==204
    assert current.startswith(remote)
    assert ledger.verify_candidate(ROOT,current)==old
    assert history.actual_ledger(ROOT)==current
    assert history.sha256(old)==history.authorization()["actual_ledger_sha256"]


@pytest.mark.parametrize("fault",["modified","missing","reordered","unauthorized_append","duplicate","P224","P369"])
def test_candidate_rejects_unapproved_history_append_or_hold(fault):
    rows=ledger.rows((ROOT/ledger.LEDGER).read_bytes())
    if fault=="modified":rows[0]["review_note"]+="tampered"
    elif fault=="missing":rows.pop(0)
    elif fault=="reordered":rows[0],rows[1]=rows[1],rows[0]
    elif fault=="unauthorized_append":rows[-1]["review_note"]+="tampered"
    elif fault=="duplicate":rows[-1]["decision_id"]=rows[0]["decision_id"]
    else:
        record=next(r for r in rows[171:] if "Batch B review "+fault+";" in r["review_note"])
        record["action"]="no_action_after_review"
    with pytest.raises(AssertionError):ledger.verify_candidate(ROOT,render(rows))


def test_injected_historical_rollback_cannot_mask_actual_candidate():
    old=ledger.historical_ledger(ROOT)
    with pytest.raises(AssertionError,match="Changed actual B5-05 ledger"):
        history.actual_ledger(ROOT,lambda path:old if path==ROOT/ledger.LEDGER else path.read_bytes())


def test_historical_manifest_is_unchanged():
    assert history.MANIFEST_SHA256=="597ce371b94a512a8c3dad3dd11de317921fd1d24abba4b61727f7f1dcdfc840"
    assert ledger.sha(history.MANIFEST.read_bytes())==history.MANIFEST_SHA256
