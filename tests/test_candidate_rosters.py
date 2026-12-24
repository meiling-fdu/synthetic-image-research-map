"""Publisher evidence for DOI-only candidates and protected corporate bylines."""
import csv
import json
import subprocess
from pathlib import Path

import pytest

from scripts import build_public_site as site
from scripts.export_public_preview import apply_candidate_reviews, PreviewExportError
from scripts.seven_paper_scoped_export import key

ROOT = Path(__file__).resolve().parents[1]
BASE = "95be6a38f6cd7b877b58666444c10c55eeabaeac"
NIET = "10.2139/ssrn.5238890"
PUNE = "10.55041/ijsrem30215"
DECISIONS = {
    NIET: ("134d8db26b567b49", "76c8f3b5a1dc8cf8", "Greater Noida", 28.462487, 77.490525,
           "Abhishek Singh; Ritesh Rastogi; Rajeev Kumar"),
    PUNE: ("f31d282d4be83051", "21583637d904d186", "Pune", 18.51957, 73.85535,
           "Prajwal S. Gaikwad; Yadnesh Anil Patil; Ashutosh Manoj Pandey; Naman Tarun Guntiwar; Swaraj Ramdas Buchude"),
}


def records(path, baseline=False):
    raw = (subprocess.check_output(["git", "show", BASE + ":" + path], cwd=ROOT)
           if baseline else (ROOT / path).read_bytes())
    return json.loads(raw)["records"]


def table(name):
    with (ROOT / "data/curated" / (name + ".csv")).open(encoding="utf-8-sig") as stream:
        return list(csv.DictReader(stream))


@pytest.mark.parametrize("doi", DECISIONS)
def test_single_reviewed_credit(doi):
    short, marker, city, lat, lon, line = DECISIONS[doi]
    names = line.split("; ")
    institution = "institution:" + short
    for path in (site.PAPERS, site.MAP):
        row, = [r for r in records(path) if r["doi"] == doi]
        assert [a["name"] for a in row["authors"]] == names
        assert all(a["affiliation_indices"] == [1] and a["affiliation_status"] == "mapped"
                   for a in row["authors"])
        assert [a["institution_id"] for a in row["affiliations"]] == [institution]
        assert row["author_institution_affiliations"][0]["authors"] == names
        assert "journal-iiie-india.com" not in json.dumps(row).lower()
        assert not any("openalex.org/A" in json.dumps(a) for a in row["authors"])
    assert row["id"] == "openalex-candidate-" + marker
    assert row["institution_authors"] == names
    assert (row["country_code"], row["city"], row["latitude"], row["longitude"]) == ("IN", city, lat, lon)
    assert row["institution_id"] == institution


def test_exact_roster_replay():
    papers, markers = ([r for r in records(path, True) if r["doi"] in DECISIONS]
                       for path in (site.PAPERS, site.MAP))
    audits = [a for a in table("institution_audit_log") if a["paper_id"] in {"doi:" + d for d in DECISIONS}]
    assert len(audits) == 2
    for _ in range(2):
        apply_candidate_reviews(papers, markers, audits, table("institution_locations"))
        for row in markers:
            assert row["institution_authors"] == DECISIONS[row["doi"]][-1].split("; ")
    markers[0]["latitude"] = 0
    with pytest.raises(PreviewExportError):
        apply_candidate_reviews(papers, markers, audits, table("institution_locations"))


@pytest.mark.parametrize("path", [site.MAP, site.PAPERS])
def test_preserved_identities(path):
    original, current = records(path, True), records(path)
    assert [key(r) for r in original] == [key(r) for r in current]
    for old, new in zip(original, current):
        if old.get("doi") in DECISIONS:
            for field in ("title", "year", "abstract", "tasks", "image_scopes", "research_types",
                          "publication_status", "publication_type", "openalex_url", "paper_id", "id"):
                assert old.get(field) == new.get(field)
        else:
            assert old == new


def test_corporate_credits():
    papers = {r.get("paper_id"): r for r in records(site.PAPERS)}
    def credits(ident):
        p = papers["curated:" + ident]
        return {a["name"]: [p["affiliations"][i-1]["institution_id"].split(":")[1]
                            for i in a["affiliation_indices"]] for a in p["authors"]}
    europe, japan, usa = "90cbfdc3d90fe8a0", "0da909b4402f8657", "19fd8d03529feb4d"
    a = credits("4c10e64c5b8f09c7333e")
    assert a["Jonathan Brokman"] == [europe, *a["Guy Gilboa"]]
    assert a["Hisashi Kojima"] == [japan]
    assert all(a[n] == [europe] for n in ("Amit Giloni", "Omer Hofman", "Roman Vainshtein"))
    b = credits("f105a82454d369e100b9")
    assert b["Roy Betser"] == [*b["Guy Gilboa"], europe]
    assert credits("a71d70ddfa7227272ffb") == {"Ryosuke Sonoda": [japan], "Ramya Srinivasan": [usa]}
    v = credits("613af6288792f6ece505")
    assert v["Vinija Jain"] == ["8ab1276f56c9f894"]
    assert v["Aman Chadha"] == ["ed72534d79b73fac", "cbc62794911ff31b"]
    amazon = [r for r in records(site.MAP) if r.get("paper_id") == "curated:613af6288792f6ece505"
              and r["institution"] == "Amazon"]
    assert len(amazon) == 1 and "Amazon GenAI" in amazon[0]["raw_affiliation"]


def test_registry_and_unmapped_credits():
    pins = records(site.MAP)
    by_id = {row["institution_id"]: row for row in table("institutions")}
    for short in ("19fd8d03529feb4d", "33d54ba20fb76125", "213a2f107c1f76df"):
        ident = "institution:" + short
        assert by_id[ident]["institution_type"] == "company"
        assert not any(r["institution_id"] == ident for r in pins)
    mappings = [a for a in table("author_institution_mappings")
                if a["institution_id"] == "institution:19fd8d03529feb4d"]
    assert len(mappings) == 1 and "USA" in mappings[0]["raw_affiliation"]
    aliases = {a["alias_name"]: a["institution_id"] for a in table("institution_aliases")}
    assert "NIET" not in aliases
    assert aliases["NIET Greater Noida"] == "institution:" + DECISIONS[NIET][0]
    assert aliases["AISSMS IOIT"] == "institution:" + DECISIONS[PUNE][0]
    assert [r["doi"] for r in pins if r["country_code"] == "NP"] == ["10.1109/access.2024.3522759"]
