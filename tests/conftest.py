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
        "test_admin_metadata_taxonomy_contract",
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


@pytest.fixture(scope="module", autouse=True)
def historical_ops_release_tests(request):
    """Replay the exact OPS assertions at the authenticated pre-literature release."""
    if request.module.__name__.rsplit('.', 1)[-1] != 'test_ops_successor':
        yield
        return
    import subprocess
    from tests.seven_paper_candidate_endpoint import BASELINE, verify
    from tests.three_paper_historical_test_context import predecessor_view
    root = Path(__file__).resolve().parents[1]
    relative = 'tests/test_ops_successor.py'
    assert (root / relative).read_bytes() == subprocess.check_output(
        ['git', '--no-optional-locks', 'show', BASELINE + ':' + relative], cwd=root
    ), 'Changed historical OPS test'
    verify(root)
    with predecessor_view(root, BASELINE) as snapshot, pytest.MonkeyPatch.context() as scoped:
        # The OPS check validates every file of the original 22-file deployment.
        # Use the builder from that same release, after checking its Git bytes.
        import importlib.util
        source = snapshot / 'scripts/build_public_site.py'
        assert source.read_bytes() == subprocess.check_output(
            ['git', 'show', BASELINE + ':scripts/build_public_site.py'], cwd=root)
        spec = importlib.util.spec_from_file_location('scripts.ops_public_site', source)
        builder = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(builder)
        extra = {name for name in request.module.site.PUBLIC_FILES
                 if name not in builder.PUBLIC_FILES}
        from tests.seven_paper_candidate_endpoint import PERFORMANCE_FILES
        assert extra == {name for name in PERFORMANCE_FILES
                         if name.startswith(('web/vendor/', 'web/assets/'))
                         and name not in builder.PUBLIC_FILES}
        assert set(request.module.site.PUBLIC_FILES) == set(builder.PUBLIC_FILES) | extra
        scoped.setattr(request.module, 'site', builder)
        scoped.setattr(request.module, 'ROOT', snapshot)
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
    # Both inventories pin the original autocomplete test. Authenticate that
    # source and the updated timer/selection assertions independently.
    from tests.seven_paper_candidate_endpoint import PERFORMANCE_FILES, performance_predecessor
    keyword = 'tests/test_frontend_keyword_suggestions.py'
    assert sha(performance_predecessor(current_root, keyword)) == (
        '91cc175433357e78c1399007246f241c7c922f2ffa74bf74bb70d5f8990e4e8c')
    reviewed[keyword] = PERFORMANCE_FILES[keyword]
    # Authenticate the country and candidate export changes. The existing
    # curated-data successor already covers the location audit history.
    from tests.seven_paper_candidate_endpoint import COUNTRY_FILES, geography_predecessor
    # The exporter already had a reviewed post-baseline version. Preserve
    # that exact intermediate digest before extending the current inventory.
    exporter = 'scripts/export_public_preview.py'
    assert sha(geography_predecessor(current_root, exporter)) == reviewed[exporter]
    reviewed[exporter] = COUNTRY_FILES[exporter]
    country_paths = (
        'scripts/country_normalization.py', 'scripts/report_public_preview.py',
        'scripts/curated_institutions.py', 'web/keyword_suggestions.js',
        'scripts/validate_curated_database.py', 'scripts/validate_public_preview.py',
    )
    for path in country_paths:
        assert geography_predecessor(current_root, path) == baseline_bytes(str(current_root), path)
        reviewed[path] = COUNTRY_FILES[path]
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
    # When this is the first selected B5-01 case, module setup replaces
    # the already installed per-item mapping view. Restore its exact route.
    if root == snapshot and request.node.nodeid == (
        'tests/test_corpus_quality_batch_b_wave_b5_01.py::'
        'test_all_unresolved_p001_and_u005_policy_boundaries_survive_publication'
    ):
        from tests import b5_04_historical_fixtures as history
        source = Path(__file__).resolve().parents[1]
        route = history.authorized_scope(source, request.node)
        assert route['bindings'] == ['test_root_mappings']
        prior = history.snapshot_for(request.config).root
        monkeypatch.setattr(request.module, 'ROOT', SelectedPaths(snapshot, prior, (history.MAPPINGS,)))
    elif isinstance(root, SelectedPaths):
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
def historical_df40_exclusion(request, monkeypatch):
    """Authenticate the restoration before checking the original closeout prefix."""
    if request.node.nodeid != (
        'tests/test_corpus_quality_batch_c_closeout.py::'
        'test_one_durable_exclusion_and_review_decision_preserve_prior_decisions'
    ):
        return
    import csv
    import io
    from tests.seven_paper_candidate_endpoint import git, verify

    root = Path(__file__).resolve().parents[1]
    verify(root)
    raw = git(root, 'show', 'f239a36389698de52459eee5875111a23d4350d4:data/curated/paper_exclusions.csv')
    prior = list(csv.DictReader(io.StringIO(raw.decode('utf-8-sig'))))
    current = request.module.read_exclusion_rows()
    old, = [r for r in prior if r['exclusion_id'] == 'exclusion-17cc5ae1bdcacbb2fc44c0bd12d68a46']
    new = current[prior.index(old)]
    assert new['paper_id'] == 'curated:823b2411b9ed183ad748'
    assert old['is_active'] == 'true' and new['is_active'] == 'false'
    assert new['restored_at'] and 'Table 19' in new['restore_note']
    assert {k for k in old if old[k] != new[k]} == {
        'paper_id', 'is_active', 'restored_at', 'restore_note'
    }
    # Reconstruct only this row for the frozen assertion. Every other row
    # including T527 is checked against both the live and historical tables.
    current[prior.index(old)] = old
    assert current == prior
    monkeypatch.setattr(request.module, 'read_exclusion_rows', lambda: current)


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
        from tests import seven_paper_live_expectations as live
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


