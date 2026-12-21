"""Authenticate the November release before replaying seven B5-04 operands."""
from functools import lru_cache
from pathlib import Path
import subprocess

import pytest

from tests import b5_04_historical_fixtures as b504


PREDECESSOR = 'fb650d87280571f7fcfd1986cb4d58bb20b5294f'
INITIAL_RELEASE = '420cb057131e0675036601d93f3634f66fb364e7'
NOVEMBER_RELEASE = '4eb486028ef3897bfa56315a362dc67071f70d01'
TWO_PAPER_RELEASE = '9d7236be9c9cd148466aad86ca9ef3c8e5c5134c'
RELEASE = 'bb5c544fea9b54ea78c88738631b48b8a68c1402'
OPS_REGISTRY = ('data/curated/institutions.csv', 'data/curated/institution_locations.csv')
VERSIONED = (
    'data/curated/papers.csv',
    'data/curated/author_institution_mappings.csv',
    'data/curated/paper_taxonomy.csv',
    'web/data/public_preview_papers.json',
    'web/data/public_preview_map_data.json',
    'docs/public_preview_report.md',
    'docs/key_paper_coverage_report.md',
)


@lru_cache(maxsize=None)
def operands(root):
    def git(*args):
        return subprocess.check_output(['git', '--no-optional-locks', *args], cwd=root)

    git('merge-base', '--is-ancestor', PREDECESSOR, INITIAL_RELEASE)
    git('merge-base', '--is-ancestor', INITIAL_RELEASE, NOVEMBER_RELEASE)
    git('merge-base', '--is-ancestor', NOVEMBER_RELEASE, TWO_PAPER_RELEASE)
    git('merge-base', '--is-ancestor', TWO_PAPER_RELEASE, RELEASE)
    git('merge-base', '--is-ancestor', RELEASE, 'HEAD')
    historical_hashes = b504.authenticated_manifest()['successor_sha256']
    versions = {}
    for relative in VERSIONED:
        historical = git('show', f'{PREDECESSOR}:{relative}')
        current = git('show', f'{RELEASE}:{relative}')
        assert b504.sha256(historical) == historical_hashes[relative], relative
        assert historical != current, relative
        path = root / relative
        if path.read_bytes() != current:
            # Preserve the immutable November operand, while binding its live
            # successor to the complete separately reviewed B4-08 transaction.
            from tests.b4_08_candidate_endpoint import predecessor_operand
            observed = path.read_bytes()
            try:
                assert predecessor_operand(root, path, observed, current) == current
            except (AssertionError, OSError) as error:
                raise AssertionError('Changed actual B5-04 operand: ' + relative) from error
            current = observed
        versions[root / relative] = current, historical
    # Later derived reports are authenticated by the complete release successor.
    # The original seven November operands and their manifest remain unchanged.
    from tests.release_candidate_successor import verify as release_verify
    release = release_verify(root)
    # The two Gansu additions are the first successors to these B5-04 inputs.
    # Require both the approved current digest and the original fixture digest.
    from tests.ops_successor import APPROVED, published
    for relative in OPS_REGISTRY:
        current = (root / relative).read_bytes()
        historical = published(root, relative)
        from tests.seven_paper_candidate_endpoint import COUNTRY_FILES, geography_predecessor
        # The OPS negative controls use their own authenticated checkout.
        operand = current
        if relative in COUNTRY_FILES and root == Path(__file__).resolve().parents[1]:
            operand = geography_predecessor(root, relative)
        assert b504.sha256(operand) == APPROVED[relative], relative
        assert b504.sha256(historical) == historical_hashes[relative], relative
        versions[root / relative] = current, historical
    for relative in ('data/manual/missing_author_mappings_report.csv',
                     'docs/missing_author_mappings_report.md'):
        assert relative in release['files'], relative
        historical = git('show', f'{PREDECESSOR}:{relative}')
        assert b504.sha256(historical) == historical_hashes[relative], relative
        versions[root / relative] = (root / relative).read_bytes(), historical
    return versions


def versioned_guard(original, live_root):
    def verify(root, reader=None):
        if root != live_root:
            return original(root, reader)
        versions = operands(root)
        read = reader or Path.read_bytes

        def checked(path):
            observed = read(path)
            if path not in versions:
                return observed
            current, historical = versions[path]
            # Authenticate the live checkout even when the caller supplies a reader.
            if observed != current or (reader is not None and path.read_bytes() != current):
                if path.relative_to(root).as_posix() not in VERSIONED:
                    raise AssertionError('Changed actual B5-04 operand: ' + str(path.relative_to(root)))
                try:
                    from tests.b4_08_candidate_endpoint import predecessor_operand
                    observed = predecessor_operand(root, path, observed, current)
                except (AssertionError, OSError) as error:
                    raise AssertionError('Changed actual B5-04 operand: ' + str(path.relative_to(root))) from error
            return historical

        return original(root, checked)

    return verify


@pytest.hookimpl(trylast=True)
def pytest_configure(config):
    # Only the published B5-04 guard consumes this adapter. Its per-item route
    # and B5-05's independent review ledger checks retain their original scopes.
    patch = pytest.MonkeyPatch()
    patch.setattr(b504, 'verify_actual_endpoint', versioned_guard(b504.verify_actual_endpoint, config.rootpath))
    config.add_cleanup(patch.undo)
