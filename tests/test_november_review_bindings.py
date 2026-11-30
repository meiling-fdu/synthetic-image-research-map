import json

import pytest

from tests import november_review_bindings as versions
from tests.november_publication_endpoint import PREDECESSOR, RELEASE


def test_review_scope_cannot_acquire_an_extra_case():
    scopes = {**versions.SCOPES, 'unrelated::case': ['web_assets']}
    with pytest.raises(AssertionError, match='Unreviewed November assertion scope'):
        versions.load_scopes(json.dumps(scopes).encode())


@pytest.mark.parametrize('paper_id', sorted(versions.IMPORT_IDS | versions.URL_IDS | {versions.HELD_ID, versions.AEGIS_ID}))
def test_changed_source_or_live_identity_cannot_replay_a_reviewed_row(paper_id):
    reviewed = versions.endpoint_table(RELEASE, 'papers')[paper_id]
    original = versions.endpoint_table(PREDECESSOR, 'papers')[paper_id]
    assert original != reviewed
    assert versions.prior_row('papers', paper_id, reviewed) == original
    for invalid in (original, {**reviewed, 'title': 'Unreviewed'}, {**reviewed, 'paper_id': 'different'}):
        with pytest.raises(AssertionError, match='Changed November papers row'):
            versions.prior_row('papers', paper_id, invalid)


def test_independent_paper_cannot_acquire_an_authorized_update():
    with pytest.raises(AssertionError, match='Unreceipted November record'):
        versions.prior_row('papers', 'unrelated', {})


def test_historical_website_gate_rejects_live_asset_tampering(tmp_path, monkeypatch):
    relative = 'web/paper_link_helpers.js'
    path = tmp_path / relative
    path.parent.mkdir()
    expected = versions.published_bytes(RELEASE, relative)
    path.write_bytes(expected)
    monkeypatch.setattr(versions, 'ROOT', tmp_path)
    assert versions.historical_bytes(relative) == versions.published_bytes(PREDECESSOR, relative)
    path.write_bytes(expected + b' changed')
    with pytest.raises(AssertionError, match='Changed November file'):
        versions.historical_bytes(relative)


def test_november_source_authorization_rejects_edited_consumer(tmp_path, monkeypatch):
    import public_refinement_snapshot as history

    relative = 'scripts/admin_review_queues.py'
    path = tmp_path / relative
    path.parent.mkdir(parents=True)
    source = versions.published_bytes(history.NOVEMBER_SOURCE_SUCCESSOR, relative)
    path.write_bytes(source + b' unreviewed')
    monkeypatch.setattr(history, 'ROOT', tmp_path)
    monkeypatch.setattr(history, 'committed_bytes', versions.published_bytes)
    monkeypatch.setattr(history, 'assert_public_refinement_snapshot', lambda: {})
    monkeypatch.setattr(history, 'assert_b1a_test_successor', lambda: {})
    baseline = {relative: history.committed_digest(PREDECESSOR, relative)}
    with pytest.raises(AssertionError, match='admin_review_queues'):
        history.assert_historical_integrity_with_public_refinement(lambda: {}, baseline)
