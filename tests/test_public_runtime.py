"""Production projection, release fingerprints and adversarial publication inputs."""

import gzip
import hashlib
import json
from copy import deepcopy
from pathlib import Path

import pytest

from scripts import build_public_site as site
from scripts import public_runtime as runtime
from scripts.version_public_assets import versioned_html


ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def sources():
    return [(ROOT / name).read_bytes() for name in (site.MAP, site.PAPERS)]


def test_deterministic_runtime_and_complete_reconstruction(sources):
    html = (ROOT / "web/index.html").read_bytes()
    release = runtime.runtime_files(html, *sources)
    assert release == runtime.runtime_files(html, *sources)
    name, data, page = release
    assert name == "web/runtime/public-" + hashlib.sha256(data).hexdigest() + ".json"
    assert name[4:].encode() in page and runtime.SLOT not in page
    for body in [*sources, data]:
        assert runtime.integrity(body).encode() in page
    bundle = json.loads(data)
    from tests.seven_paper_live_expectations import CURRENT_CORPUS_COUNTS as counts
    assert len(bundle["papers"]) == counts["public"]
    assert len(bundle["relationships"]) == counts["relationship_rows"]
    assert all(row[0] >= 0 for row in bundle["relationships"])
    assert len(bundle["graphs"]) < len(bundle["relationships"])
    assert len(data) < 10_000_000 and len(gzip.compress(data)) < 1_300_000
    runtime.validate_projection(bundle, *map(json.loads, sources))
    assert len(site.review_only_ids(ROOT)) == 25
    site.validate_public_bytes(name, data, site.review_only_ids(ROOT))


def test_duplicate_ids_conflicts_unspecified_links_and_marker_overrides():
    author = {"name": "Ada", "is_current_marker_author": False}
    paper = dict(paper_id="a", title="Same", authors=[author], year=2025, abstract="text")
    other = dict(title="Same", year=2025)
    papers = {"metadata": {}, "records": [paper, other, dict(paper, paper_id="b"),
                                           dict(paper, paper_id="b")]}
    maps = {"records": [dict(paper, authors=[dict(author, is_current_marker_author=True)]),
                        dict(other, paper_id="b"), other, dict(paper, abstract="change")]}
    bundle = runtime.projection(maps, papers)
    assert [row[0] for row in bundle["relationships"]] == [0, -1, -1, 0]
    assert "abstract" not in bundle["common"][0]
    runtime.validate_projection(bundle, maps, papers)
    assert not author["is_current_marker_author"]
    for column in range(5):
        bad = deepcopy(bundle)
        bad["relationships"][0][column] = -2
        with pytest.raises(ValueError):
            runtime.validate_projection(bad, maps, papers)
    bundle["papers"][0][-1]["abstract"] = None
    with pytest.raises(ValueError, match="paper mismatch"):
        runtime.validate_projection(bundle, maps, papers)


def test_exact_secondary_identifier_without_title_matching():
    paper = dict(paper_id="curated:1", doi="10.1000/example", openalex_url="W1")
    rows = [dict(doi=paper["doi"]), dict(doi=paper["doi"], openalex_url="W2"),
            dict(paper_id="curated:2", doi=paper["doi"]), dict(title="Same")]
    assert list(runtime.paper_links([paper], rows)) == [0, -1, -1, -1]


def test_unauthorized_schema_and_inconsistent_exports(sources):
    maps, papers = map(json.loads, sources)
    bundle = runtime.projection(maps, papers)
    bundle["schema"] = 99
    with pytest.raises(ValueError, match="schema"):
        runtime.validate_projection(bundle, maps, papers)
    with pytest.raises(ValueError, match="runtime data"):
        site.validate_public_bytes("web/runtime/public-test.json", runtime.encode(bundle), set())
    with pytest.raises(ValueError, match="generations"):
        changed = deepcopy(papers)
        changed["metadata"]["public_preview_generated_at"] = "different-release"
        runtime.runtime_files(runtime.SLOT, sources[0], runtime.encode(changed))
    papers["institution_aliases"] = []
    with pytest.raises(ValueError, match="Inconsistent"):
        runtime.runtime_files(runtime.SLOT, sources[0], runtime.encode(papers))


def test_nested_private_ids_are_rejected_even_outside_referenced_rows(sources):
    forbidden = site.review_only_ids(ROOT)
    marker = sorted(forbidden)[0]
    data = runtime.projection(*map(json.loads, sources))
    for table in ("sites", "common", "graphs", "search", "papers", "relationships", "taxonomy", "venues"):
        data[table].append([{"nested": [marker]}])
        raw = runtime.encode(data)
        for replacement in (b"mapping:", rb"mapping\u003a", rb"mapping\\u003a"):
            with pytest.raises(ValueError, match="Review-only"):
                site.validate_public_bytes("web/runtime/public-test.json",
                                           raw.replace(b"mapping:", replacement), forbidden)
        data[table].pop()


def test_favicon_and_html_versions():
    for page in [ROOT / "index.html", ROOT / "web/index.html", ROOT / "web/methodology.html"]:
        html = page.read_text()
        assert versioned_html(html, page.parent) == html
        assert 'rel="icon"' in html and "assets/mark-96.webp?v=" in html
