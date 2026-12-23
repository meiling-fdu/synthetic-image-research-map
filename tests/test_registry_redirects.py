"""Registry ownership must not depend on which authors currently have pins."""
import json
from pathlib import Path

import pytest

from scripts.export_public_preview import (
    PreviewExportError, canonicalize_public_institutions, confirmed_alias_id_redirects,
    institution_id_redirects, public_institution_aliases, stable_institution_id,
)

PARIS = "institution:6688d0d34a3ee58b"
UAE = "institution:271362b3e1310a1c"
FRENCH = "institution:e0677ab73955e8f3"


def entity(name, identity):
    return dict(canonical_name=name, institution_id=identity, institution_status="active")


def test_registry_ownership_even_without_a_mapping(capsys):
    registry = [entity("Sorbonne University", PARIS), entity("Sorbonne University Abu Dhabi", UAE)]
    review = dict(institution="Sorbonne University", institution_id=UAE,
                  canonical_institution_name=registry[1]["canonical_name"], review_status="confirmed")
    wrong = dict(review, alias_name="Sorbonne University")
    french = dict(review, alias_name="Sorbonne Université", institution_id=PARIS,
                  canonical_institution_name="Sorbonne University")
    for candidates in ([wrong, french], [french, wrong]):
        aliases = public_institution_aliases(candidates, [review], registry)
        assert confirmed_alias_id_redirects(aliases, registry) == {FRENCH: PARIS}
        assert "requires review" in capsys.readouterr().err
    value = dict(institution_id=PARIS, institution="Sorbonne University Abu Dhabi",
                 source_institution_id=UAE)
    result = canonicalize_public_institutions([], [value], aliases, institutions=registry,
                                              id_redirects={PARIS: UAE})
    assert result[0]["institution_id"] == PARIS


def test_order_independent_ambiguous_names_and_reviewed_merges():
    rows = [dict(alias_name=name, institution_id=target, canonical_institution_name=target,
                 review_status="confirmed") for name, target in (("École", "one"), ("Ecole", "two"))]
    for order in (rows, rows[::-1]):
        assert public_institution_aliases(order) == []
    registry = [entity("School", "one"), entity("School", "two")]
    events = [dict(action="merge", previous_institution_id=a, institution_id=b)
              for a, b in (("retired", "old"), ("old", "one"))]
    assert institution_id_redirects(registry, events) == {"retired": "one", "old": "one"}
    for target, message in (("two", "Conflicting"), ("retired", "cycle")):
        extra = dict(events[-1], institution_id=target)
        with pytest.raises(PreviewExportError, match=message):
            institution_id_redirects(registry, events[:1 if target == "retired" else 2] + [extra])
    a, b = stable_institution_id("A"), stable_institution_id("B")
    aliases = [dict(alias_name="A", canonical_institution_id=b),
               dict(alias_name="B", canonical_institution_id=a)]
    with pytest.raises(PreviewExportError, match="cycle"):
        confirmed_alias_id_redirects(aliases)
    with pytest.raises(PreviewExportError, match="Conflicting"):
        confirmed_alias_id_redirects(aliases[:1], merges={a: "two"})


def test_published_registry_and_hadid_byline():
    for kind in ("papers", "map_data"):
        payload = json.loads((Path(__file__).parents[1] / "web/data" /
                              f"public_preview_{kind}.json").read_bytes())
        index = payload["canonical_institution_search_index"]
        redirects = payload["institution_id_redirects"]
        assert {PARIS, UAE} <= index.keys()
        assert not redirects.keys() & index.keys()
        assert set(redirects.values()) <= index.keys()
        assert redirects[FRENCH] == PARIS
        assert "Sorbonne University" not in index[UAE]["names"]
        papers = set()
        for record in payload["records"]:
            for author in record["authors"]:
                memberships = {record["affiliations"][i - 1]["institution_id"]
                               for i in author["affiliation_indices"]}
                assert PARIS not in memberships
                if author["name"] == "Abdenour Hadid" and UAE in memberships:
                    papers.add(record["paper_id"])
        assert papers == {"curated:" + key for key in (
            "d50b63ed7eabda15c19f", "239572598dfae08d563b", "3ec6b6d00f72f8b450e6",
            "6ca781a0d606a5d5db64", "ce200a9a7aa3dee36fc7", "9722ec2781a3afacade7")}
