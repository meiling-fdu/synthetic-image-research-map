"""Published bylines and superscripts from the four proceedings PDFs."""
import csv
import hashlib
import io
import json
import subprocess
from pathlib import Path

import pytest

from scripts import build_public_site as site
from scripts.seven_paper_scoped_export import key

ROOT = Path(__file__).resolve().parents[1]
BASE = "eb6b1b0945e82188cf6fbe1c1c8dfc6b0f4cb031"
GEN = "curated:9c21b43f9681feb53a21"
EXCLUSION = "exclusion-17cc5ae1bdcacbb2fc44c0bd12d68a46"
BYLINES = {
    "2503.02857": ("Nuria Alina Chandra; Hannah Lee; Ryan Murtfeldt; Lin Qiu; Arnab Karmakar; Emmanuel Tanumihardja; Kevin Farhat; Ben Caffee; Changyeon Lee; Jongwook Choi; Sejin Paik; Aerin Kim; Oren Etzioni",
                   "1 1 12 12 12 12 3 12 4 5 6 17 12", "CVPR", 2026, "Workshop", ""),
    "2311.11278": ("Zhiyuan Yan; Yuhao Luo; Siwei Lyu; Qingshan Liu; Baoyuan Wu",
                   "1 1 2 3 1", "CVPR", 2024, "Main", "10.1109/cvpr52733.2024.00858"),
    "2406.13495": ("Zhiyuan Yan; Taiping Yao; Shen Chen; Yandan Zhao; Xinghe Fu; Junwei Zhu; Donghao Luo; Chengjie Wang; Shouhong Ding; Yunsheng Wu; Li Yuan",
                   "1 2 2 2 2 2 2 2 2 2 1", "NeurIPS", 2024, "Other", "10.52202/079017-0925"),
    "2306.08571": ("Mingjian Zhu; Hanting Chen; Qiangyu Yan; Xudong Huang; Guanyu Lin; Wei Li; Zhijun Tu; Hailin Hu; Jie Hu; Yunhe Wang",
                   "1 1 1 1 1 1 1 1 1 1", "NeurIPS", 2023, "Main", "10.52202/075280-3398"),
}


def before(path):
    return subprocess.check_output(["git", "show", f"{BASE}:{path}"], cwd=ROOT)


def records(path):
    return json.loads((ROOT / path).read_bytes())["records"]


@pytest.mark.parametrize("arxiv", BYLINES)
def test_published_byline(arxiv):
    names, indices, venue, year, track, doi = BYLINES[arxiv]
    paper, = [p for p in records(site.PAPERS)
              if p.get("arxiv_id") == arxiv or (doi and p.get("doi") == doi)]
    assert (paper["venue_acronym"], paper["year"], paper["venue_track"]) == (venue, year, track)
    assert (paper["doi"], paper["arxiv_id"]) == (doi, arxiv)
    assert paper["tasks"] == ["detection"]
    assert paper["research_types"] == (["method"] if arxiv == "2311.11278" else ["dataset", "benchmark"])
    if arxiv == "2306.08571":
        assert paper["paper_id"] == GEN
    else:
        assert paper["publication_status"] == "published"
        assert paper["image_scopes"] == ["fully_generated", "deepfake"]
    if arxiv == "2406.13495":
        assert set(paper["search_institution_ids"]) == {"institution:46e4866d3b2954ab", "institution:3e78e883c14f8bb8"}
        assert paper["venue_track_detail"] == "Datasets and Benchmarks Track"
    rows = [r for r in records(site.MAP) if r.get("paper_id") == paper["paper_id"]]
    assert len(rows) == len(set(indices.replace(" ", "")))
    for row in [paper, *rows]:
        assert [a["name"] for a in row["authors"]] == names.split("; ")
        assert [a["affiliation_indices"] for a in row["authors"]] == [
            list(map(int, group)) for group in indices.split()
        ]


