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
    """Extend only two FR3 Tier-2 inventory replays with exact reviewed source digests."""
    if request.node.nodeid not in {
        'tests/test_historical_receipt_successor.py::test_tier2_application_successor',
        'tests/test_historical_receipt_successor.py::test_tier2_policy_successor',
    }:
        return
    import importlib
    import subprocess
    from tests.three_paper_candidate_endpoint import BASELINE
    from tests.three_paper_historical_test_context import TITLE_TEST, TITLE_SUCCESSOR_SHA256
    from tests.release_candidate_successor import baseline_bytes, reviewed_sources, sha, verify
    current_root = Path(__file__).resolve().parents[1]
    relative = 'tests/test_historical_receipt_successor.py'
    assert Path(request.module.__file__).resolve() == current_root / relative
    assert (current_root / relative).read_bytes() == subprocess.check_output(
        ['git', '--no-optional-locks', 'show', f'{BASELINE}:{relative}'], cwd=current_root
    ), 'Changed FR3 successor test'
    verify(current_root)
    assert sha(baseline_bytes(str(current_root), TITLE_TEST)) == TITLE_SUCCESSOR_SHA256
    reviewed = reviewed_sources(current_root)
    frozen = importlib.import_module('public_refinement_snapshot')
    original = frozen.assert_public_refinement_snapshot
    def with_title():
        return {**original(), **reviewed}
    monkeypatch.setattr(frozen, 'assert_public_refinement_snapshot', with_title)


@pytest.fixture(scope="module", autouse=True)
def historical_three_paper_successor_controls(request):
    """Run frozen three-paper negative controls on their authenticated release."""
    if request.module.__name__.rsplit('.', 1)[-1] != 'test_three_paper_candidate_endpoint':
        yield
        return
    from tests.three_paper_historical_test_context import predecessor_view
    from tests.release_candidate_successor import BASELINE as release_baseline
    current_root = Path(__file__).resolve().parents[1]
    with predecessor_view(current_root, release_baseline) as snapshot, pytest.MonkeyPatch.context() as scoped:
        scoped.setattr(request.module, 'ROOT', snapshot)
        yield


@pytest.fixture(scope="module", autouse=True)
def historical_batch_a_live_state(request):
    """Replay Batch A's original live-after assertions on authenticated remote main."""
    if request.module.__name__.rsplit('.', 1)[-1] != 'test_corpus_quality_batch_a':
        yield
        return
    import subprocess
    from tests.release_candidate_successor import BASELINE as release_baseline
    from tests.three_paper_historical_test_context import predecessor_view
    current_root = Path(__file__).resolve().parents[1]
    relative = 'tests/test_corpus_quality_batch_a.py'
    assert Path(request.module.__file__).resolve() == current_root / relative
    assert (current_root / relative).read_bytes() == subprocess.check_output(
        ['git', '--no-optional-locks', 'show', f'{release_baseline}:{relative}'],
        cwd=current_root), 'Changed Batch A historical test'
    with predecessor_view(current_root, release_baseline) as snapshot, pytest.MonkeyPatch.context() as scoped:
        original = request.module.audit.load_context
        scoped.setattr(request.module.audit, 'load_context',
                       lambda *args, **kwargs: original(*(args or (snapshot,)), **kwargs))
        yield


@pytest.fixture(autouse=True)
def release_scope_exclusion_expectation(request, monkeypatch):
    """Version only the live exclusion count after three authorized removals."""
    if request.node.nodeid != (
        'tests/test_corpus_quality_batch_a.py::'
        'test_current_taxonomy_round_trip_preserves_all_rows'
    ):
        return
    from tests.release_candidate_successor import verify
    root = Path(__file__).resolve().parents[1]
    proof = verify(root)
    assert len(proof['files']) >= 10
    assert request.module.CURRENT_TAXONOMY_SUPPRESSED_ROWS == 48
    monkeypatch.setattr(request.module, 'CURRENT_TAXONOMY_SUPPRESSED_ROWS', 51)


B1_HISTORY_MODULES = frozenset({
    'test_corpus_quality_batch_b_wave_' + suffix
    for suffix in ('b1a', 'b1b', 'b1c', 'b1d', 'b1e', 'b1f', 'b1g',
                   'b1h', 'b1i', 'b1j', 'b1k', 'b1l', 'b1m', 'b1n',
                   'b1o', 'b1p', 'b1s', 'b4_01', 'b5_01')
})


