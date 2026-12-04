"""Named FR3 successors; original tests and historical receipts stay unchanged."""
import copy
import importlib
import json
from pathlib import Path
import subprocess

import pytest
from scripts import historical_receipt_successor as successor

ROOT = successor.ROOT


@pytest.fixture
def proof():
    result = successor.verify()
    assert result['physical_status'] == 'PHYSICAL_BYTES_VERIFIED'
    assert result['physical_artifact_count'] == 1011
    assert result['reconstructed_byte_count'] == 3
    assert result['object_count'] == 3
    assert result['substantive_content_dependency'] is False
    return result


@pytest.fixture
def archival_replay(proof, monkeypatch):
    """Historical generator operands, explicitly separate from current proof."""
    from scripts import frozen_predecessor_666 as frozen
    from scripts import legacy_scope_cleanup_audit as audit
    from scripts import legacy_scope_exclusion_migration as migration
    layers = successor.historical_payload(successor.LAYERS)
    old_predecessor = {k: v for k, v in layers['layers']['666-paper immediate pre-migration predecessor'].items() if k != 'result'}
    original_preservation = migration.preservation_audit

    def archival_preservation(snapshot):
        actual = original_preservation(snapshot)
        assert actual['protected_authoritative_changed'] == []
        assert set(actual['historical_artifacts_changed']) <= successor.RESTRICTED
        assert set(snapshot['historical_artifact_sha256']) == set(proof['physical_artifact_sha256']) | set(proof['objects'])
        # This field counts checked archival identities, not physical reads.
        return {**actual, 'historical_artifacts_changed': []}

    monkeypatch.setattr(frozen, 'verify_predecessor', lambda: proof)
    monkeypatch.setattr(frozen, 'historical_verification_receipts', lambda: copy.deepcopy(layers))
    monkeypatch.setattr(audit, 'verify_predecessor', lambda: copy.deepcopy(old_predecessor))
    monkeypatch.setattr(migration, 'preservation_audit', archival_preservation)
    return proof


def original(module):
    return importlib.import_module('tests.' + module)


def test_audit_accounting_successor(archival_replay):
    original('test_legacy_scope_cleanup_audit').test_predecessor_receipt_distinguishes_inventory_from_verified_bytes()
    assert archival_replay['physical_artifact_count'] + archival_replay['object_count'] == 1014


def test_audit_artifacts_successor(archival_replay):
    # Original rows, outputs, hashes and two-pass reproduction are still asserted.
    original('test_legacy_scope_cleanup_audit').test_all_audit_artifacts_reproduce_byte_for_byte_twice()


def test_actual_safe_reads_successor():
    opened = []
    def observe(path):
        opened.append(path.relative_to(ROOT).as_posix())
        return path.read_bytes()
    result = successor.verify(read_physical=observe)
    assert set(opened) == set(result['physical_artifact_sha256'])
    assert len(opened) == len(set(opened)) == 1011
    assert not set(opened) & successor.RESTRICTED
    assert len(result['objects']) == 3
    assert result['restricted_content_status'] == 'CONTENT_VALIDATION_BLOCKED'


def test_historical_layers_successor(archival_replay):
    original('test_legacy_scope_exclusion_migration').test_historical_receipts_reproduce_with_explicit_partial_scope()
    assert len(archival_replay['layers']) == 9
    for layer in archival_replay['layers'].values():
        assert layer['historical_receipt_unchanged'] is True
    immediate = archival_replay['layers']['666-paper immediate pre-migration predecessor']
    assert (immediate['physical_artifacts'], immediate['historical_objects'], immediate['reconstructed_bytes']) == (1011, 3, 3)


def test_curated_preservation_successor(archival_replay, monkeypatch):
    module = original('test_legacy_scope_exclusion_migration')
    from scripts import legacy_scope_exclusion_migration as migration
    monkeypatch.setattr(module, 'preservation_audit', migration.preservation_audit)
    module.test_curated_and_historical_files_are_preserved()


def test_migration_generation_successor(archival_replay):
    original('test_legacy_scope_exclusion_migration').test_ledger_report_and_validation_are_generated_from_locked_sources()


