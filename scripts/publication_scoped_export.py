"""Authenticated, fail-closed publication projection for the B4-08 transaction.

Compare the same native metadata resolver against predecessor and successor
sources. Apply only that causal delta to authenticated published records; the
ordinary exporter and its deferred affiliation normalization remain unchanged.
"""
from __future__ import annotations

import copy
import csv
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys

# Keep direct script invocation equivalent to ``python -m scripts...``.
if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    __package__ = "scripts"

BASELINE = "676f66442cb383f1d3ad8484518d4c1629bad68b"
SCOPE_PATH = "data/raw/corpus_quality_batch_b_b4_08_2026_12_03/publication_scope.json"
SCOPE_SHA256 = "e548993cb072d63a5f182f4b9620e102d1bfc0e7562713a316785033c403b53b"
OUTPUTS = ("web/data/public_preview_papers.json", "web/data/public_preview_map_data.json")
SOURCES = ("data/curated/papers.csv", "data/curated/venue_aliases.csv",
           "data/curated/review_decisions.csv")
PUBLICATION_FIELDS = frozenset({
    "year", "publication_year", "publication_date", "publication_type",
    "venue", "venue_id", "venue_name", "venue_acronym", "venue_type",
    "venue_track", "venue_aliases", "venue_label", "venue_review_required",
    "venue_review_reason", "ambiguity_status", "metadata_status",
})
MERGE_FIELDS = PUBLICATION_FIELDS - {"ambiguity_status", "metadata_status"}


class ScopedExportError(ValueError):
    pass


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def git(root, *args):
    return subprocess.check_output(["git", "--no-optional-locks", *args], cwd=root)


def rows(raw):
    return list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline="")))


def authenticate(root, baseline=BASELINE):
    root = Path(root).resolve()
    if root != Path(__file__).resolve().parent.parent:
        raise ScopedExportError("Resolver inputs must belong to the executing checkout")
    if baseline != BASELINE:
        raise ScopedExportError("Unapproved publication baseline")
    if subprocess.run(["git", "merge-base", "--is-ancestor", baseline, "HEAD"],
                      cwd=root, capture_output=True).returncode:
        raise ScopedExportError("Published baseline is not an ancestor")
    raw = (root / SCOPE_PATH).read_bytes()
    if sha(raw) != SCOPE_SHA256:
        raise ScopedExportError("Changed publication scope receipt")
    scope = json.loads(raw)
    if scope["baseline"] != baseline or set(scope["candidate_sources"]) != set(SOURCES):
        raise ScopedExportError("Invalid publication source authorization")
    for path, expected in scope["candidate_sources"].items():
        if sha((root / path).read_bytes()) != expected:
            raise ScopedExportError("Unauthorized candidate source change: " + path)
    # Sparse-index flags can hide local changes from git diff. Authenticate the
    # actual curated/manual source bytes independently; only the three known
    # restricted, intentionally absent checklists use exact index/object IDs.
    restricted = {"data/manual/" + p for p in
                  ("key_papers.csv", "key_papers_enriched.csv", "key_paper_supplement_candidates.csv")}
    source_tree = git(root, "ls-tree", "-r", "--full-tree", "-z", baseline,
                      "data/curated", "data/manual")
    for entry in source_tree.rstrip(b"\0").split(b"\0"):
        metadata, name = entry.decode().split("\t", 1)
        mode, kind, oid = metadata.split()
        if name in SOURCES:
            continue
        path = root / name
        if path.is_symlink():
            raise ScopedExportError("Symlink in authoritative sources")
        if not path.is_file():
            flags = git(root, "ls-files", "-v", "--", name).decode().splitlines()
            staged = git(root, "ls-files", "--stage", "--", name).decode().strip()
            if (name not in restricted or flags != ["S " + name]
                    or staged != f"{mode} {oid} 0\t{name}"):
                raise ScopedExportError("Missing unapproved source input: " + name)
            continue
        raw = path.read_bytes()
        if hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest() != oid:
            raise ScopedExportError("Unauthorized source bytes outside transaction: " + name)
    evidence = scope["resolver_evidence"]
    cache = root / "data/raw/venue_audit_crossref"
    actual = {str(p.relative_to(root)) for pattern in ("*.json", "arxiv-full-*.xml")
              for p in cache.glob(pattern)}
    expected = {p for p in evidence if p.startswith("data/raw/venue_audit_crossref/")}
    if actual != expected:
        raise ScopedExportError("Changed resolver evidence inventory")
    for name, digest in evidence.items():
        path = root / name
        if path.is_symlink() or not path.is_file() or sha(path.read_bytes()) != digest:
            raise ScopedExportError("Changed resolver evidence bytes: " + name)
    # Include committed as well as unstaged data changes; source additions also
    # fail closed. The single reviewed scope receipt is the only new raw input.
    changed = set(git(root, "diff", "--name-only", baseline, "--", "data").decode().splitlines())
    untracked = set(git(root, "ls-files", "--others", "--exclude-standard", "--", "data").decode().splitlines())
    derived_report = "data/processed/key_paper_coverage_report.csv"
    if derived_report in changed | untracked:
        from .audit_key_paper_coverage import expected_artifacts
        artifacts, _, errors = expected_artifacts(root)
        if errors or any((root / p).read_text() != text for p, text in artifacts.items()):
            raise ScopedExportError("Noncanonical derived key-paper reports")
    allowed = {*SOURCES, SCOPE_PATH, derived_report}
    if changed - allowed:
        raise ScopedExportError("Unexpected data inputs outside publication scope")
    extra = untracked - allowed
    if extra:
        # CI restores declared historical test inputs without this machine's
        # private info/exclude rules. They are not publication resolver inputs.
        # Never exempt tracked changes or unauthenticated/unlisted additions.
        from .restore_historical_test_fixtures import MANIFEST, PREFLIGHT, FixtureError, restore
        for relative in (MANIFEST, PREFLIGHT):
            if sha((root / relative).read_bytes()) != sha(git(root, "show", baseline + ":" + relative.as_posix())):
                raise ScopedExportError("Unreviewed historical fixture boundary")
        try:
            fixtures = restore(root, check=True)
        except (FixtureError, AssertionError, KeyError, OSError) as error:
            raise ScopedExportError("Unauthenticated restored historical fixtures") from error
        if extra - fixtures["sha256"].keys():
            raise ScopedExportError("Unexpected data inputs outside publication scope")
    old = {path: git(root, "show", baseline + ":" + path) for path in SOURCES}
    decisions = rows((root / SOURCES[2]).read_bytes())
    previous = rows(old[SOURCES[2]])
    if len(previous) != 171 or len(decisions) != 180 or decisions[:171] != previous:
        raise ScopedExportError("Changed decision history or append accounting")
    if decisions[171:] != [a["formal_row"] for a in scope["actions"]]:
        raise ScopedExportError("Decision append differs from reviewed evidence")
    if len({r["decision_id"] for r in decisions}) != len(decisions):
        raise ScopedExportError("Duplicate formal decision identity")
    return scope, old


