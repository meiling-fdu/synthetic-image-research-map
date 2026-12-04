"""FR3 archival successor: physical bytes and object identities are separate.

The original 666-paper verifier and all original receipts remain immutable.
This module neither reads restricted blob contents nor reconstructs their files.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
AUTHORITY = "tests/fixtures/fr3_receipt_successor.json"
AUTHORITY_SHA256 = "177bce87b8840df96a0f6ff024594558fc0352a72579ad7cde948c5c4ab8ec57"
COMMIT = "676f66442cb383f1d3ad8484518d4c1629bad68b"
TREE = "1a06ee9aa55affea26622765c66aaaa05930c6ab"
SNAPSHOT = "data/processed/legacy_scope_exclusion_migration_2026_09/predecessor_666_snapshot.json"
LAYERS = "data/processed/legacy_scope_exclusion_migration_2026_09/historical_verification.json"
MIGRATION = "data/processed/legacy_scope_exclusion_migration_2026_09/validation_summary.json"
RESTRICTED = frozenset("data/processed/systematic_tier1_2026_09/baseline/data/manual/" + name
    for name in ("key_papers.csv", "key_papers_enriched.csv", "key_paper_supplement_candidates.csv"))


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def git(root, *args):
    return subprocess.check_output(["git", "--no-optional-locks", *args], cwd=root)


def authority(root=ROOT):
    raw = (root / AUTHORITY).read_bytes()
    assert sha(raw) == AUTHORITY_SHA256, "Unreviewed FR3 authority"
    value = json.loads(raw)
    assert value["schema"] == "fr3-archival-receipt-successor-v1"
    assert value["commit"] == COMMIT and value["tree"] == TREE
    assert set(value["restricted"]) == RESTRICTED
    assert len(value["supersedes"]) == 8 and len(set(value["supersedes"].values())) == 8
    assert git(root, "rev-parse", COMMIT + "^{tree}").decode().strip() == TREE
    for path, expected in {**value["receipts"], **value["original_tests"], **value["original_sources"]}.items():
        source = root / path
        assert source.is_file() and not source.is_symlink(), path
        assert sha(source.read_bytes()) == expected, "Changed original receipt/test: " + path
        assert sha(git(root, "show", COMMIT + ":" + path)) == expected, "Wrong historical receipt/test"
    return value


def object_identity(root, path, expected, policy):
    assert path in RESTRICTED and expected == policy["restricted"][path], "Unauthorized archival substitution"
    assert expected["mode"] == "100644"
    entry = git(root, "ls-tree", "-z", COMMIT, "--", path)
    wanted = f"100644 blob {expected['blob']}\t{path}\0".encode()
    assert entry == wanted, "Wrong historical path, mode or blob"
    git(root, "cat-file", "-e", expected["blob"] + "^{blob}")
    return {"status": "HISTORICAL_OBJECT_IDENTITY_VERIFIED", "commit": COMMIT,
            "tree": TREE, "path": path, "mode": "100644", "blob": expected["blob"],
            "historical_receipt_sha256": expected["receipt_sha256"],
            "physical_bytes_read": False, "content_validation": "CONTENT_VALIDATION_BLOCKED"}


def verify(root=ROOT, read_physical=None):
    """Verify archival identity only; never assert restricted CSV semantics."""
    root = Path(root)
    policy = authority(root)
    snapshot = json.loads((root / SNAPSHOT).read_text())
    from scripts import frozen_predecessor_666 as original
    assert root.resolve() == original.ROOT.resolve(), "Unauthorized successor root"
    # These unchanged functions perform the substantive predecessor checks.
    papers = original.predecessor_public_records()
    maps = original.predecessor_map_records()
    original.predecessor_exclusion_bytes()
    counts = {"public_papers": len(papers), "published_only": sum(p.get("publication_type") != "preprint" for p in papers),
              "mapped_papers": sum(bool(p.get("has_map_location")) for p in papers), "map_markers": len(maps)}
    assert counts == snapshot["counts"]
    physical = {}
    objects = {}
    for path, expected in snapshot["historical_artifact_sha256"].items():
        if path in RESTRICTED:
            assert expected == policy["restricted"][path]["receipt_sha256"]
            objects[path] = object_identity(root, path, policy["restricted"][path], policy)
        else:
            source = root / path
            assert source.is_file() and not source.is_symlink(), "Missing physical artifact: " + path
            actual = sha((read_physical or Path.read_bytes)(source))
            assert actual == expected, "Changed physical artifact: " + path
            physical[path] = actual
    assert len(physical) == 1011 and set(objects) == RESTRICTED
    # Independently cover the exact original per-layer receipt operands.
    old_layers = json.loads((root / LAYERS).read_text())["layers"]
    layers = {}
    for name, layer in old_layers.items():
        entries = layer.get("byte_verified_sha256", {})
        for path, expected in entries.items():
            if path in RESTRICTED:
                assert objects[path]["historical_receipt_sha256"] == expected
            else:
                source = root / path
                assert source.is_file() and not source.is_symlink(), path
                assert sha(source.read_bytes()) == expected, "Changed layer artifact: " + path
        layers[name] = {"historical_receipt_unchanged": True,
                       "physical_artifacts": len(set(entries) - RESTRICTED),
                       "historical_objects": len(set(entries) & RESTRICTED)}
        if name == "666-paper immediate pre-migration predecessor":
            layers[name].update(physical_artifacts=len(physical), historical_objects=len(objects),
                                reconstructed_bytes=3)
    return {"schema": "fr3-archival-receipt-v1", "policy_sha256": AUTHORITY_SHA256,
            "original_physical_requirement": "SUPERSEDED_ARCHIVAL_REQUIREMENT — NOT_EXECUTED_UNDER_FR3",
            "physical_status": "PHYSICAL_BYTES_VERIFIED", "physical_artifact_count": len(physical),
            "physical_artifact_sha256": physical, "reconstructed_byte_count": 3,
            "object_status": "HISTORICAL_OBJECT_IDENTITY_VERIFIED", "object_count": len(objects),
            "objects": objects, "corpus_counts": counts, "layers": layers,
            "restricted_content_status": "CONTENT_VALIDATION_BLOCKED",
            "substantive_content_dependency": False}


def historical_payload(path, root=ROOT):
    """Authenticated old rendering input; never a new physical-verification claim."""
    policy = authority(root)
    assert path in policy["receipts"], "Unapproved historical payload"
    return json.loads((root / path).read_text())
