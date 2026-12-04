"""Supersession is opt-in, exact, visible and requires every successor."""
from types import SimpleNamespace
import json

import pytest
from tests import fr3_receipt_policy as policy
from scripts.historical_receipt_successor import ROOT, authority


def config(enabled, events):
    return SimpleNamespace(rootpath=ROOT, getoption=lambda _: 'fr3' if enabled else None,
        hook=SimpleNamespace(pytest_deselected=lambda items: events.extend(items)))


def item(node):
    return SimpleNamespace(nodeid=node, user_properties=[])


def test_originals_are_untouched_without_explicit_policy():
    old = next(iter(authority()['supersedes']))
    items = [item(old)];before=list(items);events=[]
    policy.pytest_collection_modifyitems(config(False,events),items)
    assert items == before and events == []


def test_missing_named_successor_is_rejected():
    old = next(iter(authority()['supersedes']))
    items=[item(old)];events=[]
    with pytest.raises(pytest.UsageError,match='requires the named successor'):
        policy.pytest_collection_modifyitems(config(True,events),items)
    assert items[0].nodeid == old and events == []


def test_only_exact_eight_originals_are_visibly_superseded():
    mapping=authority()['supersedes'];events=[];cfg=config(True,events)
    items=[item(n) for n in [*mapping,*mapping.values(),'tests/unrelated.py::test_original']]
    policy.pytest_collection_modifyitems(cfg,items)
    assert cfg._fr3_superseded == mapping
    assert {i.nodeid for i in events} == set(mapping)
    assert {i.nodeid for i in items} == {*mapping.values(),'tests/unrelated.py::test_original'}
    for i in items:
        if i.nodeid in mapping.values():
            assert ('original_status','SUPERSEDED_ARCHIVAL_REQUIREMENT — NOT_EXECUTED_UNDER_FR3') in i.user_properties


def test_substantive_unrelated_test_cannot_be_superseded():
    events=[];cfg=config(True,events);items=[item('tests/unrelated.py::test_original')]
    policy.pytest_collection_modifyitems(cfg,items)
    assert len(items)==1 and events==[] and cfg._fr3_superseded=={}


def test_fr3_without_a_persisted_report_is_rejected():
    cfg=SimpleNamespace(getoption=lambda name: 'fr3' if name=='--historical-receipt-successor' else None)
    with pytest.raises(pytest.UsageError,match='requires --historical-receipt-report'):
        policy.pytest_collection_modifyitems(cfg,[])


@pytest.mark.parametrize('outcome', ['skipped', 'failed', None, 'passed'])
def test_missing_or_skipped_mandatory_successor_fails_acceptance(outcome, tmp_path, monkeypatch):
    destination = tmp_path / 'receipt.json'
    cfg = SimpleNamespace(rootpath=ROOT,
        getoption=lambda name: 'fr3' if name == '--historical-receipt-successor' else str(destination),
        _fr3_superseded={'original': 'successor'},
        _fr3_outcomes={} if outcome is None else {'successor': outcome})
    session = SimpleNamespace(config=cfg, exitstatus=pytest.ExitCode.OK)
    monkeypatch.setattr(policy, 'verify', lambda root: {'test_sentinel': True})
    policy.pytest_sessionfinish(session)
    assert session.exitstatus == (pytest.ExitCode.OK if outcome == 'passed' else pytest.ExitCode.TESTS_FAILED)
    receipt = json.loads(destination.read_text())
    assert ('mandatory_successor_failures' in receipt) == (outcome != 'passed')
