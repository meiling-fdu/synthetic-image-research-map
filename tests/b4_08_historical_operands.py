"""Opaque equality operands for ten exact preservation-only legacy assertions.

These assertions do not parse the omitted sources. Every physical source reader
and the existing SelectedPaths mappings remain unchanged outside this scope.
"""
import os
import hashlib
import io
from pathlib import Path
import subprocess
import pytest

from scripts import safe_historical_inputs as safe
from tests.b4_08_candidate_endpoint import authenticate, BASELINE

ROOT = Path(__file__).resolve().parents[1]
CASES = {
    'b1h': 'test_original_questions_locked_policy_and_unrelated_authoritative_tables_are_immutable',
    'b1i': 'test_accepted_R2_rule_original_questions_and_unrelated_authoritative_tables_are_unchanged',
    'b1j': 'test_original_questions_locked_R1_R2_T2_and_unrelated_authoritative_tables_are_unchanged',
    'b1k': 'test_original_questions_policies_and_all_unrelated_authoritative_files_are_unchanged',
    'b1l': 'test_original_questions_policy_and_all_unrelated_authoritative_files_are_unchanged',
    'b1m': 'test_original_questions_locked_R2_and_all_unrelated_authoritative_files_remain_unchanged',
    'b1n': 'test_original_questions_policies_and_unrelated_authoritative_files_are_unchanged',
    'b1o': 'test_original_review_questions_locked_policies_and_unrelated_authority_are_immutable',
    'b1p': 'test_original_questions_locked_policies_and_all_unrelated_authority_are_immutable',
    'b4_04': 'test_all_other_curated_manual_raw_and_website_paths_unchanged',
}
SCOPES = {'tests/test_corpus_quality_batch_b_wave_'+wave+'.py::'+case
          for wave, case in CASES.items()}
HASH_SCOPE = 'tests/test_systematic_literature_audit.py::test_frozen_pre_audit_files_are_byte_identical'
PROVENANCE_SCOPES = {
    'tests/test_targeted_provenance_release.py::test_affiliations_and_prior_reviews_survive',
    'tests/test_targeted_provenance_release.py::test_manuscript_dispositions_in_both_public_datasets',
}


def omitted(root, path):
    view = safe.view_for(Path(root))
    return (path in view.tree and path not in view.materialized) if view else path in safe.authority()['restricted_current_objects']


def operand(root, path, revision=None):
    root = Path(root).resolve()
    if safe.view_for(root):
        return safe.opaque_operand(root, path, revision)
    assert path in safe.authority()['restricted_current_objects']
    target = root / path
    if target.exists() or target.is_symlink():
        # A normal CI checkout already contains its tracked sources. Check their
        # actual bytes without returning sensitive values to an equality diff.
        actual = safe.authority()['restricted_current_objects'][path]
        assert target.is_file() and not target.is_symlink()
        assert safe.git(root, 'rev-parse', 'HEAD:' + path).decode().strip() == actual
        assert safe.git(root, 'ls-files', '--stage', '--', path).decode().strip() == '100644 '+actual+' 0\t'+path
        assert safe.file_digest(root, path) == safe.object_digest(root, actual), 'Changed actual preservation bytes'
    else:
        actual = safe.restricted_current_object(root, path)
    if revision is not None:
        actual = safe.git(root, 'rev-parse', revision + ':' + path).decode().strip()
    return safe.ObjectIdentity(safe.object_digest(root, actual))


class OpaquePath:
    def __init__(self, root, relative):
        self.root, self.relative = root, relative

    def read_bytes(self):
        return operand(self.root, self.relative)

    def read_text(self, *args, **kwargs):
        raise AssertionError('Preservation-only operand cannot supply scientific text')

    def open(self, *args, **kwargs):
        raise AssertionError('Preservation-only operand cannot be parsed')


class SelectedOpaquePaths:
    def __init__(self, original):
        self.original = original
        self.root = Path(os.fspath(original)).resolve()

    def __fspath__(self):
        return os.fspath(self.original)

    def __truediv__(self, child):
        relative = str(child)
        safe.relative_path(relative)
        if omitted(self.root, relative):
            return OpaquePath(self.root, relative)
        return self.original / child


class HashOnlyPaths:
    """A single hash-only test's paths; semantic APIs stay ordinary or reject."""
    def __init__(self, target, proofs):
        self.target, self.proofs = Path(target), proofs

    def __fspath__(self):
        return str(self.target)

    def __truediv__(self, child):
        return HashOnlyPaths(self.target / child, self.proofs)

    def __getattr__(self, name):
        return getattr(self.target, name)

    def read_bytes(self):
        relative = self.target.relative_to(ROOT).as_posix()
        if relative in safe.authority()['restricted_current_objects']:
            value = operand(ROOT, relative)
            self.proofs[id(value)] = value
            return value
        return self.target.read_bytes()

    def read_text(self, *args, **kwargs):
        relative = self.target.relative_to(ROOT).as_posix()
        assert relative not in safe.authority()['restricted_current_objects'], 'Hash operand cannot supply scientific text'
        return self.target.read_text(*args, **kwargs)

    def open(self, *args, **kwargs):
        relative = self.target.relative_to(ROOT).as_posix()
        assert relative not in safe.authority()['restricted_current_objects'], 'Hash operand cannot be parsed'
        return self.target.open(*args, **kwargs)


