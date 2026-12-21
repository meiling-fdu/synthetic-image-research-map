"""Country identity checks from curated locations to CSV and the Pages runtime."""
import csv
import io
import json
from pathlib import Path
import subprocess
from collections import Counter

import pytest

from scripts import public_runtime
from scripts.country_normalization import (
    COUNTRY_NAME_BY_CODE, country_code_for_name, country_identity_issue,
    normalize_country_region,
)
from scripts.publication_details import is_formally_published
from scripts.report_public_preview import normalized_country
from scripts.validate_public_preview import validate_country_fields

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("name,code", [("Germany", "DE"), ("Georgia", "GE"),
                                      ("Netherlands", "NL"), ("The Netherlands", "NL")])
def test_verified_labels(name, code):
    assert country_code_for_name(name) == code
    result = normalize_country_region(name, code)
    assert result["country"] == COUNTRY_NAME_BY_CODE[code]
    assert result["raw_country"] == name
    assert result["raw_country_code"] == code
    assert normalized_country(result) == result["country"]


def test_recover_only_consistent_evidence():
    site = normalize_country_region("India", "", raw_country="IN", raw_country_code="")
    assert (site["country_code"], site["raw_country"], site["raw_country_code"]) == ("IN", "IN", "")
    assert normalize_country_region(**site) == site
    for name, raw in [("India", "DE"), ("India", ""), ("Congo", "IN"), ("Unknown", "ZZ")]:
        assert not normalize_country_region(name, "", raw_country=raw)["country_code"]
    assert not normalize_country_region("India", "", raw_country="IN", raw_country_code="NL")["country_code"]


@pytest.mark.parametrize("name,code", [
    ("Germany", "GE"), ("Georgia", "DE"), ("India", ""), ("India", "ZZ"),
    ("Congo", "DE"), ("India", "in"), ("The Netherlands", "NL"),
])
def test_validation_requires_a_canonical_pair(name, code):
    record = {"country": name, "country_code": code}
    for candidate, marker in [(record, True), ({"aggregated_locations": [record]}, False)]:
        issues = []
        validate_country_fields(0, candidate, issues, marker=marker)
        assert any(issue.level == "ERROR" for issue in issues)
    if name != "The Netherlands":
        assert country_identity_issue(name, code)


@pytest.mark.parametrize("code,region", [("HK", "Hong Kong"), ("MO", "Macau"), ("TW", "Taiwan")])
def test_region_policy(code, region):
    result = normalize_country_region(region, code)
    assert (result["country"], result["country_code"]) == ("China", "CN")
    assert (result["region"], result["region_code"]) == (region, code)
    assert result["raw_country_code"] == code
    assert normalize_country_region(**result) == result


def test_public_pair_report_and_runtime():
    html = (ROOT / "web/index.html").read_bytes()
    inputs = [(ROOT / f"web/data/public_preview_{part}.json").read_bytes()
              for part in ("map_data", "papers")]
    maps, papers = map(json.loads, inputs)
    rows, bibliography = maps["records"], papers["records"]
    for site in rows:
        assert site["country"] == COUNTRY_NAME_BY_CODE[site["country_code"]] == normalized_country(site)
    names = Counter(normalized_country(row) for row in rows)
    assert len(names) == len({r["country_code"] for r in rows})
    assert f"| Countries | {len(names)} |" in (ROOT / "docs/public_preview_report.md").read_text()
    links = list(public_runtime.paper_links(bibliography, rows))
    assert -1 not in links
    for site, index in zip(rows, links):
        assert site["country_code"] in bibliography[index]["aggregated_country_codes"]
        assert site["country"] in bibliography[index]["aggregated_country_names"]
    for code, totals in {"DE": (44, 29, 39, 24), "IN": (56, 32, 54, 30), "NL": (8, 6, 5, 4)}.items():
        hits = [index for row, index in zip(rows, links) if row["country_code"] == code]
        published = [index for index in hits if is_formally_published(bibliography[index])]
        assert (len(hits), len(set(hits)), len(published), len(set(published))) == totals
    result = public_runtime.runtime_files(html, *inputs)
    assert result == public_runtime.runtime_files(html, *inputs)
    public_runtime.validate_projection(json.loads(result[1]), maps, papers)


def test_frontend_country_counts_and_csv():
    app = (ROOT / "web/app.js").read_text()

    def part(start, end):
        offset = app.index(start)
        return app[offset:app.index(end, offset)]

    source = "\n".join((
        part("const CHINA_REGION_BY_CODE", "function noWrapMinZoomForWidth"),
        part("function normalizedLocationName", "function recordLocation"),
        part("function dimensionPaperCounts", "function includeZeroCountOptions"),
        part("function recordCountry", "function recordLatLng"),
        part("function uniqueTextValues", "function orderedPaperLocationSummary"),
        part("const INSTITUTION_CSV_COLUMNS", "const PAPER_CSV_COLUMNS"),
        part("function escapeCsvValue", "function exportFilename"),
        """
        const rows = [
          ["Germany","DE",1], ["Germany","DE",1], ["Georgia","GE",2],
          ["India","",3], ["The Netherlands","NL",4], ["Netherlands","NL",5],
        ].map(([country,country_code,id]) => normalizeCountryRegionRecord(
          {country,country_code,id,raw_country: id === 3 ? "IN" : country}));
        const counts = dimensionPaperCounts(rows, r => countriesForRecord(r,true), r => r.id);
        const cols = INSTITUTION_CSV_COLUMNS.filter(([k]) => ["country","country_code"].includes(k));
        console.log(JSON.stringify([new Set(rows.map(recordCountry)).size,
                                    Object.fromEntries(counts), buildCsv(rows, cols)]));
        """,
    ))
    count, values, text = json.loads(subprocess.check_output(["node", "-e", source], text=True))
    assert count == len(values)
    assert values == {"Germany": 1, "Georgia": 1, "India": 1, "Netherlands": 2}
    for row in csv.DictReader(io.StringIO(text)):
        assert COUNTRY_NAME_BY_CODE[row["country_code"]] == row["country"]
