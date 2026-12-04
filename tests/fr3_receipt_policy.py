"""Explicit opt-in release policy, with visible exact-node supersession."""
import json
from pathlib import Path

import pytest
from scripts.historical_receipt_successor import authority, verify


def pytest_addoption(parser):
    parser.addoption('--historical-receipt-successor', choices=['fr3'], default=None)
    parser.addoption('--historical-receipt-report', default=None)


def pytest_collection_modifyitems(config, items):
    if config.getoption('--historical-receipt-successor') != 'fr3':
        return
    if not config.getoption('--historical-receipt-report'):
        raise pytest.UsageError('FR3 requires --historical-receipt-report for auditable acceptance')
    policy = authority(config.rootpath)
    present = {item.nodeid for item in items}
    mapping = {old: new for old, new in policy['supersedes'].items() if old in present}
    for old, new in mapping.items():
        if new not in present:
            raise pytest.UsageError('FR3 requires the named successor alongside '+old+': '+new)
    originals = [item for item in items if item.nodeid in mapping]
    items[:] = [item for item in items if item.nodeid not in mapping]
    config._fr3_superseded = mapping
    config._fr3_outcomes = {}
    config.hook.pytest_deselected(items=originals)
    for item in items:
        predecessors = [old for old, new in mapping.items() if new == item.nodeid]
        if predecessors:
            item.user_properties.append(('fr3_supersedes', predecessors[0]))
            item.user_properties.append(('original_status', policy['historical_original_status']))


@pytest.hookimpl(wrapper=True)
def pytest_runtest_makereport(item, call):
    report = yield
    outcomes = getattr(item.config, '_fr3_outcomes', None)
    if outcomes is not None and item.nodeid in getattr(item.config, '_fr3_superseded', {}).values():
        if report.when == 'call' or report.failed:
            outcomes[item.nodeid] = report.outcome
    return report


@pytest.hookimpl(tryfirst=True)
def pytest_sessionfinish(session):
    config = session.config
    if config.getoption('--historical-receipt-successor') != 'fr3':
        return
    destination = config.getoption('--historical-receipt-report')
    if not destination:
        return
    mapping = getattr(config, '_fr3_superseded', {})
    outcomes = getattr(config, '_fr3_outcomes', {})
    receipt = {'policy': 'fr3', 'original_status': 'SUPERSEDED_ARCHIVAL_REQUIREMENT — NOT_EXECUTED_UNDER_FR3',
        'original_method': 'Physical presence and Path.read_bytes for all 1014 historical artifact files',
        'successor_method': '1011 physical historical artifacts,3 reconstructed byte checks,3 pinned Git object identities; no restricted semantic claim',
        'originals_not_reported_passed': True, 'mapping': mapping,
        'dispositions': {old: {'successor': new, 'original': 'NOT_EXECUTED_UNDER_FR3',
                             'successor_result': outcomes.get(new, 'NOT_EXECUTED')} for old, new in mapping.items()}}
    unacceptable = {new: outcomes.get(new, 'NOT_EXECUTED') for new in mapping.values()
                    if outcomes.get(new) != 'passed'}
    if unacceptable:
        receipt['mandatory_successor_failures'] = unacceptable
        session.exitstatus = pytest.ExitCode.TESTS_FAILED
    try:
        receipt['current_verification'] = verify(config.rootpath)
    except Exception as error:
        receipt['current_verification_error'] = type(error).__name__ + ': ' + str(error)
        session.exitstatus = pytest.ExitCode.TESTS_FAILED
    path = Path(destination)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(receipt, indent=2)+'\n')


def pytest_terminal_summary(terminalreporter, config):
    mapping = getattr(config, '_fr3_superseded', {})
    if mapping:
        terminalreporter.section('FR3 explicit archival supersession (originals not passed)')
        for old, new in mapping.items():
            terminalreporter.write_line('NOT_EXECUTED_UNDER_FR3: '+old+' -> '+new)
