"""A reviewed candidate identity belongs to one marker, never to a name."""
import csv
import io
import json
import subprocess
from pathlib import Path

import pytest

from scripts import public_runtime
from scripts.export_public_preview import (
    PreviewExportError, apply_candidate_identities, canonicalize_public_institutions,
)

ROOT = Path(__file__).resolve().parents[1]
CN = "institution:592f613084a7ca9d"
BD = "institution:16af91b38bb67588"
PAPER = "curated:956d2d2b985a37370655"
MARKER = "openalex-candidate-bc20da838ae663dc"
AUTHOR = "Farhad Uz Zaman"
NAME = "Southeast University"


def curated(name):
    with (ROOT / "data/curated" / (name + ".csv")).open(encoding="utf-8-sig") as stream:
        return list(csv.DictReader(stream))


def public(kind):
    return json.loads((ROOT / "web/data" / f"public_preview_{kind}.json").read_bytes())


def test_fallback_requires_evidence_and_respects_explicit_ids():
    institutions = curated("institutions")
    locations = curated("institution_locations")
    raw = dict(institution=NAME, country_code="BD", institution_source="automatic_fallback")

    def resolve(record, aliases=()):
        return canonicalize_public_institutions([], [record], aliases, locations, institutions)[0]

    with pytest.raises(PreviewExportError, match="requires review"):
        resolve(raw.copy())
    assert resolve(dict(raw, institution_id=BD))["institution_id"] == BD
    assert resolve(dict(raw, country_code="CN"))["institution_id"] == CN
    # A second confirmed campus makes both countries legitimate evidence.
    locations.append(dict(institution=NAME, institution_id=CN, country_code="BD"))
    assert resolve(raw.copy())["institution_id"] == CN
    aliases = [dict(alias_name="Shared", canonical_institution_id=i) for i in [CN, BD]]
    with pytest.raises(PreviewExportError, match="requires review"):
        resolve(dict(raw, institution="Shared"), aliases)
    assert resolve(dict(raw, institution="Shared", institution_id=BD), aliases)["institution_id"] == BD


def test_review_is_exact_and_idempotent():
    institutions = curated("institutions")
    event, = [r for r in curated("institution_audit_log") if r["mapping_id"] == MARKER]
    source = dict(id=MARKER, paper_id=PAPER, institution=NAME, institution_authors=[AUTHOR],
                  institution_source="automatic_fallback", doi="10.1109/iccit60459.2023.10440990",
                  country_code="BD", city="Dhaka", latitude=23.7104, longitude=90.40744)
    for k, v in dict(paper_id="another", doi="another", institution_authors=["another"],
                     country_code="CN", longitude=118.8156, location_id="new", mapping_id="trusted",
                     institution_id="unrelated").items():
        with pytest.raises(PreviewExportError):
            apply_candidate_identities([dict(source, **{k: v})], [event], institutions)
    for evidence in [[event, event], [dict(event, confirmation_text="{}")]]:
        with pytest.raises(PreviewExportError):
            apply_candidate_identities([source.copy()], evidence, institutions)
    other = dict(source, id="other")
    row = source.copy()
    for _ in range(2):
        apply_candidate_identities([row, other], [event], institutions)
        assert row == dict(source, institution=NAME + " (Bangladesh)", institution_id=BD)
        assert other == dict(source, id="other")