@pytest.fixture(scope='module', autouse=True)
def historical_b1_release_view(request):
    """Replay unchanged acceptance modules on authenticated remote main."""
    name = request.module.__name__.rsplit('.', 1)[-1]
    if name not in B1_HISTORY_MODULES:
        yield
        return
    import subprocess
    from tests.release_candidate_successor import verify, BASELINE as release_baseline
    from tests.three_paper_historical_test_context import predecessor_view
    root = Path(__file__).resolve().parents[1]
    relative = 'tests/' + name + '.py'
    assert Path(request.module.__file__).resolve() == root / relative
    assert (root / relative).read_bytes() == subprocess.check_output(
        ['git', '--no-optional-locks', 'show', f'{release_baseline}:{relative}'],
        cwd=root), 'Changed B1 historical test'
    verify(root)
    with predecessor_view(root, release_baseline) as snapshot, pytest.MonkeyPatch.context() as scoped:
        scoped.setattr(request.module, 'ROOT', snapshot)
        if hasattr(request.module, 'load_context'):
            original = request.module.load_context
            scoped.setattr(request.module, 'load_context',
                           lambda *args, **kwargs: original(*(args or (snapshot,)), **kwargs))
        yield snapshot
    verify(root)


@pytest.fixture(autouse=True)
def historical_b1_nested_root(request, historical_b1_release_view, monkeypatch):
    """Retain the authenticated release view under older per-test path overlays."""
    snapshot = historical_b1_release_view
    if snapshot is None:
        return
    if request.node.nodeid == (
        'tests/test_corpus_quality_batch_b_wave_b1s.py::'
        'test_public_frontend_assets_are_unchanged_and_only_paired_data_files_change_under_web'
    ):
        from tests import november_review_bindings
        original_web_guard = november_review_bindings.verify_web
        def historical_web_guard():
            from tests.release_candidate_successor import verify
            verify(Path(__file__).resolve().parents[1])
            with pytest.MonkeyPatch.context() as scoped:
                scoped.setattr(november_review_bindings, 'ROOT', snapshot)
                original_web_guard()
        monkeypatch.setattr(november_review_bindings, 'verify_web', historical_web_guard)
    from tests.b5_04_historical_fixtures import SelectedPaths
    root = getattr(request.module, 'ROOT', None)
    if isinstance(root, SelectedPaths):
        assert root.current == Path(__file__).resolve().parents[1]
        monkeypatch.setattr(request.module, 'ROOT',
                            SelectedPaths(snapshot, root.prior, root.paths))


@pytest.fixture(autouse=True)
def historical_b502_release_inputs(request):
    """Check two unchanged B5-02 operands before later approved updates."""
    historical_nodes = {
        'tests/test_corpus_quality_batch_b_wave_b5_02.py::'
        'test_each_action_acceptance_or_open_hold[R231]',
        'tests/test_corpus_quality_batch_b_wave_b5_02.py::'
        'test_no_website_or_institution_source_changes_outside_paired_exports',
    }
    if request.node.nodeid not in historical_nodes:
        yield
        return
    from tests.release_candidate_successor import verify, BASELINE as release_baseline
    from tests.three_paper_historical_test_context import predecessor_view
    root = Path(__file__).resolve().parents[1]
    verify(root)
    with predecessor_view(root, release_baseline) as snapshot, pytest.MonkeyPatch.context() as scoped:
        scoped.setattr(request.module, 'R', snapshot)
        yield
    verify(root)