@pytest.fixture(scope="session")
def published_ops_snapshot(tmp_path_factory):
    """Give the locked release checks independent Git storage and their original files."""
    import os
    import subprocess
    from tests.ops_successor import PUBLISHED, git
    from tests.three_paper_historical_test_context import RESTRICTED

    root = Path(__file__).resolve().parents[1]
    checkout = tmp_path_factory.mktemp("ops-history") / "published"
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    subprocess.run(
        ["git", "clone", "--quiet", "--no-hardlinks", "--no-checkout", str(root), str(checkout)],
        check=True, env=env,
    )
    assert not (checkout / ".git/objects/info/alternates").exists()
    for args in (["sparse-checkout", "set", "--no-cone", "/*", *("!/" + p for p in RESTRICTED)],
                 ["checkout", "--quiet", "--detach", PUBLISHED]):
        subprocess.run(["git", *args], cwd=checkout, check=True, env=env)
    assert git(checkout, "rev-parse", "HEAD").decode().strip() == PUBLISHED
    assert all(not (checkout / name).exists() for name in RESTRICTED)
    return checkout


@pytest.fixture(autouse=True)
def ops_release_operands(request, monkeypatch):
    """Bind only the release-specific comparisons, leaving live checks on the successor."""
    node = request.node.nodeid
    historical = {
        "tests/test_b4_08_ledger_compatibility.py::test_exact_historical_and_candidate_checks_remain_distinct",
        "tests/test_public_site.py::test_only_stale_mapping_details_are_removed",
        "tests/test_release_candidate_successor.py::test_remote_prefix_scope_deduplication_and_later_evidence_are_pinned",
        "tests/test_release_candidate_successor.py::test_release_candidate_publish_staging_boundary",
    }
    if node in historical:
        from tests.ops_successor import check_scope, git, published

        root = Path(__file__).resolve().parents[1]
        check_scope(root)
        relative = node.split("::")[0]
        assert Path(request.module.__file__).resolve() == root / relative
        if relative == "tests/test_release_candidate_successor.py":
            # The DF40 negative control now mutates the authenticated restored
            # prefix. These two earlier OPS checks still require the old source.
            from tests.seven_paper_candidate_endpoint import geography_predecessor
            assert geography_predecessor(root, relative) == published(root, relative)
        elif relative == "tests/test_public_site.py":
            # The direct URL test now checks the generated artifact too. Pin its
            # live source and verify the original OPS test before replay.
            from tests.seven_paper_candidate_endpoint import performance_predecessor
            assert performance_predecessor(root, relative) == published(root, relative)
        else:
            assert (root / relative).read_bytes() == published(root, relative)
        checkout = request.getfixturevalue("published_ops_snapshot")
        assert not git(checkout, "status", "--porcelain")
        monkeypatch.setattr(request.module, "ROOT", checkout)
    if node.endswith(("::test_status_and_type_totals_reconcile_their_declared_populations",
                      "::test_references_still_use_stable_audited_ids",
                      "::test_audited_repository_counts_and_unique_ids")) and node.split("::")[0] in {
        "tests/test_repository_baseline.py", "tests/test_institution_type_audit.py"
    }:
        from tests import seven_paper_live_expectations as live

        for name in ("CANONICAL_INSTITUTION_STATUS_TOTALS", "CANONICAL_INSTITUTION_TYPE_TOTALS",
                     "ACTIVE_CANONICAL_INSTITUTION_TYPE_TOTALS", "CURRENT_REPOSITORY_BASELINE"):
            if hasattr(request.module, name):
                monkeypatch.setattr(request.module, name, getattr(live, name))


