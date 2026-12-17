"""Live OPS acceptance alongside the unchanged historical publication tests."""
import csv
import io
import json
from collections import Counter
from pathlib import Path

import pytest

from scripts import build_public_site as site
from scripts.publication_details import is_formally_published
from tests import ops_successor as ops

ROOT = Path(__file__).resolve().parents[1]


def tables(name):
    path = "data/curated/" + name + ".csv"
    for raw in (ops.published(ROOT, path), (ROOT / path).read_bytes()):
        yield list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline="")))


def test_only_approved_transactions_changed_the_corpus():
    ops.check_scope(ROOT)
    # Distinguish updates from insertions while retaining duplicate historical
    # audit rows and every byte of their approved representation.
    for name, edits, inserts in (
        ("papers", 1, 1), ("review_decisions", 0, 1),
        ("author_institution_mappings", 0, 2), ("institutions", 0, 1),
        ("institution_locations", 0, 1), ("institution_audit_log", 0, 1),
        ("institution_location_review", 17, 0), ("institution_review_queue", 3, 104),
    ):
        old, new = tables(name)
        assert len(new) == len(old) + inserts
        assert sum(a != b for a, b in zip(old, new)) == edits
    old, new = tables("institution_location_review")
    assert Counter(b["review_status"] for a, b in zip(old, new) if a != b) == {
        "pending_review": 12, "confirmed": 5,
    }
    old, new = tables("institution_review_queue")
    for a, b in zip(old, new):
        assert a["queue_id"] == b["queue_id"]
        assert {k for k in a if a[k] != b[k]} <= {"doi", "paper_title", "updated_at"}
    assert all(row["finding_status"] == "open" and row["is_current"] == "true"
               and not row["resolution_action"] for row in new[len(old):])


def test_live_ledger_appends_only_the_fourier_venue_confirmation():
    from scripts import b4_08_ledger as ledger
    from tests import b5_05_historical_fixtures as history

    ops.authenticate(ROOT)
    before = ops.published(ROOT, ledger.LEDGER)
    current = (ROOT / ledger.LEDGER).read_bytes()
    assert len(ledger.rows(before)) == 204 and current.startswith(before)
    decisions = ledger.rows(current)
    assert len(decisions) == len({row["decision_id"] for row in decisions}) == 205
    new = decisions[-1]
    assert new["decision_id"] == "review:99d84e269d28b281f877"
    assert new["doi"] == "10.1109/cvpr46437.2021.00712"
    assert new["review_queue"] == "publication_venues"
    assert new["action"] == "no_action_after_review"
    fingerprint = "ac428e358ef7a5cb30fa5eb16259a120a07d98cbe49f000a6eb493f36ee63930"
    assert new["review_note"].endswith(f"[venue-state:{fingerprint}]")
    assert ledger.verify_candidate(ROOT, current) == ledger.historical_ledger(ROOT)
    assert history.actual_ledger(ROOT) == current
    with pytest.raises(AssertionError, match="Changed actual B5-05 ledger"):
        history.actual_ledger(ROOT, lambda path: before if path == ROOT / ledger.LEDGER else path.read_bytes())


def test_live_paired_exports_add_only_gansu_to_the_search_index():
    from scripts.public_export_metadata import is_utc_timestamp

    ops.authenticate(ROOT)
    times = []
    for path in (site.PAPERS, site.MAP):
        prior = json.loads(ops.published(ROOT, path))
        current = json.loads((ROOT / path).read_bytes())
        for export in (prior, current):
            del export["records"]  # Verified by the identity and affiliation guard below.
        old_time = prior["metadata"].pop("public_preview_generated_at")
        new_time = current["metadata"].pop("public_preview_generated_at")
        assert is_utc_timestamp(new_time) and new_time >= old_time
        times.append(new_time)
        entry = current["canonical_institution_search_index"].pop("institution:2ebe2829700ba07c")
        assert entry["canonical_name"] == "Gansu University of Political Science and Law"
        assert entry["institution_type"] == "university"
        assert current == prior
    assert times[0] == times[1]


