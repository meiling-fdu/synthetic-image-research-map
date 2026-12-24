"""Compare the reviewed automatic credits to the immutable Amity release."""
import csv
import json
import subprocess
from pathlib import Path

import pytest

from scripts.curated_institutions import exact_institution_matches
from scripts.export_public_preview import (
    PreviewExportError, apply_candidate_reviews, canonicalize_public_institutions,
    preserve_candidate_source_names,
)

ROOT = Path(__file__).resolve().parents[1]
PARENT = "f239a36389698de52459eee5875111a23d4350d4"
# Publisher positions, including both dual memberships. The SPIE row remains provisional.
POSITIONS = {
    "10.3390/electronics14040665": ("1 1 1 2 3", 4),
    "10.1109/mvip62238.2024.10491148": ("1 2 1", 2),
    "10.1007/978-981-97-3594-5_3": ("1 2 1 3 1", 3),
    "10.1016/j.patter.2022.100511": ("1 1 2 23 4 2 1", 5),
    "10.1007/978-3-031-81308-5_6": ("1 1 1 12 13", 3),
    "10.1016/j.jvcir.2023.103876": ("1 1 1 2 1 3", 3),
    "10.1002/ett.70335": ("1 2", 2),
    "10.1117/12.3119955": ("1 1 1", 1),
    "10.1109/lt64002.2025.10940759": ("1 2 3 4 5 6", 6),
}
REMOVED = {"openalex-candidate-357117c58029fe9f", "openalex-candidate-d28d93ee09defe06"}


def curated(name):
    with (ROOT / "data/curated" / (name + ".csv")).open(encoding="utf-8-sig") as stream:
        return list(csv.DictReader(stream))


def corpus(kind, parent=False):
    name = f"web/data/public_preview_{kind}.json"
    return json.loads(subprocess.check_output(["git", "show", PARENT + ":" + name], cwd=ROOT)
                      if parent else (ROOT / name).read_bytes())


INSTITUTION_RELEASE = "eb6b1b0945e82188cf6fbe1c1c8dfc6b0f4cb031"


def test_nine_paper_scope_and_direct_credits():
    for kind in ("papers", "map_data"):
        old = corpus(kind, True)["records"]
        # Keep the exact order and scope check against the institution release.
        name = f"web/data/public_preview_{kind}.json"
        current = json.loads(subprocess.check_output(
            ["git", "show", INSTITUTION_RELEASE + ":" + name], cwd=ROOT))["records"]
        live = corpus(kind)["records"]
        assert len(live) == len(current) + (3 if kind == "papers" else 12)
        for doi in POSITIONS:
            reviewed = [r for r in current if r.get("doi") == doi]
            assert [r for r in live if r.get("doi") == doi] == reviewed
        kept = [r for r in old if r.get("id") not in REMOVED]
        assert len(kept) == len(current) == (710 if kind == "papers" else 1437)
        changed = set()
        for x, y in zip(kept, current):
            assert all(x.get(k) == y.get(k) for k in ("doi", "id", "paper_id", "institution_id"))
            if x != y:
                changed.add(y["doi"])
                assert [a["name"] for a in x["authors"]] == [a["name"] for a in y["authors"]]
        assert changed == set(list(POSITIONS)[:5])
    assert {r.get("id") for r in old} - {r.get("id") for r in current} == REMOVED
    current = live
    papers = corpus("papers")["records"]
    for doi, (positions, count) in POSITIONS.items():
        paper, = [r for r in papers if r.get("doi") == doi]
        assert len([r for r in old if r.get("doi") == doi]) == count
        pins = [r for r in current if r.get("doi") == doi]
        assert [a["affiliation_indices"] for a in paper["authors"]] == [
            list(map(int, group)) for group in positions.split()]
        assert len(pins) == len(paper["affiliations"])
        for aff in paper["affiliations"]:
            pin, = [r for r in pins if r["institution_id"] == aff["institution_id"]]
            assert pin["institution_authors"] == [
                a["name"] for a in paper["authors"] if aff["index"] in a["affiliation_indices"]]
        if doi == "10.1117/12.3119955":
            assert paper["curation_status"] == "needs_review"
        if doi == "10.1016/j.jvcir.2023.103876":
            assert len(pins) == 3
            assert paper["affiliations"][1]["institution_id"] == "institution:7a0649786398723d"
    campus = [r for r in current if r.get("institution_id") == "institution:b98073e3070abd17"]
    assert len(campus) == 2
    assert {r["location_id"] for r in campus} == {"location:b92f02b30f8fbda75e16"}


def test_shared_term_never_resolves_a_bare_credit():
    registry = curated("institutions")
    aliases = curated("institution_aliases")
    both = {"institution:d327df7fd49c7ebb", "institution:ffd387a3478eb9e9"}
    index = corpus("map_data")["canonical_institution_search_index"]
    assert {i for i, row in index.items() if "bit" in row["normalized_names"]} == both
    for text in ("bit", "BIT", "BiT"):
        assert set(exact_institution_matches(text, registry, aliases)) == both
        raw = dict(institution=text, institution_source="automatic_fallback")
        with pytest.raises(PreviewExportError, match="requires review"):
            canonicalize_public_institutions([], [raw], [], institutions=registry)
        for key in both:
            row = dict(raw, institution_id=key)
            canonicalize_public_institutions([], [row], [], institutions=registry)
            assert row["institution_id"] == key
            assert row["institution"] == index[key]["canonical_name"]
    for text in ("orbit", "bitcoin", "Constantine"):
        assert not exact_institution_matches(text, registry, aliases)
    for term, short in (("SRGE", "78c149de84a6c7d7"), ("SRSEG", "78c149de84a6c7d7"),
                        ("University of Frères Mentouri", "ae98978d5c148689"),
                        ("IPM", "23824a2aff1dfd72")):
        assert exact_institution_matches(term, registry, aliases) == ["institution:" + short]


def test_removal_requires_matching_evidence_and_retained_credit():
    event, = [e for e in curated("institution_audit_log")
              if e["mapping_id"] == "openalex-candidate-d28d93ee09defe06"]
    pins = [r for r in corpus("map_data", True)["records"] if r.get("paper_id") == event["paper_id"]]
    target, = [r for r in pins if r["id"] == event["mapping_id"]]
    for changes in ({"latitude": 0}, {"institution_authors": ["Someone else"]},
                    {"paper_id": "another"}, {"mapping_id": "confirmed"}, {"doi": "other"}):
        with pytest.raises(PreviewExportError):
            apply_candidate_reviews([], [dict(r, **changes) if r is target else r for r in pins],
                                    [event], [])
    with pytest.raises(PreviewExportError, match="retained"):
        apply_candidate_reviews([], [target], [event], [])
    other = dict(target, id="different")
    apply_candidate_reviews([], [other], [event], [])
    assert other == dict(target, id="different")


def test_source_name_survives_only_identical_replay():
    pin = dict(id="test", institution_source="automatic_fallback", institution="Lab (L)")
    old = dict(pin, source_institution="Lab", source_institution_names=["Lab"])
    records = [pin, dict(pin, institution="Another")]
    preserve_candidate_source_names(records, [old])
    assert records[0] == old
    assert "source_institution" not in records[1]