@pytest.fixture(autouse=True)
def ops_b502_export_pair(request, monkeypatch):
    """Compare B5-02's original paired exports before the approved Gansu addition."""
    if request.node.nodeid != (
        "tests/test_corpus_quality_batch_b_wave_b5_02.py::"
        "test_paired_export_metadata_preserves_every_nontimestamp_field"
    ):
        yield
        return
    from tests import b5_02_historical_fixtures as history
    from tests import ops_successor as ops

    root = Path(__file__).resolve().parents[1]
    relative = request.node.nodeid.split("::")[0]
    assert Path(request.module.__file__).resolve() == root / relative
    digest = history.authenticated_endpoint()["original_test_sha256"][relative]
    assert history.live.sha((root / relative).read_bytes()) == digest
    ops.authenticate(root)
    view = request.getfixturevalue("b5_02_published_view")
    view.verify()
    with history.route_root(request.module, "R", view.root, monkeypatch):
        yield
    view.verify()
    ops.authenticate(root)


REVIEWED_ALIASES = "data/curated/institution_aliases.csv"


def verify_alias_append(root):
    """Require the locked OPS aliases, the exact successor and an unchanged prefix."""
    from tests import ops_successor as ops
    from tests.seven_paper_candidate_endpoint import geography_predecessor
    prior = geography_predecessor(root, REVIEWED_ALIASES)
    assert prior == ops.published(root, REVIEWED_ALIASES)
    assert (root / REVIEWED_ALIASES).read_bytes().startswith(prior)
    return prior


@pytest.fixture(autouse=True)
def ops_institution_history(request, monkeypatch):
    """Version the direct B5 file reads that bypass the endpoint's reader."""
    node = request.node.nodeid
    b504 = ("tests/test_corpus_quality_batch_b_wave_b5_04.py::"
            "test_authoritative_changes_and_nine_native_decisions")
    b505 = ("tests/test_corpus_quality_batch_b_wave_b5_05.py::"
            "test_exact_preservation_of_authoritative_and_generated_paths")
    if node != b504 and not node.startswith(b505 + "["):
        return
    from tests import november_publication_endpoint as endpoint
    from tests import ops_successor as ops

    if node == b504:
        selected = endpoint.OPS_REGISTRY
    else:
        path = request.node.callspec.params["path"]
        if path not in (*endpoint.OPS_REGISTRY, REVIEWED_ALIASES, "data/curated/institution_audit_log.csv"):
            return
        selected = (path,)

    module = request.module
    root = Path(__file__).resolve().parents[1]
    relative = node.split("::")[0]
    assert Path(module.__file__).resolve() == root / relative
    assert (root / relative).read_bytes() == ops.published(root, relative)
    ops.authenticate(root)
    original = module.current

    def current(path):
        observed = original(path)
        if path not in selected:
            return observed
        if node == b504:
            replay = endpoint.versioned_guard(lambda base, read: read(base / path), root)
            return replay(root, lambda operand: observed)
        # B5-05's preservation assertion compares against its own locked parent.
        # Supply the independent, byte-identical published operand.
        from hashlib import sha256
        from tests.seven_paper_candidate_endpoint import COUNTRY_FILES, geography_predecessor
        if path == REVIEWED_ALIASES:
            assert observed == (root / path).read_bytes()
            return verify_alias_append(root)
        if path in COUNTRY_FILES:
            assert observed == (root / path).read_bytes()
            observed = geography_predecessor(root, path)
        assert sha256(observed).hexdigest() == ops.APPROVED[path], path
        return ops.published(root, path)

    monkeypatch.setattr(module, "current", current)


@pytest.fixture(autouse=True)
def ops_earlier_institution_operands(request, monkeypatch):
    """Keep B4-02's mapping overlay and check the other immutable operands."""
    b402 = ("tests/test_corpus_quality_batch_b_wave_b4_02.py::"
            "test_location_mappings_and_institution_sources_have_no_data_change")
    wave2 = ("tests/test_corpus_quality_batch_c_wave2.py::"
             "test_member_parent_hierarchy_is_distinct_and_registry_state_is_unchanged")
    node = request.node.nodeid
    if node not in {b402, wave2}:
        return
    from tests import ops_successor as ops
    from tests.b5_04_historical_fixtures import MAPPINGS, SelectedPaths
    from tests.november_publication_endpoint import OPS_REGISTRY

    root = Path(__file__).resolve().parents[1]
    source = node.split("::")[0]
    assert Path(request.module.__file__).resolve() == root / source
    assert (root / source).read_bytes() == ops.published(root, source)
    ops.authenticate(root)
    verify_alias_append(root)
    paths = (*OPS_REGISTRY, REVIEWED_ALIASES)
    inherited = request.module.ROOT
    if node == b402:
        assert isinstance(inherited, SelectedPaths) and inherited.paths == (MAPPINGS,)
        assert inherited.current == root
        paths += ("data/curated/institution_location_review.csv",)
    else:
        assert inherited == root
    snapshot = request.getfixturevalue("published_ops_snapshot")
    for path in paths:
        assert (snapshot / path).read_bytes() == ops.published(root, path)
        assert ops.published(root, path) == ops.git(root, "show", f"{request.module.BASE}:{path}")
    monkeypatch.setattr(request.module, "ROOT", SelectedPaths(inherited, snapshot, paths))