def project(payloads, source_rows):
    from .curated_export import PaperIdentityCache, PaperIdentityIndex, _merge_curated_paper
    from .venue_audit import VenueAudit, enrich_aliases
    from .public_metadata_status import metadata_status
    from .export_public_preview import synchronize_publication_types

    result = copy.deepcopy(payloads)
    papers, maps = (p["records"] for p in result)
    aliases = enrich_aliases(source_rows[SOURCES[1]])
    audit = VenueAudit(aliases, decisions=source_rows[SOURCES[2]])
    index = PaperIdentityIndex(source_rows[SOURCES[0]], PaperIdentityCache())
    for record in [*papers, *maps]:
        matches = index.matches(record)
        if len(matches) > 1:
            raise ScopedExportError("Ambiguous authoritative paper identity")
        if matches:
            source = audit.effective(matches[0])
            metadata = {k: copy.deepcopy(v) for k, v in source.items() if k in MERGE_FIELDS}
            if str(source.get("year", "")).isdigit():
                metadata["year"] = metadata["publication_year"] = int(source["year"])
            # Native merge needs status to decide precedence, but these fields
            # are controls rather than an authorization to change their values.
            metadata.update({k: source.get(k, "") for k in
                             ("curation_status", "metadata_source", "review_status")})
            _merge_curated_paper(record, metadata)
        effective = audit.effective(record)
        record.clear()
        record.update(effective)
    if synchronize_publication_types(papers, maps):
        raise ScopedExportError("Unresolved publication type in metadata projection")
    # This path owns venue status only. The aggregate needs_review heuristic in
    # full metadata rebuilding can reinterpret an old venue warning as an
    # affiliation warning after venue resolution. Affiliation review is outside
    # this transaction: retain its published status, derive only the venue cell.
    for record in [*papers, *maps]:
        status = copy.deepcopy(record.get("metadata_status", {}))
        venue = metadata_status(record).get("field_overrides", {}).get("venue")
        overrides = status.setdefault("field_overrides", {})
        if venue is None:
            overrides.pop("venue", None)
        else:
            overrides["venue"] = venue
        record["metadata_status"] = status
    return result


