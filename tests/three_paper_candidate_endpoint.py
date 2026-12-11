"""Authenticate the additive three-paper successor before serving old operands.

The B5-04 checkpoint and B4-08 descriptor remain immutable. This verifier
binds the current checkout to the reviewed remote predecessor and exact
candidate bytes, then checks the semantic append and public preservation.
"""
from collections import Counter
import csv
import hashlib
import io
import json
from pathlib import Path
import subprocess

MANIFEST = "tests/fixtures/three_paper_candidate_successor.json"
MANIFEST_SHA256 = "df21ad7244c94cbfb0c8829e296cd3ef31bcb445d8632347944338bc68956b11"
BASELINE = "a206dcf82773f54904c80de18ce161db78cfdcd0"
TREE = "d38b3e4cac7ad4d2ccdebc0135d028c951b956c9"
TARGETS = frozenset({"curated:ec395d1c6feb7d43c033", "curated:93715a222560a16a3add",
                     "curated:22ed9c750bcf1ff3c80c"})
P3 = "curated:22ed9c750bcf1ff3c80c"
P1 = "curated:ec395d1c6feb7d43c033"
CNRS = "institution:29645bb566fcd576"


def sha(value):
    return hashlib.sha256(value).hexdigest()


def git(root, *args):
    return subprocess.check_output(["git", "--no-optional-locks", *args], cwd=root)


def csv_rows(value):
    return list(csv.DictReader(io.StringIO(value.decode("utf-8-sig"))))


def records(value):
    return json.loads(value)["records"]


def identity(record):
    return (record.get("paper_id") or record.get("doi") or record.get("arxiv_id")
            or (record.get("title"), str(record.get("year") or record.get("publication_year") or "")))


def relationship(record):
    return (identity(record), record.get("institution_id"), record.get("location_id"))


def verify_semantics(before, after, policy):
    """Check the bounded append and all baseline public identities/relationships."""
    additions = policy["expected_deltas"]
    assert before["data/curated/review_decisions.csv"] == after["data/curated/review_decisions.csv"], "Historical review decisions changed"
    for name, expected in (("papers.csv", "canonical_papers"),
                           ("paper_taxonomy.csv", "taxonomy_rows"),
                           ("author_institution_mappings.csv", "affiliation_rows"),
                           ("venue_aliases.csv", "venue_aliases")):
        path = "data/curated/" + name
        assert after[path].startswith(before[path]), "Historical CSV prefix changed: " + path
        old, current = csv_rows(before[path]), csv_rows(after[path])
        assert current[:len(old)] == old and len(current) - len(old) == additions[expected], path
        inserted = current[len(old):]
        if name != "venue_aliases.csv":
            assert {row["paper_id"] for row in inserted} == TARGETS, path
        if name == "papers.csv":
            assert Counter(row["paper_id"] for row in inserted) == Counter(policy["paper_ids"])
        if name == "paper_taxonomy.csv":
            assert Counter(row["paper_id"] for row in inserted) == Counter(policy["paper_ids"])
    old_facts = json.loads(before["data/curated/publication_details.json"])
    facts = json.loads(after["data/curated/publication_details.json"])
    assert facts[:len(old_facts)] == old_facts and len(facts) - len(old_facts) == additions["publication_facts"]
    fact = facts[-1]
    assert fact["identity"]["paper_id"] == P3 and fact["fields"]["publication_status"] == "accepted"
    assert fact["acceptance_source"] == "https://neurips.cc/Downloads/2026"
    assert "https://neurips.cc/Downloads/2026" in fact["sources"]
    assert "https://arxiv.org/abs/2611.06046" in fact["sources"]
    assert not fact["fields"].get("doi") and not fact["fields"].get("paper_url")

    old_papers = records(before["web/data/public_preview_papers.json"])
    papers = records(after["web/data/public_preview_papers.json"])
    old_maps = records(before["web/data/public_preview_map_data.json"])
    maps = records(after["web/data/public_preview_map_data.json"])
    for old, current, key, expected in ((old_papers, papers, identity, "public_papers"),
                                        (old_maps, maps, relationship, "map_relationships")):
        missing = Counter(map(key, old)) - Counter(map(key, current))
        added = Counter(map(key, current)) - Counter(map(key, old))
        assert not missing, "Historical public identity or map relationship removed"
        assert sum(added.values()) == additions[expected]
        assert {item[0] if isinstance(item, tuple) else item for item in added} == TARGETS
        # The prior public fields are part of this transaction's boundary too.
        by_key = {key(record): record for record in current}
        assert all(by_key[key(record)] == record for record in old), "Historical public record fields changed"
    targeted = [paper for paper in papers if paper.get("paper_id") in TARGETS]
    assert len(targeted) == 3 and {paper["paper_id"] for paper in targeted} == TARGETS
    p3 = next(paper for paper in targeted if paper["paper_id"] == P3)
    assert p3["publication_status"] == "accepted" and len(p3["authors"]) == 9
    p3_maps = [row for row in maps if row.get("paper_id") == P3]
    assert len(p3_maps) == 4 and all(row.get("publication_status") == "accepted" for row in p3_maps)
    assert not any(row.get("paper_id") == P1 and row.get("institution_id") == CNRS for row in maps)
    mappings = csv_rows(after["data/curated/author_institution_mappings.csv"])
    p3_mappings = [row for row in mappings if row["paper_id"] == P3]
    assert len(p3_mappings) == 4
    assert sum(len(row["author_order"].split("; ")) for row in p3_mappings) == 10
    held = [row for row in mappings if row["paper_id"] == P1 and row["institution_id"] == CNRS]
    assert len(held) == 1 and held[0]["mapping_status"] == "needs_review" and not held[0]["location_id"]
    formal = lambda rows: sum(row.get("publication_type") in {"conference", "journal", "book"}
                              and row.get("publication_status") != "accepted" for row in rows)
    accepted = lambda rows: sum(row.get("publication_status") == "accepted" for row in rows)
    assert formal(papers) - formal(old_papers) == 2
    assert accepted(papers) - accepted(old_papers) == 1


def verify(root):
    """Authenticate actual files, historical Git objects, and successor semantics."""
    root = Path(root).resolve()
    manifest_path = root / MANIFEST
    assert manifest_path.is_file() and not manifest_path.is_symlink()
    raw = manifest_path.read_bytes()
    assert sha(raw) == MANIFEST_SHA256, "Unreviewed three-paper successor manifest"
    policy = json.loads(raw)
    assert policy["schema"] == "three-paper-current-successor-v1"
    assert policy["baseline_commit"] == BASELINE and policy["baseline_tree"] == TREE
    assert frozenset(policy["paper_ids"]) == TARGETS and len(policy["paper_ids"]) == 3
    assert git(root, "rev-parse", BASELINE + "^{tree}").decode().strip() == TREE
    git(root, "merge-base", "--is-ancestor", BASELINE, "HEAD")
    descriptor = root / policy["predecessor_descriptor"]
    assert sha(descriptor.read_bytes()) == policy["predecessor_descriptor_sha256"]
    before, after = {}, {}
    for relative, expected in policy["files"].items():
        path = root / relative
        assert path.is_file() and not path.is_symlink(), relative
        before[relative] = git(root, "show", BASELINE + ":" + relative)
        after[relative] = path.read_bytes()
        assert sha(before[relative]) == expected["baseline_sha256"], "Wrong predecessor: " + relative
        assert sha(after[relative]) == expected["candidate_sha256"], "Unauthorized current change: " + relative
    verify_semantics(before, after, policy)
    return policy
