"""Positive and negative controls for the exact three-paper successor."""
import json
from pathlib import Path

import pytest

from tests import three_paper_candidate_endpoint as successor

ROOT = Path(__file__).resolve().parents[1]


def payloads():
    policy = successor.verify(ROOT)
    before = {path: successor.git(ROOT, 'show', successor.BASELINE + ':' + path)
              for path in policy['files']}
    after = {path: (ROOT / path).read_bytes() for path in policy['files']}
    return policy, before, after


def test_exact_successor_preserves_all_historical_public_keys():
    policy, before, after = payloads()
    successor.verify_semantics(before, after, policy)
    assert policy['files']['data/curated/review_decisions.csv']['baseline_sha256'] == (
        policy['files']['data/curated/review_decisions.csv']['candidate_sha256'])


@pytest.mark.parametrize('relative,changed', [
    ('data/curated/papers.csv', lambda value: value.replace(b'Ji Li; Kai Wang', b'Ji Li; Kai Weng', 1)),
    ('data/curated/review_decisions.csv', lambda value: value + b'\nunauthorized\n'),
    ('data/curated/publication_details.json', lambda value: value.replace(b'"accepted"', b'"published"')),
])
def test_unauthorized_canonical_or_review_change_is_rejected(relative, changed):
    policy, before, after = payloads()
    after[relative] = changed(after[relative])
    assert after[relative] != (ROOT / relative).read_bytes()
    with pytest.raises(AssertionError):
        successor.verify_semantics(before, after, policy)


def test_public_relationship_removal_is_rejected():
    policy, before, after = payloads()
    path = 'web/data/public_preview_map_data.json'
    data = json.loads(after[path])
    old = successor.records(before[path])
    removed = successor.relationship(old[0])
    data['records'] = [row for row in data['records'] if successor.relationship(row) != removed]
    after[path] = json.dumps(data).encode()
    with pytest.raises(AssertionError, match='Historical public identity or map relationship removed'):
        successor.verify_semantics(before, after, policy)


def test_extra_public_identity_is_rejected():
    policy, before, after = payloads()
    path = 'web/data/public_preview_papers.json'
    data = json.loads(after[path])
    data['records'].append({**data['records'][0], 'paper_id': 'curated:unauthorized'})
    after[path] = json.dumps(data).encode()
    with pytest.raises(AssertionError):
        successor.verify_semantics(before, after, policy)


def test_manifest_authorization_hash_cannot_be_changed(monkeypatch):
    monkeypatch.setattr(successor, 'MANIFEST_SHA256', '0' * 64)
    with pytest.raises(AssertionError, match='Unreviewed three-paper successor manifest'):
        successor.verify(ROOT)


def test_unrelated_public_field_change_fails_whole_file_authorization(monkeypatch):
    target = (ROOT / 'web/data/public_preview_papers.json').resolve()
    original = Path.read_bytes

    def corrupted(path):
        value = original(path)
        if Path(path).resolve() == target:
            changed = value.replace(b'Verified', b'Corrupt!', 1)
            assert changed != value
            return changed
        return value

    monkeypatch.setattr(Path, 'read_bytes', corrupted)
    with pytest.raises(AssertionError, match='Unauthorized current change: web/data/public_preview_papers.json'):
        successor.verify(ROOT)


def test_reviewed_title_test_successor_is_exact(monkeypatch):
    from tests.three_paper_historical_test_context import title_test_successor, TITLE_TEST
    assert title_test_successor(ROOT) == {TITLE_TEST: 'b75cf4bb8bab163b57f4e1b0e8977d28d4ea2daa093102b814d3653fc01c058d'}
    target = (ROOT / TITLE_TEST).resolve()
    original = Path.read_bytes

    def corrupted(path):
        value = original(path)
        return value + b'\n# unauthorized\n' if Path(path).resolve() == target else value

    monkeypatch.setattr(Path, 'read_bytes', corrupted)
    with pytest.raises(AssertionError):
        title_test_successor(ROOT)
