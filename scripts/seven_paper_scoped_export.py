#!/usr/bin/env python3
"""Retain the published public records while adding verified December papers.

Run the ordinary canonical exporter first. This scoped projection then takes
only the newly generated identities and marker relationships from
that result, preserving every predecessor record and non-record header.
"""
from __future__ import annotations

import argparse
from collections import Counter
import copy
import csv
import json
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
BASELINE = "c158068ae618a69aaf1f52de23ea17613faec80c"
TARGETS = {"curated:aca41ddb71b6e72e7693", "curated:30e9161b076c6588fae2", "curated:6e0e6183190d2de7fb57", "curated:c716a861cf2c9782a440"}
FILES = ("web/data/public_preview_papers.json", "web/data/public_preview_map_data.json")


def key(record, markers=False):
    identity = (record.get("paper_id") or record.get("doi") or record.get("arxiv_id")
                or (record.get("title"), record.get("year") or record.get("publication_year")))
    return (identity, record.get("institution_id"), record.get("location_id")) if markers else identity


def compose(path: str, generated: dict) -> tuple[dict, int]:
    original = json.loads(subprocess.check_output(
        ["git", "--no-optional-locks", "show", BASELINE + ":" + path], cwd=ROOT))
    markers = path.endswith("map_data.json")
    before, current = original["records"], generated["records"]
    old_keys = Counter(key(row, markers) for row in before)
    new_keys = Counter(key(row, markers) for row in current)
    if old_keys - new_keys:
        raise ValueError("Generated export removed a predecessor record: " + path)
    added = new_keys - old_keys
    expected = 4 if markers else 4
    if sum(added.values()) != expected:
        raise ValueError("Unexpected generated record delta: " + path)
    if {item[0] if markers else item for item in added} != (TARGETS & {"curated:aca41ddb71b6e72e7693", "curated:30e9161b076c6588fae2"} if markers else TARGETS):
        raise ValueError("Generated export added an unreviewed identity: " + path)
    if {k: v for k, v in original.items() if k not in {"records", "metadata"}} != {
        k: v for k, v in generated.items() if k not in {"records", "metadata"}
    }:
        raise ValueError("Unexpected public header change: " + path)
    original_metadata = dict(original.get("metadata", {}))
    generated_metadata = dict(generated.get("metadata", {}))
    timestamp = "public_preview_generated_at"
    if {k: v for k, v in original_metadata.items() if k != timestamp} != {
        k: v for k, v in generated_metadata.items() if k != timestamp
    }:
        raise ValueError("Unexpected public metadata change: " + path)
    remaining = added.copy()
    target_rows = []
    for row in current:
        identity = key(row, markers)
        if remaining[identity]:
            target_rows.append(copy.deepcopy(row))
            remaining[identity] -= 1
    if any(remaining.values()):
        raise ValueError("Missing target record: " + path)
    if not markers:
        # --preserve-existing can retain an older abstract_source even after a
        # curated provenance correction. Reapply the reviewed source receipt
        # only to the four new identities before the public projection.
        with (ROOT / "data/curated/papers.csv").open(encoding="utf-8-sig", newline="") as stream:
            reviewed_sources = {
                row["paper_id"]: row["metadata_source"]
                for row in csv.DictReader(stream) if row["paper_id"] in TARGETS
            }
        if set(reviewed_sources) != TARGETS:
            raise ValueError("Missing curated source receipt for target paper")
        for row in target_rows:
            source = reviewed_sources[row["paper_id"]]
            row["metadata_source"] = source
            row["abstract_source"] = source
    result = copy.deepcopy(original)
    result["metadata"][timestamp] = generated_metadata[timestamp]
    result["records"] = [*before, *target_rows]
    old_by_key = {key(row, markers): row for row in before}
    changed_existing = sum(row != old_by_key[key(row, markers)] for row in current
                           if key(row, markers) in old_by_key)
    return result, changed_existing


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    prepared = {}
    for relative in FILES:
        destination = ROOT / relative
        generated = json.loads(destination.read_text(encoding="utf-8"))
        projected, changed = compose(relative, generated)
        prepared[destination] = (destination.read_bytes(),
                                 (json.dumps(projected, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
        print(f"{relative}: retained predecessor; added {4 if relative.endswith('map_data.json') else 4}; "
              f"discarded {changed} unrelated regenerated field changes")
    if not args.apply:
        return
    staged, replaced = {}, []
    try:
        for path, (_, content) in prepared.items():
            fd, name = tempfile.mkstemp(prefix=".three-paper-public-", dir=path.parent)
            staged[path] = Path(name)
            with os.fdopen(fd, "wb") as stream:
                stream.write(content)
                stream.flush()
                os.fsync(stream.fileno())
        for path, temp in staged.items():
            os.replace(temp, path)
            replaced.append(path)
    except Exception:
        for path in reversed(replaced):
            path.write_bytes(prepared[path][0])
        raise
    finally:
        for temp in staged.values():
            temp.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
