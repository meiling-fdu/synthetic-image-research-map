"""One retained Kolkata identity, three independently scoped Noida candidates."""
import csv
import json
from pathlib import Path

import pytest

from scripts.export_public_preview import PreviewExportError, apply_candidate_identities

ROOT = Path(__file__).resolve().parents[1]
KOLKATA = "institution:f7126dbda09b4f9a"
NOIDA = "institution:b3a1d9f3d7027ec1"
SITE = "location:12924e8f59dd75c4822b"


def rows(name):
    with (ROOT / "data/curated" / f"{name}.csv").open(encoding="utf-8-sig") as source:
        return list(csv.DictReader(source))


def test_location_requires_independent_confirmation():
    events = [r for r in rows("institution_audit_log")
              if r["institution_id"] == NOIDA and r["action"] == "mapping_replaced"]
    assert len(events) == 3
    registry = rows("institutions")
    site, = [r for r in rows("institution_locations") if r["location_id"] == SITE]
    for event in events:
        source = dict(json.loads(event["confirmation_text"]), id=event["mapping_id"],
                      institution_id=KOLKATA, institution_source="automatic_fallback",
                      institution_authors=event["new_authors"].split("; "), paper_id=event["paper_id"])
        with pytest.raises(PreviewExportError, match="Unreviewed split"):
            apply_candidate_identities([dict(source, id="new")], events, registry, [site])
        for sites in ([], [dict(site, coordinate_status="pending_review")],
                      [dict(site, institution_id=KOLKATA)], [dict(site, city="New Town")]):
            with pytest.raises(PreviewExportError):
                apply_candidate_identities([source.copy()], events, registry, sites)
        for change in (dict(doi="other"), dict(institution_authors=[]), dict(latitude=28.5),
                       dict(institution="Amity University Kolkata")):
            with pytest.raises(PreviewExportError):
                apply_candidate_identities([dict(source, **change)], events, registry, [site])
        for _ in range(2):
            apply_candidate_identities([source], events, registry, [site])
            assert (source["institution_id"], source["location_id"]) == (NOIDA, SITE)
            assert (source["latitude"], source["longitude"]) == (28.545121, 77.333259)


def test_amity_papers_and_nested_membership():
    expected = {
        "curated:33bd6349b5be2bb00bbd": (NOIDA, "openalex-candidate-c6ff57a34a3508da"),
        "curated:5f78c98d7638d38894e9": (NOIDA, "openalex-candidate-5f1ad09a9b2ede2a"),
        "curated:e523c83dfd233af9e91c": (NOIDA, "openalex-candidate-320c92df99da6849"),
        "curated:616984c24ff3792431e6": (KOLKATA, "curated-map:0e310c58018420f8ecbb"),
    }
    for kind in ("papers", "map_data"):
        data = json.loads((ROOT / f"web/data/public_preview_{kind}.json").read_bytes())
        assert not {KOLKATA, NOIDA}.intersection(data["institution_id_redirects"])
        assert not any("Amity University" in entry["names"]
                       for entry in data["canonical_institution_search_index"].values())
        actual = set()
        for row in data["records"]:
            key = row.get("paper_id")
            assert key != "curated:80e6fc4ce64c001a2b3d"
            ids = [a["institution_id"] for a in row["affiliations"]]
            if not {KOLKATA, NOIDA}.intersection(ids):
                continue
            actual.add(key)
            owner, marker = expected[key]
            assert {KOLKATA, NOIDA}.intersection(ids) == {owner}
            assert [a["institution_id"] for a in row["author_institution_affiliations"]] == ids
            if row.get("id") == marker:
                assert row["institution_id"] == owner
                assert row["location_id"] == (SITE if owner == NOIDA else "location:09b6c14fe356ea7bb956")
            for author in row["authors"]:
                if author["name"] == "Saurabh Agarwal":
                    assert {ids[i-1] for i in author["affiliation_indices"]} == {
                        NOIDA, "institution:1b91d0993efc3a95"}
        assert actual == set(expected)
