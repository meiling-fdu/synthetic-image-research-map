"""Verify publication boundaries against the original authenticated release."""

from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import subprocess
from threading import Thread
from urllib.error import HTTPError
from urllib.request import urlopen

import pytest

from scripts import build_public_site as site
from scripts.export_public_preview import (
    PreviewExportError, assert_public_mapping_projection, refresh_preserved_mapping_details,
)

ROOT = Path(__file__).resolve().parents[1]
BEFORE = "9e1e60709991bbf4214717d45315295fd9cf5e49"


def original(path):
    return subprocess.check_output(["git", "show", f"{BEFORE}:{path}"], cwd=ROOT)


def test_only_stale_mapping_details_are_removed():
    for path in ("papers.csv", "author_institution_mappings.csv", "review_decisions.csv",
                 "paper_exclusions.csv", "paper_taxonomy.csv"):
        relative = "data/curated/" + path
        assert (ROOT / relative).read_bytes() == original(relative)
    prior = json.loads(original(site.PAPERS))["records"]
    papers = json.loads((ROOT / site.PAPERS).read_bytes())["records"]
    markers = json.loads((ROOT / site.MAP).read_bytes())["records"]
    assert markers == json.loads(original(site.MAP))["records"]
    assert len(papers) == len(prior) == 706
    forbidden = site.review_only_ids(ROOT)
    assert len(forbidden) == 25
    removed = set()
    changed = set()
    for old, current in zip(prior, papers):
        mappings = old.get("curated_mappings", [])
        approved = [m for m in mappings if m["mapping_id"] not in forbidden]
        assert current.get("curated_mappings", []) == approved
        if approved == mappings:
            assert old == current
            continue
        changed.add(old["paper_id"])
        assert old["aggregated_institution_types"] == ["university"]
        assert current["aggregated_institution_types"] == []
        removed.update(m["mapping_id"] for m in mappings if m not in approved)
        for key in ("paper_id", "title", "doi", "year", "tasks", "image_scopes", "research_types"):
            assert old[key] == current[key]
        assert [a["name"] for a in old["authors"]] == [a["name"] for a in current["authors"]]
        assert not current["affiliations"] and not current.get("search_institution_ids")
        assert all(not a["affiliation_indices"] for a in current["authors"])
        for row in mappings:
            assert row["institution_id"] not in json.dumps(current)
            assert row["raw_affiliation"] not in json.dumps(current, ensure_ascii=False)
    assert len(removed) == 8 and len(changed) == 4


def test_preserved_detail_rebuild_keeps_the_approved_mapping():
    base = {"paper_id": "paper:1", "title": "Example", "year": 2026}
    keep = {**base, "mapping_id": "mapping:active", "mapping_status": "active",
            "institution_id": "institution:1", "institution": "Example", "institution_authors": "Ada"}
    private = {**keep, "mapping_id": "mapping:private", "mapping_status": "needs_review",
               "institution_id": "institution:2", "institution": "Other"}
    paper = {**base, "authors": ["Ada"], "curated_mappings": [keep, private],
             "search_institution_ids": ["institution:2"], "affiliations": [private]}
    with pytest.raises(PreviewExportError, match="public details"):
        assert_public_mapping_projection([paper], [keep])
    refresh_preserved_mapping_details([paper], [], [keep])
    assert [r["mapping_id"] for r in paper["curated_mappings"]] == ["mapping:active"]
    assert "institution:2" not in json.dumps(paper)
    assert_public_mapping_projection([paper], [keep])


def test_site_rejects_before_image_and_all_review_only_ids():
    forbidden = site.review_only_ids(ROOT)
    assert len(forbidden) == 25
    with pytest.raises(ValueError, match="Review-only"):
        site.validate_public_bytes(site.PAPERS, original(site.PAPERS), forbidden)
    for identifier in forbidden:
        raw = json.dumps({"records": [{"curated_mappings": [{"mapping_id": identifier}]}]})
        with pytest.raises(ValueError, match="Review-only"):
            site.validate_public_bytes(site.PAPERS, raw.replace("mapping:", r"mapping\u003a").encode(), forbidden)


def test_direct_urls_serve_only_the_approved_artifact(tmp_path):
    destination = tmp_path / "site"
    site.build_site(destination)
    files = {p.relative_to(destination).as_posix() for p in destination.rglob("*") if p.is_file()}
    runtime, raw, html = site.runtime_files(
        (ROOT / "web/index.html").read_bytes(), (ROOT / site.MAP).read_bytes(),
        (ROOT / site.PAPERS).read_bytes())
    generated = {runtime: raw, **site.application_files(ROOT, html)}
    assert files == set(site.PUBLIC_FILES) | {runtime, "web/helpers.js"}
    assert {p for p in files if p.startswith("web/data/")} == {site.PAPERS, site.MAP}
    assert all(not p.startswith(("data/", ".", "scripts/", "tests/", "web/admin")) for p in files)
    with pytest.raises(FileExistsError):
        site.build_site(destination)
    handler = partial(SimpleHTTPRequestHandler, directory=str(destination))
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
        worker = Thread(target=server.serve_forever, daemon=True)
        worker.start()
        url = f"http://127.0.0.1:{server.server_port}/"
        try:
            for route in (*files, "", "?dataset=preview", "web/", "web/?dataset=preview"):
                with urlopen(url + route, timeout=15) as response:
                    source = route if route in files else ("web/index.html" if route.startswith("web/") else "index.html")
                    expected = generated[source] if source in generated else (ROOT / source).read_bytes()
                    assert response.read() == expected
            for route in ("data/curated/author_institution_mappings.csv", "data/curated/papers.csv",
                          "data/curated/review_decisions.csv", "data/curated/institution_review_queue.csv",
                          "data/manual/key_papers.csv", "web/admin.html", "web/admin.js",
                          "web/data/review_only_mappings.json", "web/data/preview_sync.json",
                          ".admin/review_only_mappings.json", "api/paper/mappings",
                          "web/%2e%2e/data/curated/author_institution_mappings.csv"):
                with pytest.raises(HTTPError) as denied:
                    urlopen(url + route, timeout=5)
                assert denied.value.code == 404
        finally:
            server.shutdown()
            worker.join()


def test_pages_deploys_only_staged_site_from_main():
    workflow = (ROOT / ".github/workflows/public-pages.yml").read_text()
    assert "branches: [main]" in workflow
    assert "pull_request" not in workflow and "workflow_dispatch" not in workflow
    assert 'python scripts/build_public_site.py "$RUNNER_TEMP/public-site"' in workflow
    assert "path: " + "$" + "{{ runner.temp }}/public-site" in workflow
    assert "needs: build" in workflow
    assert workflow.count("github.ref == 'refs/heads/main'") == 2
    assert (ROOT / ".github/workflows/offline-regression.yml").read_bytes() == original(
        ".github/workflows/offline-regression.yml")
