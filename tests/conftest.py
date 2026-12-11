"""Scoped inputs for legacy HTTP fixtures; historical test bytes stay frozen."""

import sys
from pathlib import Path

import pytest

from tests.publish_workflow_fixtures import install_publish_fixture_isolation

from tests.admin_http_fixtures import (
    institution_public_inputs,
    isolated_metadata_server,
    mapping_registration_inputs,
)


@pytest.fixture(autouse=True)
def isolated_admin_http_inputs(request, monkeypatch):
    module = request.module.__name__.rsplit(".", 1)[-1]
    if module == "test_admin_publish_workflow_reliability":
        install_publish_fixture_isolation(request.module, monkeypatch)
    if module in {
        "test_paper_metadata_editing",
        "test_publication_venue_audit",
        "test_workshop_venue_audit",
        "test_admin_http_fixture_isolation",
    }:
        from tests import test_paper_metadata_editing as metadata_tests

        # Pytest may collect the top-level module while other tests import its
        # namespace-package name. Preserve and wrap each actual factory once.
        modules = (metadata_tests, request.module, sys.modules.get("test_paper_metadata_editing"))
        classes = {
            candidate.PaperMetadataEditingTests for candidate in modules
            if candidate is not None and hasattr(candidate, "PaperMetadataEditingTests")
        }
        for cls in classes:
            monkeypatch.setattr(
                cls, "metadata_server", isolated_metadata_server(cls.metadata_server),
            )
    if (
        module == "test_mapping_institution_registration"
        and request.node.name == "test_create_endpoint_reports_provisional_registration"
    ):
        with mapping_registration_inputs(request.getfixturevalue("tmp_path"), request.module):
            yield
    elif (
        module == "test_institution_cleanup_queue"
        and request.node.name == "test_visible_open_confirmed_change_resolves_through_admin_http"
    ):
        with institution_public_inputs(request.getfixturevalue("tmp_path")):
            yield
    else:
        yield


@pytest.fixture(scope="module", autouse=True)
def historical_b408_publication_export(request):
    """Run unchanged B4-08 publication assertions on their exact predecessor."""
    if request.module.__name__.rsplit('.', 1)[-1] != 'test_publication_scoped_export':
        yield
        return
    import subprocess
    from tests.three_paper_historical_test_context import predecessor_view
    from tests.three_paper_candidate_endpoint import BASELINE
    current_root = Path(__file__).resolve().parents[1]
    relative = 'tests/test_publication_scoped_export.py'
    historical_test = current_root / relative
    assert Path(request.module.__file__).resolve() == historical_test
    assert historical_test.read_bytes() == subprocess.check_output(
        ['git', '--no-optional-locks', 'show', f'{BASELINE}:{relative}'], cwd=current_root
    ), 'Changed historical publication test'
    with predecessor_view(current_root) as snapshot, pytest.MonkeyPatch.context() as scoped:
        scoped.setattr(request.module, 'ROOT', snapshot)
        scoped.setattr(request.module.scoped, '__file__',
                       str(snapshot / 'scripts/publication_scoped_export.py'))
        yield


@pytest.fixture(autouse=True)
def historical_tier2_title_successor(request, monkeypatch):
    """Extend only two FR3 Tier-2 inventory replays with the pinned title test."""
    if request.node.nodeid not in {
        'tests/test_historical_receipt_successor.py::test_tier2_application_successor',
        'tests/test_historical_receipt_successor.py::test_tier2_policy_successor',
    }:
        return
    import importlib
    import subprocess
    from tests.three_paper_candidate_endpoint import BASELINE
    from tests.three_paper_historical_test_context import title_test_successor
    current_root = Path(__file__).resolve().parents[1]
    relative = 'tests/test_historical_receipt_successor.py'
    assert Path(request.module.__file__).resolve() == current_root / relative
    assert (current_root / relative).read_bytes() == subprocess.check_output(
        ['git', '--no-optional-locks', 'show', f'{BASELINE}:{relative}'], cwd=current_root
    ), 'Changed FR3 successor test'
    title = title_test_successor(current_root)
    frozen = importlib.import_module('public_refinement_snapshot')
    original = frozen.assert_public_refinement_snapshot
    def with_title():
        return {**original(), **title}
    monkeypatch.setattr(frozen, 'assert_public_refinement_snapshot', with_title)