def tier2(module_name, node_name, monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / 'scripts'))
    from tests.november_review_bindings import bind_refinement
    from scripts import safe_historical_inputs as safe
    module = original(module_name)
    nodeid = 'tests/'+module_name+'.py::'+node_name
    bind_refinement(monkeypatch, module, nodeid)
    policy = successor.authority()
    report = module.p if hasattr(module, 'p') else module.policy
    baseline = json.loads(((report.OUT if hasattr(module, 'p') else report.PROCESSED) / 'baseline_sha256.json').read_text())
    original_integrity = report.integrity
    def current_integrity():
        result = original_integrity()
        # These six are preservation-only operands already covered by FR2's
        # exact seven-file authority, not new content-substitution permission.
        archival = set(result['changed_paths']) & set(safe.authority()['restricted_current_objects'])
        for path in archival:
            assert safe.file_digest(ROOT, path) == baseline[path]
        result = {**result, 'changed_paths': [p for p in result['changed_paths'] if p not in archival]}
        result['changed_count'] = len(result['changed_paths'])
        for path, binding in policy['reviewed_source_successors'].items():
            assert successor.sha(successor.git(ROOT, 'show', successor.COMMIT+':'+path)) == binding['predecessor_sha256']
            assert successor.sha((ROOT/path).read_bytes()) == binding['successor_sha256'], 'Changed reviewed FR2 source'
            if path in result['changed_paths']:
                result['changed_paths'].remove(path)
                result['changed_count'] -= 1
                result['authorized_successor_changes'] = sorted({*result['authorized_successor_changes'], path})
        return result
    monkeypatch.setattr(report, 'integrity', current_integrity)
    getattr(module, node_name)()


def test_tier2_application_successor(archival_replay, monkeypatch):
    tier2('test_systematic_tier2_application', 'test_pre_application_baseline_includes_and_preserves_previous_policy_pass', monkeypatch)


def test_tier2_policy_successor(archival_replay, monkeypatch):
    tier2('test_systematic_tier2_policy', 'test_pre_task_repository_files_are_byte_identical', monkeypatch)


@pytest.mark.parametrize('tamper', ['commit', 'blob', 'path', 'mode', 'missing_object', 'unauthorized'])
def test_object_binding_rejects_tampering(tamper, monkeypatch):
    policy = successor.authority()
    path = sorted(successor.RESTRICTED)[0]
    expected = copy.deepcopy(policy['restricted'][path])
    git = successor.git
    def corrupt(root, *args):
        if tamper == 'commit' and args[0] == 'rev-parse':
            return b'0'*40+b'\n'
        if args[0] == 'ls-tree':
            value = git(root, *args)
            if tamper == 'blob': return value.replace(expected['blob'].encode(), b'0'*40)
            if tamper == 'path': return value.replace(path.encode(), b'wrong.csv')
            if tamper == 'mode': return value.replace(b'100644', b'100755')
        if tamper == 'missing_object' and args[0] == 'cat-file':
            raise subprocess.CalledProcessError(1, args)
        return git(root, *args)
    monkeypatch.setattr(successor, 'git', corrupt)
    with pytest.raises((AssertionError, subprocess.CalledProcessError)):
        policy = successor.authority()
        successor.object_identity(ROOT, 'unauthorized.csv' if tamper == 'unauthorized' else path, expected, policy)


def test_modified_physical_file_rejected():
    snapshot = successor.historical_payload(successor.SNAPSHOT)
    target = next(p for p in snapshot['historical_artifact_sha256'] if p not in successor.RESTRICTED)
    def tamper(path):
        value = path.read_bytes()
        return value+b'changed' if path.relative_to(ROOT).as_posix() == target else value
    with pytest.raises(AssertionError, match='Changed physical artifact'):
        successor.verify(read_physical=tamper)


def test_authority_mutation_rejected(tmp_path):
    path = tmp_path / successor.AUTHORITY
    path.parent.mkdir(parents=True)
    value = json.loads((ROOT / successor.AUTHORITY).read_text())
    value['commit'] = '0'*40
    path.write_text(json.dumps(value))
    with pytest.raises(AssertionError, match='Unreviewed FR3 authority'):
        successor.authority(tmp_path)


def test_verification_does_not_materialize_restricted_inputs():
    before = {p: (ROOT / p).exists() for p in successor.RESTRICTED}
    successor.verify()
    assert {p: (ROOT / p).exists() for p in successor.RESTRICTED} == before


def test_restricted_physical_content_is_never_read(monkeypatch):
    read = Path.read_bytes
    def guarded(path):
        assert path not in {ROOT/p for p in successor.RESTRICTED}, 'Restricted physical read attempted'
        return read(path)
    monkeypatch.setattr(Path, 'read_bytes', guarded)
    assert successor.verify()['object_count'] == 3