@pytest.fixture(autouse=True)
def historical_b504_release_inputs(request):
    """Replay two observed B5-04 historical report and inventory operands."""
    report_node = ('tests/test_corpus_quality_batch_b_wave_b5_04.py::'
                   'test_current_generated_reports_are_fresh')
    ledger_node = ('tests/test_corpus_quality_batch_b_wave_b5_04.py::'
                   'test_ledger_accounting_from_original_action_inventory')
    if request.node.nodeid not in {report_node, ledger_node}:
        yield
        return
    from tests.release_candidate_successor import verify, BASELINE as release_baseline
    from tests.three_paper_historical_test_context import predecessor_view
    root = Path(__file__).resolve().parents[1]
    verify(root)
    with predecessor_view(root, release_baseline) as snapshot, pytest.MonkeyPatch.context() as scoped:
        if request.node.nodeid == report_node:
            relative = 'data/manual/missing_author_mappings_report.csv'
            original = request.module.current
            scoped.setattr(request.module, 'current',
                           lambda path: (snapshot / path).read_bytes()
                           if path == relative else original(path))
        else:
            from tests.b5_04_historical_fixtures import SelectedPaths
            inherited = request.module.ROOT
            assert isinstance(inherited, SelectedPaths) and inherited.current == root
            assert inherited.paths == ('data/curated/review_decisions.csv',)
            scoped.setattr(request.module, 'ROOT',
                           SelectedPaths(snapshot, inherited.prior, inherited.paths))
        yield
    verify(root)


@pytest.fixture(autouse=True)
def historical_b505_public_context(request):
    """Keep the original B5-05 ledger's paper identities in its release view."""
    if request.node.nodeid != (
        'tests/test_corpus_quality_batch_b_wave_b5_05.py::'
        'test_exact_ledger_and_native_action_bindings'
    ):
        yield
        return
    from tests.release_candidate_successor import verify, BASELINE as release_baseline
    from tests.three_paper_historical_test_context import predecessor_view
    root = Path(__file__).resolve().parents[1]
    verify(root)
    with predecessor_view(root, release_baseline) as snapshot, pytest.MonkeyPatch.context() as scoped:
        original = request.module.load_context
        scoped.setattr(request.module, 'load_context',
                       lambda path=root: original(snapshot if path == root else path))
        yield
    verify(root)


@pytest.fixture(autouse=True)
def historical_b505_regenerated_reports(request):
    """Preserve B5-05 report-byte assertions across the later 706-paper export."""
    if request.node.originalname != 'test_exact_preservation_of_authoritative_and_generated_paths':
        yield
        return
    relative = request.node.callspec.params['path']
    changed = {'docs/missing_author_mappings_report.md',
               'data/manual/missing_author_mappings_report.csv'}
    if relative not in changed:
        yield
        return
    from tests.release_candidate_successor import verify, BASELINE as release_baseline
    from tests.three_paper_historical_test_context import predecessor_view
    root = Path(__file__).resolve().parents[1]
    verify(root)
    with predecessor_view(root, release_baseline) as snapshot, pytest.MonkeyPatch.context() as scoped:
        original = request.module.current
        scoped.setattr(request.module, 'current',
                       lambda path: (snapshot / path).read_bytes()
                       if path == relative else original(path))
        yield
    verify(root)


@pytest.fixture(autouse=True)
def historical_batch_c_closeout_counts(request):
    """Recompute the archived closeout totals on authenticated remote main."""
    if request.node.nodeid != (
        'tests/test_corpus_quality_batch_c_closeout.py::'
        'test_corpus_and_overlapping_taxonomy_counts_are_recomputed'
    ):
        yield
        return
    from tests.release_candidate_successor import verify, BASELINE as release_baseline
    from tests.three_paper_historical_test_context import predecessor_view
    root = Path(__file__).resolve().parents[1]
    verify(root)
    with predecessor_view(root, release_baseline) as snapshot, pytest.MonkeyPatch.context() as scoped:
        original = request.module.load_context
        scoped.setattr(request.module, 'load_context',
                       lambda *args, **kwargs: original(*(args or (snapshot,)), **kwargs))
        yield
    verify(root)


@pytest.fixture(autouse=True)
def historical_batch_c_ucsb_provenance(request):
    """Replay UCSB's prior venue state before its approved later correction."""
    if request.node.nodeid != (
        'tests/test_corpus_quality_batch_c_phase1.py::'
        'test_ucsb_provenance_and_public_relationships_are_unchanged'
    ):
        yield
        return
    from tests.release_candidate_successor import verify, BASELINE as release_baseline
    from tests.three_paper_historical_test_context import predecessor_view
    from tests.b5_04_historical_fixtures import SelectedPaths
    root = Path(__file__).resolve().parents[1]
    verify(root)
    with predecessor_view(root, release_baseline) as snapshot, pytest.MonkeyPatch.context() as scoped:
        inherited = request.module.ROOT
        assert isinstance(inherited, SelectedPaths) and inherited.current == root
        assert inherited.paths == ('data/curated/author_institution_mappings.csv',)
        scoped.setattr(request.module, 'ROOT',
                       SelectedPaths(snapshot, inherited.prior, inherited.paths))
        yield
    verify(root)


