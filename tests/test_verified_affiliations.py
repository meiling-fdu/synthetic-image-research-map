"""Publisher superscripts are the closed set for these four reviewed papers."""
import csv
import json
import subprocess
from pathlib import Path

import pytest

from scripts.curated_export import enforce_affiliation_source_precedence

ROOT = Path(__file__).resolve().parents[1]
BASE = "cdffebc4a2b6253b78058e4f065a22beea15f35d"
# Author slots are one-based and follow the final byline, including unmapped labs.
BYLINES = {
    "10.1609/aaai.v40i13.38060": [
        ("Fudan University", range(1, 11), "Shanghai"),
        ("Shanghai Key Laboratory of Intelligent Information Processing", range(1, 11), None),
        ("IEIT System Co., Ltd.", [10], None),
    ],
    "10.21203/rs.3.rs-4259468/v1": [
        ("VISIMO, LLC", [1, 2], "Carnegie"),
        ("Haemonetics (United States)", [3], "Boston"),
    ],
    "10.1109/jiot.2025.3531053": [
        ("Beijing Information Science & Technology University", range(1, 5), None),
    ],
    "10.1109/cvpr52729.2023.01165": [
        ("Beijing Jiaotong University", [1, 2, 3, 5], "Beijing"),
        ("Beijing Key Laboratory of Advanced Information Science and Network Technology",
         [1, 2, 3, 5], None),
        ("Yanshan University", [4], "Qinhuangdao"),
        ("Hebei Key Laboratory of Information Transmission and Signal Processing", [4], None),
    ],
}


def curated(name):
    with (ROOT / "data/curated" / (name + ".csv")).open(encoding="utf-8-sig") as stream:
        return list(csv.DictReader(stream))


def records(kind, revision=None):
    name = f"web/data/public_preview_{kind}.json"
    data = (subprocess.check_output(["git", "show", f"{revision}:{name}"], cwd=ROOT)
            if revision else (ROOT / name).read_bytes())
    return json.loads(data)["records"]


@pytest.fixture(scope="module")
def corpus():
    return [(records(k, BASE), records(k)) for k in ("papers", "map_data")]


def test_scope_and_replayed_candidate_precedence(corpus):
    (old, papers), (candidates, markers) = corpus
    # Keep the original four-paper boundary and independently test the
    # subsequent Amity split against the published affiliation release.
    amity = {"curated:33bd6349b5be2bb00bbd", "curated:5f78c98d7638d38894e9",
             "curated:e523c83dfd233af9e91c", "curated:616984c24ff3792431e6"}
    for kind, (before, live) in zip(("papers", "map_data"), corpus):
        after = records(kind, "f239a36389698de52459eee5875111a23d4350d4")
        assert [r for r in live if r.get("paper_id") in amity] == [
            r for r in after if r.get("paper_id") in amity]
        released = records(kind, "d4558ccc393ac06afedceda6000821285e8acbda")
        assert [r for r in before if r.get("doi") not in BYLINES] == [
            r for r in released if r.get("doi") not in BYLINES]
        assert len(released) == len(after)
        assert [r.get("id") for r in released] == [r.get("id") for r in after]
        assert {r.get("paper_id") for r, current in zip(released, after)
                if r != current} == amity
    assert [p.get("doi") for p in old] == [
        p.get("doi") for p in records("papers", "f239a36389698de52459eee5875111a23d4350d4")]
    # Replay the stale automatic evidence, including fragments and the city
    # homonym, through the same precedence gate as the incremental exporter.
    selected = [dict(p) for p in old if p.get("doi") in BYLINES]
    stale = [dict(m) for m in candidates if m.get("doi") in BYLINES]
    assert {m["doi"] for m in stale} == BYLINES.keys()
    enforce_affiliation_source_precedence(
        selected, stale, curated("author_institution_mappings"), curated("papers")
    )
    assert stale == []


@pytest.mark.parametrize("doi", BYLINES)
def test_author_indices_locations_and_search(corpus, doi):
    (old, papers), (_, markers) = corpus
    previous, = [r for r in old if r.get("doi") == doi]
    paper, = [r for r in papers if r.get("doi") == doi]
    names = [a["name"] for a in previous["authors"]]
    expected = BYLINES[doi]
    rows = [r for r in curated("author_institution_mappings") if r["doi"] == doi]
    assert [r["institution"] for r in rows] == [name for name, _, _ in expected]
    ids = [r["institution_id"] for r in rows]
    assert paper["search_institution_ids"] == ids
    sites = [m for m in markers if m.get("doi") == doi]
    assert paper["map_record_count"] == len(sites)
    assert sorted((m["institution"], m["city"]) for m in sites) == sorted(
        (name, city) for name, _, city in expected if city)
    for index, (name, slots, city) in enumerate(expected):
        authors = [names[i-1] for i in slots]
        row = rows[index]
        assert row["institution_authors"].split("; ") == authors
        assert row["provenance_source"].startswith("https://") and row["raw_affiliation"]
        if city:
            site, = [m for m in sites if m["institution"] == name]
            assert site["institution_authors"] == authors
            assert site["institution_id"] == ids[index]
            assert site["location_id"] == row["location_id"]
        else:
            assert not row["location_id"]
            assert any(r["institution_id"] == ids[index] and r["review_status"] == "pending_review"
                       for r in curated("institution_location_review"))
    for record in [paper, *sites]:
        assert [a["name"] for a in record["authors"]] == names
        assert [v["institution_id"] for v in record["affiliations"]] == ids
        assert [v["authors"] for v in record["author_institution_affiliations"]] == [
            [names[i-1] for i in slots] for _, slots, _ in expected]
        for i, author in enumerate(record["authors"]):
            indices = [j for j, (_, slots, _) in enumerate(expected, 1) if i+1 in slots]
            assert not author["affiliation_fallback"]
            assert author["affiliation_indices"] == indices
            assert record["author_affiliation_indices"][i]["indices"] == indices
            assert record["author_institution_indices"][i]["institution_indices"] == indices