def test_ops_public_identities_and_affiliations():
    def pair(name):
        return [json.loads(raw)["records"] for raw in
                (ops.published(ROOT, name), (ROOT / name).read_bytes())]

    papers, current = pair(site.PAPERS)
    assert len(papers) == len(current) == 706
    assert sum(map(is_formally_published, current)) == 586
    assert sum(bool(p["has_map_location"]) for p in current) == 630
    changed = []
    for a, b in zip(papers, current):
        for field in ("title", "year", "doi", "openalex_url", "arxiv_id",
                      "tasks", "image_scopes", "research_types"):
            assert a.get(field) == b.get(field)
        assert [x["name"] for x in a["authors"]] == [x["name"] for x in b["authors"]]
        if a != b:
            changed.append(b["paper_id"])
    assert sorted(changed) == ["curated:e01b89cc03584cb3c615", "curated:fa2ec2d48c2c711dae62"]

    before, after = pair(site.MAP)
    old, new = [{r["id"]: r for r in records} for records in (before, after)]
    assert len(before) == len(old) == 1439
    assert len(after) == len(new) == 1440
    assert len({m["institution_id"] for m in after}) == 562
    assert old.keys() - new.keys() == {"openalex-candidate-339e1d1ce1424d2f"}
    assert all(old[k] == new[k] for k in old.keys() & new.keys())
    expected = {
        "curated-map:043fb37aec7b4dd646d4": (
            "curated:fa2ec2d48c2c711dae62", "mapping:cee3b8a21d3fbd081c42",
            "institution:6dd3ce9e0d5fd1ab", 1.3414, 103.9638),
        "curated-map:ce2cef48a1f52051a84f": (
            "curated:e01b89cc03584cb3c615", "mapping:316bff79b6b0c815edde",
            "institution:2ebe2829700ba07c", 36.1035, 103.729271),
    }
    assert new.keys() - old.keys() == expected.keys()
    for key, identity in expected.items():
        assert tuple(new[key][k] for k in ("paper_id", "mapping_id", "institution_id",
                                         "latitude", "longitude")) == identity
    previous, live = [{m["mapping_id"] for m in records if m.get("mapping_id")}
                      for records in (before, after)]
    assert len(live) == 1192 and live == previous | {r[1] for r in expected.values()}

    forbidden = site.review_only_ids(ROOT)
    assert len(forbidden) == 25 and len(site.PUBLIC_FILES) == 22
    for path in site.PUBLIC_FILES:
        site.validate_public_bytes(path, (ROOT / path).read_bytes(), forbidden)
    # Recheck the specific nested records removed in the boundary repair.
    prior = ops.git(ROOT, "show", "9e1e60709991bbf4214717d45315295fd9cf5e49:" + site.PAPERS)
    removed = set()
    for source, published, candidate in zip(json.loads(prior)["records"], papers, current, strict=True):
        for mapping in source.get("curated_mappings", []):
            if mapping["mapping_id"] in forbidden:
                assert published == candidate
                removed.add(mapping["mapping_id"])
    assert len(removed) == 8


@pytest.mark.parametrize("relative", sorted(ops.APPROVED))
def test_reject_any_extra_change(monkeypatch, relative):
    read = Path.read_bytes

    def mutated(path):
        return read(path) + (b"\n" if path == ROOT / relative else b"")

    monkeypatch.setattr(Path, "read_bytes", mutated)
    with pytest.raises(AssertionError, match="Unauthorized current change"):
        ops.authenticate(ROOT)



@pytest.mark.parametrize("filename", ["institutions.csv", "institution_locations.csv"])
def test_historical_registry_replay_rejects_injected_rollback(filename, monkeypatch):
    from tests import november_publication_endpoint as endpoint
    from tests import b5_04_historical_fixtures as history

    relative = "data/curated/" + filename
    target = ROOT / relative
    historical = ops.published(ROOT, relative)
    assert history.sha256(historical) == history.authenticated_manifest()["successor_sha256"][relative]
    guard = endpoint.versioned_guard(lambda root, read: read(target), ROOT)
    assert guard(ROOT) == historical
    current = target.read_bytes()
    for injected in (historical, current + b"!", historical + b"!"):
        with pytest.raises(AssertionError, match="Changed actual B5-04 operand"):
            guard(ROOT, lambda path: injected if path == target else path.read_bytes())
    read = Path.read_bytes
    monkeypatch.setattr(Path, "read_bytes", lambda p: historical if p == target else read(p))
    with pytest.raises(AssertionError, match="Changed actual B5-04 operand"):
        guard(ROOT, lambda path: current if path == target else read(path))