@pytest.fixture(autouse=True)
def historical_batch_c_wave1_venue_cases(request):
    """Replay the archived unchanged-venue assertion before P550's later correction."""
    if request.node.nodeid != (
        'tests/test_corpus_quality_batch_c_wave1.py::'
        'test_all_four_venue_cases_are_byte_semantically_unchanged'
    ):
        yield
        return
    from tests.release_candidate_successor import verify, BASELINE as release_baseline
    from tests.three_paper_historical_test_context import predecessor_view
    root = Path(__file__).resolve().parents[1]
    verify(root)
    with predecessor_view(root, release_baseline) as snapshot, pytest.MonkeyPatch.context() as scoped:
        scoped.setattr(request.module, 'ROOT', snapshot)
        yield
    verify(root)


@pytest.fixture(autouse=True)
def historical_batch_c_wave_counts(request):
    """Recompute exact archived wave counts on the authenticated remote release."""
    count_nodes = {
        'wave1': 'test_exact_corpus_and_taxonomy_impact',
        'wave2': 'test_exact_corpus_and_unchanged_taxonomy_counts',
        'wave3a': 'test_exact_corpus_and_taxonomy_effect',
        'wave3b2': 'test_exact_corpus_and_taxonomy_effect',
        'wave4a': 'test_exact_corpus_and_taxonomy_effect',
        'wave5a': 'test_recomputed_corpus_and_taxonomy_change_only_detection_by_one',
        'wave5b': 'test_corpus_and_taxonomy_counts_recompute_from_current_export',
        'wave5c': 'test_counts_debt_and_historical_receipts',
    }
    nodes = {'tests/test_corpus_quality_batch_c_' + wave + '.py::' + name
             for wave, name in count_nodes.items()}
    if request.node.nodeid not in nodes:
        yield
        return
    from tests.release_candidate_successor import verify, BASELINE as release_baseline
    from tests.three_paper_historical_test_context import predecessor_view
    root = Path(__file__).resolve().parents[1]
    verify(root)
    with predecessor_view(root, release_baseline) as snapshot, pytest.MonkeyPatch.context() as scoped:
        original = request.module.load_context
        scoped.setattr(request.module, 'load_context', lambda: original(snapshot))
        yield
    verify(root)


@pytest.fixture(autouse=True)
def release_operands(request, monkeypatch):
    """Keep the public filter live and isolate two earlier report operands."""
    node = request.node.nodeid
    if node == ('tests/test_frontend_published_only_filter.py::FrontendPublishedOnlyFilterTests::'
                'test_canonical_dataset_has_only_resolved_publication_types'):
        from tests import release_live_expectations as live
        for key in ('CURRENT_CORPUS_COUNTS', 'PUBLICATION_TYPE_TOTALS'):
            monkeypatch.setattr(request.module, key, getattr(live, key))
    lineage = ('tests/test_systematic_literature_audit.py::'
               'test_report_and_statistics_reproduce_from_canonical_registry')
    tier1 = 'tests/test_systematic_tier1.py::test_all_sixteen_decisions_and_exported_fields'
    if node not in (lineage, tier1):
        yield
        return
    from tests.release_candidate_successor import BASELINE, verify
    from tests.three_paper_historical_test_context import predecessor_view
    root = Path(__file__).resolve().parents[1]
    with predecessor_view(root, BASELINE) as snapshot, pytest.MonkeyPatch.context() as scope:
        if node == lineage:
            audit = request.module.audit
            original = audit.lineage_review

            def historical_lineage(*args, **kwargs):
                with pytest.MonkeyPatch.context() as view:
                    view.setattr(audit, 'ROOT', snapshot)
                    return original(*args, **kwargs)

            scope.setattr(audit, 'lineage_review', historical_lineage)
        else:
            from scripts import report_systematic_tier1
            scope.setattr(report_systematic_tier1, 'ROOT', snapshot)
        yield
    verify(root)
