"""Acceptance controls for the exact release-candidate data successor."""

import csv
from pathlib import Path
import subprocess

import pytest

from tests import release_candidate_successor as successor
from scripts.admin_publish_changes import is_publishable

ROOT = Path(__file__).resolve().parents[1]


def test_remote_prefix_scope_deduplication_and_later_evidence_are_pinned():
    proof = successor.verify(ROOT)
    assert proof['candidate_review_rows'] == 204
    assert proof['public_papers'] == 706
    assert proof['public_markers'] == 1439
    with (ROOT / 'data/manual/missing_author_mappings_report.csv').open() as handle:
        assert len(list(csv.DictReader(handle))) == 706
    exclusions = list(csv.DictReader((ROOT / successor.EXCLUSIONS).open()))
    assert len(exclusions) == 110
    decisions = list(csv.DictReader((ROOT / successor.REVIEW).open()))
    later = next(row for row in decisions
                 if row['decision_id'] == 'review:421ca4d3a5438dddbd69')
    assert later['action'] == 'exclude_paper_scope'
    assert 'Warwick' in later['review_note'] or 'warwick.ac.uk' in later['review_note']


def test_release_candidate_publish_staging_boundary():
    successor.verify(ROOT)
    changed = set(subprocess.check_output([
        'git', '--no-optional-locks', 'diff', '--name-only', successor.BASELINE,
    ], cwd=ROOT, text=True).splitlines())
    staged = {path for path in changed if is_publishable(path)}
    assert staged == {
        'data/curated/author_institution_mappings.csv',
        'data/curated/paper_exclusions.csv',
        'data/curated/papers.csv',
        'data/curated/review_decisions.csv',
        'data/curated/venue_aliases.csv',
        'data/manual/missing_author_mappings_report.csv',
        'data/processed/key_paper_coverage_report.csv',
        'docs/key_paper_coverage_report.md',
        'docs/missing_author_mappings_report.md',
        'docs/public_preview_report.md',
        'web/admin.js',
        'web/data/public_preview_map_data.json',
        'web/data/public_preview_papers.json',
    }
    assert not any(path.startswith('data/raw/') for path in changed)
    for path in ('data/raw/unreviewed.json',
                 'scripts/serve_admin.py',
                 'tests/test_release_candidate_successor.py'):
        assert not is_publishable(path)


@pytest.mark.parametrize('relative', [
    successor.EXCLUSIONS,
    successor.REVIEW,
    successor.TAXONOMY,
    'data/curated/author_institution_mappings.csv',
    successor.PAPERS,
    successor.MAPS,
    successor.ADMIN_JS,
])
def test_unapproved_current_change_cannot_be_accepted(monkeypatch, relative):
    target = (ROOT / relative).resolve()
    original = Path.read_bytes

    def changed(path):
        raw = original(path)
        return raw + b'\nUNAUTHORIZED' if Path(path).resolve() == target else raw

    monkeypatch.setattr(Path, 'read_bytes', changed)
    with pytest.raises(AssertionError, match='Unauthorized current change'):
        successor.verify(ROOT)


@pytest.mark.parametrize('relative', [successor.EXCLUSIONS, successor.REVIEW])
def test_changed_historical_prefix_fails_immutability_guard(monkeypatch, relative):
    target = (ROOT / relative).resolve()
    original = Path.read_bytes
    baseline = successor.baseline_bytes(str(ROOT), relative)

    if relative == successor.EXCLUSIONS:
        # DF40 was restored inside this prefix. Authenticate the exact live
        # bytes before injecting corruption into the original final row.
        from tests.seven_paper_candidate_endpoint import TARGETED_FILES, sha
        assert sha(original(target)) == TARGETED_FILES[relative]
        old = subprocess.check_output(["git", "show", "f239a36:" + relative], cwd=ROOT)
        assert old.startswith(baseline)
        baseline = b"".join(original(target).splitlines(True)[:len(baseline.splitlines())])

    def changed(path):
        raw = original(path)
        if Path(path).resolve() == target:
            assert raw.startswith(baseline)
            return raw[:len(baseline) - 1] + b'X' + raw[len(baseline):]
        return raw

    monkeypatch.setattr(Path, 'read_bytes', changed)
    with pytest.raises(AssertionError, match='Unauthorized current change'):
        successor.verify(ROOT)


