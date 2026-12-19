"""Authenticated predecessor view for tests of the earlier B4-08 release.

The current three-paper candidate is verified first. The predecessor is a
local shared-object sparse clone; restricted historical checklists are never
materialized, and no live operational file is changed.
"""
from contextlib import contextmanager
import hashlib
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from tests.three_paper_candidate_endpoint import BASELINE
from tests.release_candidate_successor import current_successor as verify, BASELINE as RELEASE_BASELINE

RESTRICTED = (
    'data/manual/key_papers.csv',
    'data/manual/key_papers_enriched.csv',
    'data/manual/key_paper_supplement_candidates.csv',
    'data/processed/systematic_tier1_2026_09/baseline/data/manual/key_papers.csv',
    'data/processed/systematic_tier1_2026_09/baseline/data/manual/key_papers_enriched.csv',
    'data/processed/systematic_tier1_2026_09/baseline/data/manual/key_paper_supplement_candidates.csv',
)


TARGETED_RELEASE = 'bb5c544fea9b54ea78c88738631b48b8a68c1402'
TITLE_TEST = 'tests/test_title_normalization.py'
TITLE_BASELINE_SHA256 = 'e783e3ad82c9ada50f36df7279ddd05d9ffd2f0decf1f7f97e43edc18a3f27d4'
TITLE_SUCCESSOR_SHA256 = 'b75cf4bb8bab163b57f4e1b0e8977d28d4ea2daa093102b814d3653fc01c058d'


def title_test_successor(root):
    root = Path(root).resolve()
    verify(root)
    baseline = subprocess.check_output(
        ['git', '--no-optional-locks', 'show', f'{BASELINE}:{TITLE_TEST}'], cwd=root)
    assert hashlib.sha256(baseline).hexdigest() == TITLE_BASELINE_SHA256
    path = root / TITLE_TEST
    assert path.is_file() and not path.is_symlink()
    assert hashlib.sha256(path.read_bytes()).hexdigest() == TITLE_SUCCESSOR_SHA256
    return {TITLE_TEST: TITLE_SUCCESSOR_SHA256}


@contextmanager
def predecessor_view(root, revision=BASELINE):
    root = Path(root).resolve()
    verify(root)
    from tests.seven_paper_candidate_endpoint import BASELINE as LITERATURE_BASELINE
    assert revision in (BASELINE, TARGETED_RELEASE, RELEASE_BASELINE, LITERATURE_BASELINE), 'Unapproved historical revision'
    with TemporaryDirectory(prefix='three-paper-b408-predecessor-') as directory:
        snapshot = Path(directory).resolve() / 'checkout'
        subprocess.run(['git', 'clone', '--shared', '--no-checkout', str(root), str(snapshot)],
                       check=True, capture_output=True)
        patterns = ['/*', *(f'!/{path}' for path in RESTRICTED)]
        subprocess.run(['git', '-C', str(snapshot), 'sparse-checkout', 'set', '--no-cone', *patterns],
                       check=True, capture_output=True)
        subprocess.run(['git', '-C', str(snapshot), 'checkout', '--detach', revision],
                       check=True, capture_output=True)
        assert subprocess.check_output(['git', '-C', str(snapshot), 'rev-parse', 'HEAD'],
                                       text=True).strip() == revision
        for relative in RESTRICTED:
            path = snapshot / relative
            assert not path.exists() and not path.is_symlink(), relative
            assert subprocess.check_output(['git', '-C', str(snapshot), 'ls-files', '-v', '--', relative],
                                           text=True).startswith('S '), relative
        subprocess.run([sys.executable, 'scripts/restore_historical_test_fixtures.py'],
                       cwd=snapshot, check=True, capture_output=True)
        for relative in RESTRICTED:
            path = snapshot / relative
            assert not path.exists() and not path.is_symlink(), relative
        yield snapshot
