from pathlib import Path

import pytest

from tests import b5_04_historical_fixtures as b504
from tests import november_publication_endpoint as endpoint


ROOT = Path(__file__).resolve().parents[1]


def test_reviewed_additions_preserve_the_original_historical_checksum():
    path = ROOT / 'data/curated/papers.csv'
    current, historical = endpoint.operands(ROOT)[path]
    assert current == path.read_bytes()
    assert current.count(b'\n') > historical.count(b'\n')
    assert b504.sha256(historical) == '6ac7c17fbdb0a21d4f61c789e5c3973d2ea1c773fa38fb0df9d366bbd6ebee13'
    read_operand = endpoint.versioned_guard(lambda root, read: read(path), ROOT)
    assert read_operand(ROOT) == historical


@pytest.mark.parametrize('relative', endpoint.VERSIONED)
def test_rollback_and_tampering_cannot_be_replayed_as_history(relative):
    path = ROOT / relative
    current, historical = endpoint.operands(ROOT)[path]
    guard = endpoint.versioned_guard(lambda root, read: read(path), ROOT)
    for bad in (current + b'!', historical, historical + b'!'):
        with pytest.raises(AssertionError, match='Changed actual B5-04 operand'):
            guard(ROOT, lambda operand: bad)


def test_reader_cannot_hide_a_live_edit(monkeypatch):
    path = ROOT / 'data/curated/papers.csv'
    current, _ = endpoint.operands(ROOT)[path]
    original = Path.read_bytes
    monkeypatch.setattr(Path, 'read_bytes', lambda p: b'changed' if p == path else original(p))
    guard = endpoint.versioned_guard(lambda root, read: read(path), ROOT)
    with pytest.raises(AssertionError, match='Changed actual B5-04 operand'):
        guard(ROOT, lambda operand: current)


def test_prior_integration_cannot_stand_in_for_the_formatted_release():
    from tests.corpus_quality_test_helpers import published_bytes

    relative = 'data/curated/papers.csv'
    path = ROOT / relative
    earlier = published_bytes(endpoint.INITIAL_RELEASE, relative)
    assert earlier != path.read_bytes()
    guard = endpoint.versioned_guard(lambda root, read: read(path), ROOT)
    with pytest.raises(AssertionError, match='Changed actual B5-04 operand'):
        guard(ROOT, lambda operand: earlier)

def test_prior_november_publication_cannot_replace_current_endpoint():
    from tests.corpus_quality_test_helpers import published_bytes

    path = ROOT / 'web/data/public_preview_papers.json'
    control = endpoint.versioned_guard(lambda root, read: read(path), ROOT)
    for commit in (endpoint.NOVEMBER_RELEASE, endpoint.TWO_PAPER_RELEASE):
        previous = published_bytes(commit, path.relative_to(ROOT).as_posix())
        with pytest.raises(AssertionError, match='Changed actual B5-04 operand'):
            control(ROOT, lambda operand: previous)