@pytest.mark.parametrize('remote_id', [
    'exclusion:4976b3d405f97f81e049',
    'exclusion:a7a9f3fbfd186f60dfd4',
])
def test_deduplicated_scope_exclusion_restores_once_on_temporary_csv(tmp_path, remote_id):
    from scripts.paper_exclusions import restore_active_exclusions, read_exclusion_rows
    successor.verify(ROOT)
    source = ROOT / successor.EXCLUSIONS
    target = tmp_path / 'paper_exclusions.csv'
    target.write_bytes(source.read_bytes())
    before = read_exclusion_rows(target)
    matched = [row for row in before if row['exclusion_id'] == remote_id]
    assert len(matched) == 1
    paper = {name: matched[0][name] for name in ('paper_id', 'title', 'year', 'doi', 'openalex_url')}
    result = restore_active_exclusions(paper, 'Isolated restore regression', target)
    assert result == {'status': 'restored', 'restored': 1}
    after = read_exclusion_rows(target)
    assert len(after) == len(before) == 110
    assert [row for row in after if row['exclusion_id'] != remote_id] == [
        row for row in before if row['exclusion_id'] != remote_id]
    assert restore_active_exclusions(paper, 'Idempotence check', target) == {
        'status': 'already_restored', 'restored': 0}
    assert source.read_bytes() != target.read_bytes()


def test_formal_receipts_survive_local_preprint_imports():
    import json
    from scripts.serve_admin import load_admin_data

    details = json.loads(successor.baseline_bytes(str(ROOT), 'data/curated/publication_details.json'))
    approved = {r['paper_id']: r for r in successor.reviewed_rows(ROOT)}
    canonical = successor.rows((ROOT / 'data/curated/papers.csv').read_bytes())
    admin = load_admin_data()[0]
    papers, markers = [successor.records((ROOT / p).read_bytes())
                       for p in (successor.PAPERS, successor.MAPS)]
    for pid in ('curated:d611cbd845b6a598c1ac', 'curated:de43dcc3144fd95996b7',
                'curated:4a8b400b8df00495aa56'):
        original = approved[pid]
        receipt, = [d for d in details if all(d['identity'].get(k) == original[k]
                    for k in ('openalex_url', 'arxiv_id'))]
        fields = receipt['fields']
        assert original['publication_type'] == 'preprint'
        assert fields['publication_status'] == 'published'
        for dataset in (canonical, admin, papers, markers):
            related = [r for r in dataset if r.get('paper_id') == pid]
            assert related and (dataset is markers or len(related) == 1)
            for row in related:
                assert row['title'] == original['title']
                for key in ('arxiv_id', 'doi', 'paper_url', 'venue_id', 'year', 'publication_type'):
                    assert str(row[key]) == str(fields[key]), (pid, key)
                authors = original['authors'].split('; ')
                if dataset is canonical:
                    assert row['authors'] == original['authors']
                    assert fields['paper_url'] in row['metadata_source']
                else:
                    assert row['publication_status'] == 'published'
                    assert [a if isinstance(a, str) else a['name'] for a in row['authors']] == authors


def test_pending_affiliations_require_exact_inherited_membership():
    from scripts.public_relationships import canonical_author_names

    mappings = successor.rows((ROOT / 'data/curated/author_institution_mappings.csv').read_bytes())
    assert len({m['mapping_id'] for m in mappings}) == len(mappings)
    pending = {m['mapping_id']: m for m in mappings if m['mapping_status'] == 'needs_review'}
    before = successor.records(successor.baseline_bytes(str(ROOT), successor.MAPS))
    after = successor.records((ROOT / successor.MAPS).read_bytes())
    def identities(records):
        return {(r['mapping_id'], r['paper_id'], r['institution_id'],
                 tuple(sorted(canonical_author_names(r['institution_authors']))))
                for r in records if r.get('mapping_id') in pending}
    assert identities(before) == identities(after)
    assert len(identities(after)) == 8
    assert identities(after) <= identities(pending.values())


@pytest.mark.parametrize('relative', ['tests/test_title_normalization.py', 'docs/data_schema.md',
                                      'docs/data_collection.md'])
def test_unreviewed_source_cannot_enter_tier2_inventory(monkeypatch, relative):
    read = Path.read_bytes
    target = ROOT / relative
    monkeypatch.setattr(Path, 'read_bytes', lambda p: read(p) + (b'# drift' if p == target else b''))
    with pytest.raises(AssertionError, match=relative):
        successor.reviewed_sources(ROOT)