def derive(root, baseline=BASELINE):
    root = Path(root).resolve()
    scope, old = authenticate(root, baseline)
    payloads = []
    for path in OUTPUTS:
        raw = git(root, "show", baseline + ":" + path)
        if sha(raw) != scope["baseline_outputs"][path]:
            raise ScopedExportError("Historical public bytes failed authentication")
        payloads.append(json.loads(raw))
    before = project(payloads, {p: rows(old[p]) for p in SOURCES})
    after = project(payloads, {p: rows((root / p).read_bytes()) for p in SOURCES})
    source_papers = rows((root / SOURCES[0]).read_bytes())
    actions = {a["paper_id"]:a for a in scope["actions"]}
    allowed_ids = {p for p,a in actions.items() if a["formal_row"]["action"] != "unresolved"}
    allowed_ids |= set(scope["derived_alias_papers"])
    from .curated_export import PaperIdentityCache, PaperIdentityIndex
    allowed = PaperIdentityIndex([r for r in source_papers if r["paper_id"] in allowed_ids],
                                 PaperIdentityCache())
    output = copy.deepcopy(payloads)
    changes = []
    for path, original, left, right, target in zip(OUTPUTS, payloads, before, after, output):
        if not len(original["records"]) == len(left["records"]) == len(right["records"]):
            raise ScopedExportError("Metadata projection changed record membership")
        for a, b, c, dest in zip(original["records"], left["records"], right["records"], target["records"]):
            identity = lambda r: tuple(r.get(k) for k in ("id", "paper_id", "title", "doi", "arxiv_id"))
            if not identity(a) == identity(b) == identity(c):
                raise ScopedExportError("Metadata projection changed record identity/order")
            fields = {k for k in b.keys() | c.keys() if (k in b) != (k in c) or b.get(k) != c.get(k)}
            if not fields:
                continue
            matches = allowed.matches(a)
            if fields - PUBLICATION_FIELDS or len(matches) != 1:
                raise ScopedExportError("Unexpected candidate resolver drift: " + str(sorted(fields)))
            paper_id = matches[0]["paper_id"]
            approval = actions.get(paper_id, {}).get("approved_public_changes", {})
            permitted = {"venue_review_required", "venue_review_reason", "ambiguity_status", "metadata_status"}
            if approval or paper_id in scope["derived_alias_papers"]:
                permitted |= {"venue", "venue_id", "venue_name", "venue_acronym", "venue_type",
                              "venue_track", "venue_aliases", "venue_label"}
            permitted |= set(approval)
            if fields - permitted:
                raise ScopedExportError("Candidate exceeds action-specific publication authorization")
            if "metadata_status" in fields:
                x, y = copy.deepcopy(b.get("metadata_status", {})), copy.deepcopy(c.get("metadata_status", {}))
                for item in (x, y):
                    item.get("field_overrides", {}).pop("venue", None)
                if x != y:
                    raise ScopedExportError("Non-venue metadata status drift")
            for key in sorted(fields):
                if key in c:
                    dest[key] = copy.deepcopy(c[key])
                else:
                    dest.pop(key, None)
            changes.append({"output": path, "id": a.get("paper_id") or a.get("id"),
                            "title": a.get("title"), "fields": sorted(fields)})
        # A changed resolver must not silently alter headers or non-record data.
        if {k:v for k,v in left.items() if k != "records"} != {k:v for k,v in right.items() if k != "records"}:
            raise ScopedExportError("Unexpected projection header drift")
    # Independently require each promised canonical value, rather than treating
    # the generic publication field allowlist as permission for arbitrary data.
    for record in [*output[0]["records"], *output[1]["records"]]:
        matches = allowed.matches(record)
        if not matches:
            continue
        paper_id = matches[0]["paper_id"]
        approval = actions.get(paper_id, {}).get("approved_public_changes", {})
        if paper_id in scope["derived_alias_papers"]:
            approval = {"venue_id":"venue:international-journal-of-computer-vision",
                        "venue_name":"International Journal of Computer Vision", "venue_acronym":"IJCV",
                        "venue_type":"journal", "venue_track":""}
        if any(record.get(k, "") != v for k,v in approval.items()):
            raise ScopedExportError("Canonical result differs from accepted publication decision")
    return output, changes


def run(root, baseline=BASELINE, dry_run=False):
    root = Path(root).resolve()
    payloads, changes = derive(root, baseline)
    # Existing destinations must be either authenticated A or our exact scoped
    # successor (timestamp excepted). This rejects stale/unreviewed exports.
    def ordered_content(payload):
        value = copy.deepcopy(payload)
        value.get("metadata", {}).pop("public_preview_generated_at", None)
        return value
    for path, successor in zip(OUTPUTS, payloads):
        raw = (root / path).read_bytes()
        predecessor = git(root, "show", baseline + ":" + path)
        if raw != predecessor and ordered_content(json.loads(raw)) != ordered_content(successor):
            raise ScopedExportError("Stale or unauthorized public destination: " + path)
    from .export_public_preview import commit_public_outputs
    from .paper_version_merges import read_paper_version_merges
    commit_public_outputs(root / OUTPUTS[1], payloads[1], root / OUTPUTS[0], payloads[0],
                          read_paper_version_merges(root / "data/curated/paper_version_merges.csv"),
                          dry_run=dry_run)
    return changes