def test_reviewed_graph_and_runtime():
    maps, papers = public("map_data"), public("papers")
    index = maps["canonical_institution_search_index"]
    assert {r["institution_id"] for r in curated("institutions")
            if r["canonical_name"] in (NAME, NAME + " (Bangladesh)")} == {CN, BD}
    for i in (BD, CN):
        assert i in index and i not in maps["institution_id_redirects"]
    fuse, = [r for r in curated("author_institution_mappings")
             if r["mapping_id"] == "mapping:b02883fec4a099b9ae1e"]
    assert (fuse["institution_id"], fuse["institution_authors"]) == (BD, AUTHOR)
    assert not any(r["institution_id"] == BD for r in curated("institution_locations"))
    assert any(r["institution_id"] == BD and r["related_paper_id"] == fuse["paper_id"]
               and r["review_status"] == "pending_review" and r["coordinate_status"] == "missing"
               for r in curated("institution_location_review"))
    sites = [r for r in maps["records"] if r["institution_id"] in (CN, BD)]
    assert {(r["id"], r["institution_id"], r["latitude"], r["longitude"]) for r in sites} == {
        (MARKER, BD, 23.7104, 90.40744),
        ("curated-map:a44d68a88bac640a86a7", CN, 31.8892, 118.8156),
        ("curated-map:6b5715ceccc22725bfd1", CN, 31.8892, 118.8156),
    }
    paper, = [r for r in papers["records"] if r.get("paper_id") == PAPER]
    markers = [r for r in maps["records"] if r.get("paper_id") == PAPER]
    assert {r["id"] for r in markers} == {MARKER, "openalex-candidate-49b714a0d2ace2d9"}
    for row in [paper, *markers]:
        assert CN not in json.dumps(row)
        for k in ("author_institution_indices", "author_affiliation_indices"):
            author, = [a for a in row[k] if a["author"] == AUTHOR]
            assert author["institution_ids"] == [BD]
        for k in ("affiliations", "author_institution_affiliations"):
            assert [a["institution_id"] for a in row[k]] == ["institution:c04d9c3ee6b155d2", BD]
    assert paper["aggregated_locations"][1]["institution_id"] == BD
    bundle = public_runtime.projection(maps, papers)
    public_runtime.validate_projection(bundle, maps, papers)
    assert public_runtime.projection(maps, papers) == bundle


def test_public_search_csv_and_historical_marker():
    app = (ROOT / "web/app.js").read_text()

    def part(start, end):
        offset = app.index(start)
        return app[offset:app.index(end, offset)]

    source = "\n".join((
        part("function institutionIdentity(", "function affiliationIdentity("),
        part("function recordInstitution(", "function recordCountry("),
        part("function recordMatchesInstitutionIdentities(", "function institutionMatchName("),
        part("function normalizedSearchText(", "function buildCanonicalInstitutionResolver("),
        part("function searchTextMatchesTerms(", "function buildInstitutionHierarchyIndex("),
        part("function escapeCsvValue(", "function exportFilename("),
        "function restore(state) {",
        part('  if (state.marker === "id:institution:', '  if (state.institution) {'),
        "return state;}",
        """
        const assert = require("node:assert/strict");
        const InstitutionDisplay = require("./web/institution_display.js");
        const suggestions = require("./web/keyword_suggestions.js");
        const data = require("./web/data/public_preview_map_data.json");
        const records = data.records;
        const canonicalInstitutionSearchIndex = data.canonical_institution_search_index;
        const institutionIdRedirects = data.institution_id_redirects;
        const paris = "id:institution:6688d0d34a3ee58b";
        assert.equal(restore({institution:paris}).institution,paris);
        assert.equal(restore({institution:"id:institution:e0677ab73955e8f3"}).institution,paris);
        const rows = records.filter(r => searchTextMatchesTerms(
          recordInstitution(r).toLowerCase(), ["southeast", "university"]));
        const index = suggestions.build(rows.map(r => ({
          type: "Institutions", label: recordInstitution(r), id: institutionIdentity(r)
        })));
        const hits = suggestions.find(index, "southeast university");
        assert.equal(new Set(hits.map(x=>x.label)).size, 2);
        const cn = "id:institution:592f613084a7ca9d";
        const bd = "id:institution:16af91b38bb67588";
        const search = buildInstitutionSearchIndex(rows, [], [], [], data.canonical_institution_search_index);
        assert.deepEqual(resolveInstitutionSearchIdentities("Southeast University",search),new Set([cn,bd]));
        assert.equal(resolveInstitutionSearch("Southeast University (Bangladesh)",search),bd);
        const filter = id => rows.filter(r => recordMatchesInstitutionIdentities(r,new Set([id]),true));
        assert.equal(filter(cn).length,2);
        assert.equal(filter(bd).length,1);
        const old = cn + "||coordinates:23.7104,90.40744";
        assert.equal(restore({institution:cn}).institution,cn);
        assert.equal(restore({marker:old,institution:cn}).institution,bd);
        assert.equal(restore({marker:old}).marker,markerInstitutionIdentity(filter(bd)[0]));
        const current = markerInstitutionIdentity(filter(cn)[0]);
        assert.equal(restore({marker:current}).marker,current);
        console.log(buildCsv(rows,[["id",institutionIdentity],["name",recordInstitution]]));
        """,
    ))
    text = subprocess.check_output(["node", "-e", source], cwd=ROOT, text=True)
    assert {r["id"]: r["name"] for r in csv.DictReader(io.StringIO(text))} == {
        "id:" + CN: NAME, "id:" + BD: NAME + " (Bangladesh)",
    }