def test_narrow_restoration():
    path = "data/curated/paper_exclusions.csv"
    old, new = [list(csv.DictReader(io.StringIO(raw.decode()))) for raw in
                (before(path), (ROOT / path).read_bytes())]
    row, = [r for r in old if r["exclusion_id"] == EXCLUSION]
    restored = new[old.index(row)]
    assert restored["restored_at"] and "Table 19" in restored["restore_note"]
    assert row["paper_id"] == ""
    row.update(paper_id="curated:823b2411b9ed183ad748", is_active="false", restored_at=restored["restored_at"], restore_note=restored["restore_note"])
    assert old == new


def test_preserve_public_and_private():
    private = site.review_only_ids(ROOT)
    assert len(private) == 25
    assert hashlib.sha256("\n".join(sorted(private)).encode()).hexdigest() == (
        "84ecddd7b95519d6bf9035766dc87fd011b4160d262ba853ce8e79ef9033d626"
    )
    for path in (site.MAP, site.PAPERS):
        raw = (ROOT / path).read_bytes()
        site.validate_public_bytes(path, raw, private | {EXCLUSION})
        marker = path == site.MAP
        # Authenticate the original four-paper transition at its published
        # endpoint. test_candidate_rosters compares every live row to it.
        release = "95be6a38f6cd7b877b58666444c10c55eeabaeac"
        rows = json.loads(subprocess.check_output(
            ["git", "show", release + ":" + path], cwd=ROOT))["records"]
        current = {key(r, marker): r for r in rows}
        assert len(current) == len(rows)
        for old in json.loads(before(path))["records"]:
            new = current.pop(key(old, marker))
            if old.get("paper_id") == GEN:
                for field in ("authors", "author_institution_indices", "author_affiliation_indices"):
                    old[field] = new[field]
            assert old == new
        assert {r["arxiv_id"] for r in current.values()} == BYLINES.keys() - {"2306.08571"}


def test_summary_sources_and_lsda_search_prefixes():
    """Verify the searchable text on both sides of the compact projection."""
    from scripts.public_runtime import projection, validate_projection

    maps, papers = [json.loads((ROOT / path).read_bytes()) for path in (site.MAP, site.PAPERS)]
    bundle = projection(maps, papers)
    validate_projection(bundle, maps, papers)
    with (ROOT / "data/curated/papers.csv").open(encoding="utf-8", newline="") as stream:
        curated = {row["paper_id"]: row for row in csv.DictReader(stream)}
    for payload, packed in ((papers, bundle["papers"]), (maps, bundle["relationships"])):
        hits = []
        for row, encoded in zip(payload["records"], packed, strict=True):
            if row.get("arxiv_id") not in BYLINES or row.get("paper_id") == GEN:
                continue
            source = curated[row["paper_id"]]
            label = "AI-assisted summary based on the published paper."
            assert row["abstract_source"] == source["metadata_source"]
            assert row["abstract_source"].startswith(label)
            assert label not in row["abstract"] and not row.get("ai_summary")
            # The prefix index precedes author flags and record-specific fields.
            text = bundle["search"][encoded[-3]][1]
            assert text["abstract"] == row["abstract"] == source["abstract"]
            if "lsda" in text["abstract"].casefold():
                hits.append(row["paper_id"])
        assert hits == ["curated:c269248752fd8fa67468"] * (1 if payload is papers else 3)


def test_df40_reversible_on_copy(tmp_path):
    from scripts import paper_exclusions as exclusions

    path = tmp_path / "exclusions.csv"
    path.write_bytes((ROOT / "data/curated/paper_exclusions.csv").read_bytes())
    original = exclusions.read_exclusion_rows(path)
    paper, = [r for r in records(site.PAPERS) if r.get("arxiv_id") == "2406.13495"]
    assert exclusions.upsert_active_exclusion(
        paper, "deepfake_only_not_core", "Isolated regression", path
    )["status"] == "created"
    markers = [r for r in records(site.MAP) if r.get("paper_id") == paper["paper_id"]]
    assert len(markers) == 2
    assert exclusions.filter_public_output_pair(
        [paper], markers, exclusions.read_exclusion_rows(path)
    )[:2] == ([], [])
    assert exclusions.restore_active_exclusions(paper, "Isolated reversal", path)["restored"] == 1
    restored = exclusions.read_exclusion_rows(path)
    assert restored[:-1] == original
    assert exclusions.filter_public_output_pair([paper], markers, restored)[:2] == ([paper], markers)