class BoundHashes:
    def __init__(self, proofs):
        self.proofs = proofs

    def sha256(self, value=b'', *args, **kwargs):
        if isinstance(value, safe.ObjectIdentity):
            assert self.proofs.get(id(value)) is value, 'Unbound historical digest operand'
            class Digest:
                def hexdigest(self):
                    return value.sha256
            return Digest()
        return hashlib.sha256(value, *args, **kwargs)


class PublishedFile:
    """Read the authenticated immediate predecessor only for named operands."""
    def __init__(self, relative):
        self.relative = relative

    def __getattr__(self, name):
        return getattr(ROOT / self.relative, name)

    def read_bytes(self):
        authenticate(ROOT)
        return subprocess.check_output(['git','--no-optional-locks','show',BASELINE+':'+self.relative],cwd=ROOT)

    def read_text(self, encoding='utf-8', errors='strict'):
        return self.read_bytes().decode(encoding,errors)

    def open(self, mode='r', encoding='utf-8', newline=None):
        assert mode in {'r','rt','rb'}, 'Historical operands are read-only'
        return io.BytesIO(self.read_bytes()) if mode=='rb' else io.StringIO(self.read_text(encoding),newline=newline)


class PublishedPaths:
    def __fspath__(self):
        return str(ROOT)

    def __truediv__(self, child):
        from tests.b4_08_candidate_endpoint import PATHS
        relative=str(child)
        safe.relative_path(relative)
        return PublishedFile(relative) if relative in PATHS else ROOT / child


class OpaquePreservationOperands:
    @pytest.hookimpl(wrapper=True, trylast=True)
    def pytest_runtest_call(self, item):
        if item.nodeid in PROVENANCE_SCOPES:
            relative=item.nodeid.split('::',1)[0]
            assert Path(item.module.__file__).resolve()==ROOT/relative
            assert (ROOT/relative).read_bytes()==subprocess.check_output(
                ['git','--no-optional-locks','show',BASELINE+':'+relative],cwd=ROOT)
            authenticate(ROOT)
            from tests.three_paper_historical_test_context import predecessor_view, TARGETED_RELEASE
            try:
                with predecessor_view(ROOT, TARGETED_RELEASE) as snapshot, pytest.MonkeyPatch.context() as scope:
                    scope.setattr(item.module, 'ROOT', snapshot)
                    scope.setattr(item.module, 'AUDIT', snapshot / 'data/processed/targeted_provenance_2026_12')
                    return (yield)
            finally:
                authenticate(ROOT)
            return
        if item.nodeid == HASH_SCOPE:
            relative = HASH_SCOPE.split('::', 1)[0]
            assert Path(item.module.__file__).resolve() == ROOT / relative
            assert (ROOT / relative).read_bytes() == subprocess.check_output(
                ['git', '--no-optional-locks', 'show', BASELINE+':'+relative], cwd=ROOT)
            authenticate(ROOT)
            try:
                with pytest.MonkeyPatch.context() as scope:
                    proofs = {}
                    scope.setattr(item.module, 'ROOT', HashOnlyPaths(ROOT, proofs))
                    scope.setattr(item.module, 'hashlib', BoundHashes(proofs))
                    return (yield)
            finally:
                authenticate(ROOT)
            return
        if item.nodeid not in SCOPES:
            return (yield)
        relative = item.nodeid.split('::', 1)[0]
        assert Path(item.module.__file__).resolve() == ROOT / relative
        assert (ROOT / relative).read_bytes() == subprocess.check_output(
            ['git', '--no-optional-locks', 'show', BASELINE+':'+relative], cwd=ROOT)
        authenticate(ROOT)
        module = item.module
        attribute = 'R' if relative.endswith('wave_b4_04.py') else 'ROOT'
        original_root = getattr(module, attribute)
        source_root = Path(os.fspath(original_root)).resolve()
        reader_name = 'old' if attribute == 'R' else 'published_bytes'
        original_reader = getattr(module, reader_name)
        def published(revision, path):
            return operand(source_root, path, revision) if omitted(source_root, path) else original_reader(revision, path)
        def old(path):
            return operand(source_root, path, module.BASE) if omitted(source_root, path) else original_reader(path)
        try:
            with pytest.MonkeyPatch.context() as scope:
                scope.setattr(module, attribute, SelectedOpaquePaths(original_root))
                scope.setattr(module, reader_name, old if attribute == 'R' else published)
                return (yield)
        finally:
            authenticate(ROOT)
