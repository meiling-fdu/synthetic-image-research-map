#!/usr/bin/env python3
"""Serve the local maintainer paper browser and durable exclusion workflow."""

from __future__ import annotations

import argparse
import csv
import hashlib
import hmac
import ipaddress
import json
import logging
import os
import re
import secrets
import sys
import threading
import time
import unicodedata
from collections import defaultdict
from datetime import datetime, timezone
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable, DefaultDict, Dict, Iterable, List, Mapping, Sequence, Tuple
from urllib.parse import parse_qs, unquote, urlsplit

try:
    from .admin_workflows import (
        AdminWorkflowError,
        git_status_result,
        run_workflow,
    )
    from .curated_schema import ALLOWED_EXCLUSION_REASONS, normalize_curation_status
    from .arxiv_autofill import (
        DEFAULT_CURATED_ARXIV_LINKS_PATH,
        ArxivLookupError,
        apply_curated_arxiv_metadata,
        autofill_public_map_arxiv_ids,
        base_arxiv_id as normalize_arxiv_id,
        discover_public_map_arxiv_candidates,
        missing_public_map_arxiv_papers,
        curated_arxiv_override_for_record,
        set_curated_arxiv_override,
    )
    from .curated_papers import (
        DEFAULT_CURATED_PAPERS_PATH,
        CuratedPaperError,
        DuplicatePaperError,
        create_curated_paper,
        update_curated_paper,
    )
    from .curated_mappings import (
        DEFAULT_LOCATION_REVIEW_PATH,
        DEFAULT_MAPPINGS_PATH,
        CuratedMappingError,
        DuplicateMappingError,
        create_mapping,
        create_mapping_candidates,
        exclude_mapping,
        load_location_reviews,
        load_mappings,
        location_reviews_for_paper,
        mapping_location_state,
        mappings_for_paper,
        reorder_mappings,
        replace_all_mappings,
        update_mapping,
        save_location_reviews,
    )
    from .curated_locations import (
        DEFAULT_INSTITUTION_ALIASES_PATH,
        DEFAULT_INSTITUTION_LOCATIONS_PATH,
        CuratedLocationError,
        confirm_alias,
        create_or_update_confirmed_location,
        location_review_payload,
        load_confirmed_locations,
        load_institution_aliases,
        load_location_review_queue,
        normalize_institution_name,
        mark_queue_row,
        queue_row_id,
    )
    from .curated_institutions import (
        DEFAULT_AUDIT_PATH,
        DEFAULT_INSTITUTIONS_PATH,
        DEFAULT_LOCATION_AUDIT_PATH,
        CuratedInstitutionError,
        add_institution_alias,
        exact_institution_matches,
        ignore_institution,
        institution_impact,
        load_institutions,
        merge_institutions,
        set_parent_institution,
        update_institution_identity,
        update_institution_location,
    )
    from .institution_types import classify_institution_type
    from .openalex_paper_search import (
        OpenAlexFetchError,
        OpenAlexSearchInputError,
        search_openalex_papers,
    )
    from .paper_exclusions import (
        DEFAULT_EXCLUSIONS_PATH,
        PaperExclusionError,
        restore_active_exclusions,
        upsert_active_exclusion,
    )
    from .publication_types import normalize_book_record
    from .paper_taxonomy import taxonomy_from_record
    from .paper_version_merges import (
        active_confirmed_merges, read_paper_version_merges, record_matches_merge_side,
    )
    from .public_preview_sync import (
        DEFAULT_STATE_PATH as DEFAULT_PUBLIC_PREVIEW_SYNC_STATE_PATH,
        PublicPreviewSyncCoordinator,
    )
    from .admin_review_queues import (
        AdminReviewQueueError,
        ReviewContext,
        QUEUE_ENDPOINTS,
        build_action_queues,
        dashboard_data,
        load_manual_import_queue,
        load_queue,
    )
    from .admin_geocoding import (
        city_resolution_result,
        GeocodingInputError,
        GeocodingProviderError,
        GeocodingRateLimitError,
        configured_geocoder,
    )
    from .review_decisions import (
        DEFAULT_REVIEW_DECISIONS_PATH,
        ReviewDecisionError,
        read_review_decisions,
        upsert_review_decision,
    )
    from .institution_consistency import (
        DEFAULT_REPORT_PATH as INSTITUTION_CONSISTENCY_REPORT_PATH,
    )
    from .institution_review_queue import (
        DEFAULT_QUEUE_PATH as INSTITUTION_REVIEW_QUEUE_PATH,
        InstitutionReviewQueueError,
        load_queue as load_institution_review_queue,
        queue_payload as institution_queue_payload,
        reconcile_mapping_changes,
    )
    from .institution_cleanup import apply_cleanup_action
    from .venues import (
        DEFAULT_VENUE_ALIASES_PATH,
        VenueRegistryError,
        canonical_venue_by_id,
        canonical_venue_options,
        canonicalize_record,
        create_canonical_venue,
        materialize_canonical_venue_metadata,
        read_venue_aliases,
        resolve_or_create_canonical_venue,
    )
except ImportError:
    from admin_workflows import (
        AdminWorkflowError,
        git_status_result,
        run_workflow,
    )
    from curated_schema import ALLOWED_EXCLUSION_REASONS, normalize_curation_status
    from arxiv_autofill import (
        DEFAULT_CURATED_ARXIV_LINKS_PATH,
        ArxivLookupError,
        apply_curated_arxiv_metadata,
        autofill_public_map_arxiv_ids,
        base_arxiv_id as normalize_arxiv_id,
        discover_public_map_arxiv_candidates,
        missing_public_map_arxiv_papers,
        curated_arxiv_override_for_record,
        set_curated_arxiv_override,
    )
    from curated_papers import (
        DEFAULT_CURATED_PAPERS_PATH,
        CuratedPaperError,
        DuplicatePaperError,
        create_curated_paper,
        update_curated_paper,
    )
    from curated_mappings import (
        DEFAULT_LOCATION_REVIEW_PATH,
        DEFAULT_MAPPINGS_PATH,
        CuratedMappingError,
        DuplicateMappingError,
        create_mapping,
        create_mapping_candidates,
        exclude_mapping,
        load_location_reviews,
        load_mappings,
        location_reviews_for_paper,
        mapping_location_state,
        mappings_for_paper,
        reorder_mappings,
        replace_all_mappings,
        update_mapping,
        save_location_reviews,
    )
    from curated_locations import (
        DEFAULT_INSTITUTION_ALIASES_PATH,
        DEFAULT_INSTITUTION_LOCATIONS_PATH,
        CuratedLocationError,
        confirm_alias,
        create_or_update_confirmed_location,
        location_review_payload,
        load_confirmed_locations,
        load_institution_aliases,
        load_location_review_queue,
        normalize_institution_name,
        mark_queue_row,
        queue_row_id,
    )
    from curated_institutions import (
        DEFAULT_AUDIT_PATH,
        DEFAULT_INSTITUTIONS_PATH,
        DEFAULT_LOCATION_AUDIT_PATH,
        CuratedInstitutionError,
        add_institution_alias,
        exact_institution_matches,
        ignore_institution,
        institution_impact,
        load_institutions,
        merge_institutions,
        set_parent_institution,
        update_institution_identity,
        update_institution_location,
    )
    from institution_types import classify_institution_type
    from openalex_paper_search import (
        OpenAlexFetchError,
        OpenAlexSearchInputError,
        search_openalex_papers,
    )
    from paper_exclusions import (
        DEFAULT_EXCLUSIONS_PATH,
        PaperExclusionError,
        restore_active_exclusions,
        upsert_active_exclusion,
    )
    from publication_types import normalize_book_record
    from paper_taxonomy import taxonomy_from_record
    from paper_version_merges import (
        active_confirmed_merges, read_paper_version_merges, record_matches_merge_side,
    )
    from public_preview_sync import (
        DEFAULT_STATE_PATH as DEFAULT_PUBLIC_PREVIEW_SYNC_STATE_PATH,
        PublicPreviewSyncCoordinator,
    )
    from admin_review_queues import (
        AdminReviewQueueError,
        ReviewContext,
        QUEUE_ENDPOINTS,
        build_action_queues,
        dashboard_data,
        load_manual_import_queue,
        load_queue,
    )
    from admin_geocoding import (
        city_resolution_result,
        GeocodingInputError,
        GeocodingProviderError,
        GeocodingRateLimitError,
        configured_geocoder,
    )
    from review_decisions import (
        DEFAULT_REVIEW_DECISIONS_PATH,
        ReviewDecisionError,
        read_review_decisions,
        upsert_review_decision,
    )
    from institution_consistency import (
        DEFAULT_REPORT_PATH as INSTITUTION_CONSISTENCY_REPORT_PATH,
    )
    from institution_review_queue import (
        DEFAULT_QUEUE_PATH as INSTITUTION_REVIEW_QUEUE_PATH,
        InstitutionReviewQueueError,
        load_queue as load_institution_review_queue,
        queue_payload as institution_queue_payload,
        reconcile_mapping_changes,
    )
    from institution_cleanup import apply_cleanup_action
    from venues import (
        DEFAULT_VENUE_ALIASES_PATH,
        VenueRegistryError,
        canonical_venue_by_id,
        canonical_venue_options,
        canonicalize_record,
        create_canonical_venue,
        materialize_canonical_venue_metadata,
        read_venue_aliases,
        resolve_or_create_canonical_venue,
    )

REPOSITORY_ROOT = Path(__file__).resolve().parent.parent
WEB_DIR = REPOSITORY_ROOT / "web"
PUBLIC_PAPERS_PATH = WEB_DIR / "data" / "public_preview_papers.json"
PUBLIC_MAP_PATH = WEB_DIR / "data" / "public_preview_map_data.json"
CANONICAL_CANDIDATE_MAP_PATH = WEB_DIR / "data" / "openalex_candidate_map_data.json"
AUTHOR_MAPPING_REPORT_PATH = (
    REPOSITORY_ROOT / "data" / "manual" / "missing_author_mappings_report.csv"
)
AUTHOR_MAPPING_MARKDOWN_PATH = (
    REPOSITORY_ROOT / "docs" / "missing_author_mappings_report.md"
)
CURATED_PAPERS_PATH = DEFAULT_CURATED_PAPERS_PATH
CURATED_EXCLUSIONS_PATH = DEFAULT_EXCLUSIONS_PATH
CURATED_MAPPINGS_PATH = DEFAULT_MAPPINGS_PATH
LOCATION_REVIEW_PATH = DEFAULT_LOCATION_REVIEW_PATH
INSTITUTION_LOCATIONS_PATH = DEFAULT_INSTITUTION_LOCATIONS_PATH
INSTITUTIONS_PATH = DEFAULT_INSTITUTIONS_PATH
INSTITUTION_HIERARCHY_PATH = REPOSITORY_ROOT / "data" / "curated" / "institution_hierarchy.csv"
INSTITUTION_SEARCH_RELATIONSHIPS_PATH = (
    REPOSITORY_ROOT / "data" / "curated" / "institution_search_relationships.csv"
)
DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8765
LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1"}
TRUE_VALUES = {"1", "true", "yes", "y"}
MAX_REQUEST_BYTES = 64 * 1024
EXCLUSION_WRITE_LOCK = threading.Lock()
CURATED_PAPER_WRITE_LOCK = threading.Lock()
VENUE_REGISTRY_WRITE_LOCK = threading.Lock()
ARXIV_AUTOFILL_LOCK = threading.Lock()
ARXIV_AUTOFILL_STATE_LOCK = threading.Lock()
CURATED_ARXIV_LINK_WRITE_LOCK = threading.Lock()
ARXIV_AUTOFILL_STATE: Dict[str, Any] = {
    "status": "idle",
    "total_eligible_papers": 0,
    "papers_requiring_lookup": 0,
    "processed_lookups": 0,
    "exact_matches_added": 0,
    "no_matches": 0,
    "ambiguous_matches": 0,
    "failed_lookups": 0,
    "current_paper_title": "",
    "start_time": None,
    "completion_time": None,
    "final_error": "",
    "result": None,
}
CURATED_MAPPING_WRITE_LOCK = threading.Lock()
CURATED_LOCATION_WRITE_LOCK = threading.Lock()
CURATED_INSTITUTION_WRITE_LOCK = threading.Lock()
REVIEW_DECISION_WRITE_LOCK = threading.Lock()
INSTITUTION_CLEANUP_WRITE_LOCK = threading.Lock()
AUTHOR_MAPPING_REPORT_WRITE_LOCK = threading.Lock()

AUTHOR_MAPPING_COVERAGE_ENDPOINTS = {
    "/api/review/author-mapping-coverage",
    "/api/reports/author-mapping-coverage",
}
AUTHOR_MAPPING_GENERATE_ENDPOINT = (
    "/api/review/author-mapping-coverage/generate"
)

WORKFLOW_ENDPOINTS = {
    "/api/run-curated-validation": "curated_validation",
    "/api/export-preview": "export_preview",
    "/api/run-public-validation": "public_validation",
    "/api/run-full-refresh": "full_refresh",
    "/api/publish-changes": "publish_changes",
}

STATIC_ROUTES = {
    "/admin/": (WEB_DIR / "admin.html", "text/html; charset=utf-8"),
    "/admin.js": (WEB_DIR / "admin.js", "text/javascript; charset=utf-8"),
    "/title_markup.js": (
        WEB_DIR / "title_markup.js",
        "text/javascript; charset=utf-8",
    ),
    "/admin.css": (WEB_DIR / "admin.css", "text/css; charset=utf-8"),
    "/institution_type_labels.js": (
        WEB_DIR / "institution_type_labels.js",
        "text/javascript; charset=utf-8",
    ),
    "/institution_display.js": (
        WEB_DIR / "institution_display.js",
        "text/javascript; charset=utf-8",
    ),
    "/docs/missing_author_mappings_report.md": (
        AUTHOR_MAPPING_MARKDOWN_PATH,
        "text/markdown; charset=utf-8",
    ),
}
LOGGER = logging.getLogger(__name__)
PERF_LOG_ENABLED = os.environ.get("ADMIN_PERF_LOG", "").lower() in {
    "1",
    "true",
    "yes",
    "on",
}


class PerfTrace:
    def __init__(self, label: str):
        self.label = label
        self.started = time.perf_counter()
        self.last = self.started
        self.stages: List[Dict[str, Any]] = []

    def mark(self, name: str) -> None:
        now = time.perf_counter()
        self.stages.append(
            {
                "stage": name,
                "seconds": round(now - self.last, 4),
                "elapsed_seconds": round(now - self.started, 4),
            }
        )
        self.last = now

    def finish(self) -> List[Dict[str, Any]]:
        self.mark("total")
        if PERF_LOG_ENABLED:
            LOGGER.info(
                "%s timings: %s",
                self.label,
                " | ".join(
                    f"{stage['stage']}={stage['seconds']:.4f}s"
                    for stage in self.stages
                ),
            )
        return self.stages


def snapshot_files(paths: Sequence[Path]) -> Dict[Path, bytes | None]:
    return {
        path: path.read_bytes() if path.exists() else None
        for path in paths
    }


def restore_file_snapshots(snapshots: Mapping[Path, bytes | None]) -> None:
    for path, content in snapshots.items():
        if content is None:
            if path.exists():
                path.unlink()
            continue
        temporary = path.with_suffix(path.suffix + ".rollback.tmp")
        temporary.parent.mkdir(parents=True, exist_ok=True)
        temporary.write_bytes(content)
        temporary.replace(path)


class AdminDataError(RuntimeError):
    """An expected local data error that should not produce a traceback."""


def clean(value: Any) -> str:
    if value is None:
        return ""
    return " ".join(str(value).split())


def normalized_title(value: Any) -> str:
    text = unicodedata.normalize("NFKC", clean(value)).casefold()
    return " ".join(re.findall(r"\w+", text, flags=re.UNICODE))


def normalized_doi(value: Any) -> str:
    return re.sub(
        r"^https?://(?:dx\.)?doi\.org/",
        "",
        clean(value),
        flags=re.IGNORECASE,
    ).casefold()


def normalized_openalex_url(value: Any) -> str:
    return clean(value).casefold().rstrip("/")


def record_year(record: Mapping[str, Any]) -> str:
    return clean(record.get("year") or record.get("publication_year"))


def title_year_key(record: Mapping[str, Any]) -> str:
    title = normalized_title(record.get("title"))
    year = record_year(record)
    return f"{title}|{year}" if title and year else ""


def identity_keys(record: Mapping[str, Any]) -> List[str]:
    keys: List[str] = []
    openalex_url = normalized_openalex_url(record.get("openalex_url"))
    doi = normalized_doi(record.get("doi"))
    paper_id = clean(record.get("paper_id")).casefold()
    title_key = title_year_key(record)
    if openalex_url:
        keys.append(f"openalex:{openalex_url}")
    if doi:
        keys.append(f"doi:{doi}")
    if paper_id:
        keys.append(f"paper_id:{paper_id}")
        if paper_id.startswith("openalex:"):
            work_id = paper_id.split(":", 1)[1]
            if work_id:
                keys.append(f"openalex:https://openalex.org/{work_id}")
        elif paper_id.startswith("https://openalex.org/"):
            keys.append(f"openalex:{paper_id.rstrip('/')}")
    if title_key:
        keys.append(f"title_year:{title_key}")
    return list(dict.fromkeys(keys))


def display_id(record: Mapping[str, Any]) -> str:
    existing_id = clean(record.get("display_id") or record.get("id"))
    if existing_id:
        return existing_id
    openalex_url = clean(record.get("openalex_url")).rstrip("/")
    if openalex_url:
        return f"openalex:{openalex_url.rsplit('/', 1)[-1]}"
    doi = normalized_doi(record.get("doi"))
    if doi:
        return f"doi:{doi}"
    paper_id = clean(record.get("paper_id"))
    if paper_id:
        return paper_id
    key = title_year_key(record) or clean(record.get("title")).casefold()
    digest = hashlib.sha256(key.encode("utf-8")).hexdigest()[:16]
    return f"title:{digest}"


def parse_boolean(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, int):
        return value == 1
    return clean(value).casefold() in TRUE_VALUES


def parse_year(value: Any) -> Any:
    text = clean(value)
    if re.fullmatch(r"[+-]?\d+", text):
        return int(text)
    return text


def parse_people(value: Any) -> List[str]:
    if isinstance(value, list):
        return [clean(item) for item in value if clean(item)]
    text = clean(value)
    if not text:
        return []
    if text.startswith("["):
        try:
            parsed = json.loads(text)
        except json.JSONDecodeError:
            parsed = None
        if isinstance(parsed, list):
            return [clean(item) for item in parsed if clean(item)]
    separator = ";" if ";" in text else "|" if "|" in text else None
    if separator:
        return [clean(item) for item in text.split(separator) if clean(item)]
    return [text]


def read_json_records(path: Path) -> List[Dict[str, Any]]:
    try:
        with path.open("r", encoding="utf-8") as handle:
            payload = json.load(handle)
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise AdminDataError(f"could not read {path}: {error}") from error
    records = payload.get("records") if isinstance(payload, dict) else payload
    if not isinstance(records, list) or not all(
        isinstance(record, dict) for record in records
    ):
        raise AdminDataError(f"{path} does not contain a valid records array")
    return [dict(record) for record in records]


def read_csv_rows(path: Path) -> List[Dict[str, str]]:
    try:
        with path.open("r", encoding="utf-8-sig", newline="") as handle:
            return [dict(row) for row in csv.DictReader(handle)]
    except (OSError, UnicodeError, csv.Error) as error:
        raise AdminDataError(f"could not read {path}: {error}") from error


def resolve_editable_institution_id(
    requested_id: Any,
    institutions: Sequence[Mapping[str, Any]],
    aliases: Sequence[Mapping[str, Any]],
    audit_rows: Sequence[Mapping[str, Any]],
) -> str:
    """Resolve an active, confirmed-alias, or merged legacy ID for editing."""
    identifier = clean(requested_id)
    entities = {
        clean(row.get("institution_id")): row
        for row in institutions
        if clean(row.get("institution_id"))
    }
    alias_targets = {
        clean(row.get("alias_id")): clean(row.get("institution_id"))
        for row in aliases
        if clean(row.get("review_status")) == "confirmed"
        and clean(row.get("alias_id"))
        and clean(row.get("institution_id"))
    }
    redirects = {
        clean(row.get("previous_institution_id")): clean(row.get("institution_id"))
        for row in audit_rows
        if clean(row.get("action")) == "merge"
        and clean(row.get("previous_institution_id"))
        and clean(row.get("institution_id"))
    }
    current = alias_targets.get(identifier, identifier)
    visited = set()
    while current in redirects and current not in visited:
        visited.add(current)
        current = redirects[current]
    entity = entities.get(current)
    if not entity or clean(entity.get("institution_status")) != "active":
        raise CuratedInstitutionError(
            "institution_id must resolve to exactly one active canonical institution"
        )
    return current


def institution_hierarchy_details(
    institutions: Sequence[Mapping[str, Any]], institution_id: Any
) -> Dict[str, Any]:
    """Return readable active parent and transitive descendants for admin UI."""
    identifier = clean(institution_id)
    active = {
        clean(row.get("institution_id")): row
        for row in institutions
        if clean(row.get("institution_status")) == "active"
        and clean(row.get("institution_id"))
    }
    current = active.get(identifier, {})
    parent_id = clean(current.get("parent_institution_id"))
    parent = active.get(parent_id)
    children: DefaultDict[str, List[str]] = defaultdict(list)
    for child_id, row in active.items():
        candidate_parent = clean(row.get("parent_institution_id"))
        if candidate_parent in active:
            children[candidate_parent].append(child_id)
    descendants = []
    pending = list(children.get(identifier, ()))
    seen = set()
    while pending:
        child_id = pending.pop()
        if child_id in seen:
            continue
        seen.add(child_id)
        descendants.append(active[child_id])
        pending.extend(children.get(child_id, ()))
    descendants.sort(key=lambda row: (
        clean(row.get("canonical_name")).casefold(),
        clean(row.get("institution_id")),
    ))
    return {
        "parent": dict(parent) if parent else None,
        "descendants": [dict(row) for row in descendants],
    }


_institution_registry_payload_cache: Dict[Tuple[Any, ...], Dict[str, Any]] = {}


def _file_signature(path: Path) -> Tuple[str, int, int]:
    stat = path.stat()
    return str(path.resolve()), stat.st_mtime_ns, stat.st_size


def institution_registry_payload(
    *, institutions_path: Path, aliases_path: Path, mappings_path: Path,
    locations_path: Path, public_map_path: Path,
) -> Dict[str, Any]:
    """Build and cache the registry view; atomic replaces invalidate by stat."""
    signature = tuple(
        _file_signature(path) for path in (
            institutions_path, aliases_path, mappings_path,
            locations_path, public_map_path,
        )
    )
    cached = _institution_registry_payload_cache.get(signature)
    if cached is not None:
        return cached
    institutions = load_institutions(institutions_path)
    aliases = load_institution_aliases(aliases_path)
    mappings = load_mappings(mappings_path)
    public_markers = read_json_records(public_map_path)
    locations = load_confirmed_locations(locations_path)
    aliases_by_id: DefaultDict[str, List[str]] = defaultdict(list)
    for alias in aliases:
        if clean(alias.get("review_status")) == "confirmed":
            aliases_by_id[clean(alias.get("institution_id"))].append(
                clean(alias.get("alias_name"))
            )
    locations_by_id: DefaultDict[str, List[Mapping[str, Any]]] = defaultdict(list)
    for location in locations:
        locations_by_id[clean(location.get("institution_id"))].append(location)
    usage_by_id: DefaultDict[str, Dict[str, Any]] = defaultdict(
        lambda: {"paper_ids": set(), "author_mappings": 0, "authors": set(), "markers": 0}
    )
    for mapping in mappings:
        if clean(mapping.get("mapping_status")) not in {"active", "needs_review"}:
            continue
        usage = usage_by_id[clean(mapping.get("institution_id"))]
        usage["paper_ids"].add(clean(mapping.get("paper_id")) or clean(mapping.get("title")))
        usage["author_mappings"] += 1
        usage["authors"].update(
            value.strip() for value in clean(mapping.get("institution_authors")).split(";")
            if value.strip()
        )
    for marker in public_markers:
        usage_by_id[clean(marker.get("institution_id"))]["markers"] += 1
    records = []
    for institution in institutions:
        identifier = clean(institution.get("institution_id"))
        alias_names = aliases_by_id.get(identifier, [])
        resolved_type, type_rule, type_evidence = classify_institution_type(
            institution.get("canonical_name"), alias_names,
            institution.get("institution_type"),
        )
        usage = usage_by_id[identifier]
        records.append({
            **institution,
            "institution_type": resolved_type,
            "institution_type_rule": type_rule,
            "institution_type_evidence": type_evidence,
            **institution_hierarchy_details(institutions, identifier),
            "aliases": list(alias_names),
            "location": (locations_by_id.get(identifier) or [None])[0],
            "locations": list(locations_by_id.get(identifier, [])),
            "usage": {
                "papers": len(usage["paper_ids"]),
                "author_mappings": usage["author_mappings"],
                "markers": usage["markers"] if public_markers else usage["author_mappings"],
                "authors": sorted(usage["authors"]),
            },
        })
    payload = {"records": records}
    _institution_registry_payload_cache.clear()
    _institution_registry_payload_cache[signature] = payload
    return payload


def load_author_mapping_coverage(
    path: Path = AUTHOR_MAPPING_REPORT_PATH,
    *,
    unresolved_only: bool = False,
    current_state: bool = False,
    curated_papers_path: Path = CURATED_PAPERS_PATH,
    mappings_path: Path = CURATED_MAPPINGS_PATH,
    exclusions_path: Path = CURATED_EXCLUSIONS_PATH,
) -> Dict[str, Any]:
    """Load coverage, optionally recalculating from authoritative curated state."""
    if not path.exists() and not current_state:
        raise AdminDataError(
            "Author mapping coverage report is missing. Run the refresh pipeline "
            "to generate data/manual/missing_author_mappings_report.csv."
        )
    rows: List[Mapping[str, Any]] = read_csv_rows(path) if path.exists() else []
    if current_state:
        try:
            from .report_missing_author_mappings import build_report_rows
        except ImportError:  # pragma: no cover - direct script execution
            from report_missing_author_mappings import build_report_rows
        key_papers_path = REPOSITORY_ROOT / "data" / "manual" / "key_papers.csv"
        rows = build_report_rows(
            read_json_records(PUBLIC_PAPERS_PATH),
            read_json_records(PUBLIC_MAP_PATH),
            read_csv_rows(curated_papers_path),
            read_csv_rows(mappings_path),
            read_csv_rows(key_papers_path) if key_papers_path.exists() else [],
            read_csv_rows(exclusions_path),
        )
    required_fields = {
        "priority_rank",
        "mapping_status",
        "priority",
        "triage_status",
        "suggested_action",
        "public_impact",
        "current_mapping_state",
        "known_canonical_institutions",
        "existing_mapping_authors",
        "suggested_author_matches",
        "raw_affiliation_evidence",
        "title",
        "year",
        "is_key_paper",
        "missing_authors",
        "missing_author_names",
        "marker_count",
    }
    if rows:
        missing_fields = required_fields - set(rows[0])
        if missing_fields:
            raise AdminDataError(
                "Author mapping coverage report is missing required columns: "
                + ", ".join(sorted(missing_fields))
            )

    records: List[Dict[str, Any]] = []
    for index, row in enumerate(rows, start=2):
        try:
            priority_rank = int(clean(row.get("priority_rank")))
            missing_authors = int(clean(row.get("missing_authors")) or 0)
            marker_count = int(clean(row.get("marker_count")) or 0)
        except ValueError as error:
            raise AdminDataError(
                f"Author mapping coverage report has invalid numeric data on row {index}."
            ) from error
        status = clean(row.get("mapping_status")).casefold()
        if status not in {"complete", "partial", "zero"}:
            raise AdminDataError(
                f"Author mapping coverage report has invalid status on row {index}."
            )
        record: Dict[str, Any] = dict(row)
        record.update(
            {
                "priority_rank": priority_rank,
                "missing_authors": missing_authors,
                "marker_count": marker_count,
                "is_key_paper": clean(row.get("is_key_paper")).casefold()
                in TRUE_VALUES,
                "is_curated_paper": clean(row.get("is_curated_paper")).casefold()
                in TRUE_VALUES,
                "mapping_status": status,
            }
        )
        for field in ("total_authors", "mapped_authors", "non_institutional_authors"):
            try:
                record[field] = int(clean(row.get(field)) or 0)
            except ValueError as error:
                raise AdminDataError(
                    f"Author mapping coverage report has invalid numeric data on row {index}."
                ) from error
        records.append(record)

    records.sort(key=lambda row: row["priority_rank"])
    counts = {
        status: sum(row["mapping_status"] == status for row in records)
        for status in ("complete", "partial", "zero")
    }
    total = len(records)
    complete = counts["complete"]
    summary = {
        "total_public_papers": total,
        "complete_mappings": complete,
        "partial_mappings": counts["partial"],
        "zero_mappings": counts["zero"],
        "total_missing_author_links": sum(
            row["missing_authors"] for row in records
        ),
        "mapped_authors": sum(row["mapped_authors"] for row in records),
        "non_institutional_authors": sum(row["non_institutional_authors"] for row in records),
        "mapping_coverage_percentage": round(
            (complete / total * 100) if total else 0.0, 1
        ),
        "map_markers_reconciled": sum(row["marker_count"] for row in records),
    }
    all_records = records
    hidden_complete = sum(row["mapping_status"] == "complete" for row in all_records)
    if unresolved_only:
        records = [row for row in all_records if row["mapping_status"] != "complete"]
    return {
        "available": True,
        "summary": summary,
        "records": records,
        "total_unresolved": len(records),
        "hidden_resolved": hidden_complete if unresolved_only else 0,
        "suppression_reasons": (
            {"resolved_by_active_curated_mapping": hidden_complete}
            if unresolved_only and hidden_complete
            else {}
        ),
        "report_url": "/docs/missing_author_mappings_report.md",
        "source": "data/manual/missing_author_mappings_report.csv",
    }


def generate_author_mapping_report() -> Dict[str, Any]:
    """Run the whitelisted local report-only workflow."""
    return run_workflow("author_mapping_report")


def ensure_author_mapping_report(
    path: Path = AUTHOR_MAPPING_REPORT_PATH,
    generator: Callable[[], Mapping[str, Any]] = generate_author_mapping_report,
    companion_path: Path | None = None,
) -> Dict[str, Any]:
    """Generate the report once when the Admin starts without one."""
    if path.exists() and (
        companion_path is None or companion_path.exists()
    ):
        return {
            "success": True,
            "generated": False,
            "message": "Report already exists.",
        }
    result = dict(generator())
    outputs_exist = path.exists() and (
        companion_path is None or companion_path.exists()
    )
    success = bool(result.get("success")) and outputs_exist
    return {
        **result,
        "success": success,
        "generated": success,
        "message": (
            "Author mapping report generated."
            if success
            else "Author mapping report could not be generated."
        ),
    }


def unavailable_author_mapping_coverage(
    message: str = "Author mapping report has not been generated.",
) -> Dict[str, Any]:
    return {
        "available": False,
        "message": message,
        "summary": {},
        "records": [],
        "report_url": "/docs/missing_author_mappings_report.md",
        "source": "data/manual/missing_author_mappings_report.csv",
    }


def curated_paper_record(row: Mapping[str, str]) -> Dict[str, Any]:
    record: Dict[str, Any] = normalize_book_record(row)
    record.update(taxonomy_from_record(dict(row)))
    record["year"] = parse_year(row.get("year"))
    record["publication_year"] = record["year"]
    record["authors"] = parse_people(row.get("authors"))
    record["coverage_status"] = clean(row.get("scope_status")) or "curated_only"
    record["has_map_location"] = False
    record["map_record_count"] = 0
    record["missing_affiliation"] = True
    record["missing_coordinates"] = False
    record["record_source"] = "curated_only"
    return record


def exclusion_only_paper_record(row: Mapping[str, str]) -> Dict[str, Any]:
    record: Dict[str, Any] = dict(row)
    record["year"] = parse_year(row.get("year"))
    record["publication_year"] = record["year"]
    record["authors"] = []
    record["coverage_status"] = "excluded"
    record["has_map_location"] = False
    record["map_record_count"] = 0
    record["missing_affiliation"] = False
    record["missing_coordinates"] = False
    record["notes"] = clean(row.get("review_note"))
    record["record_source"] = "exclusion_only"
    return record


def marker_for_api(record: Mapping[str, Any]) -> Dict[str, Any]:
    return {
        "id": clean(record.get("id")),
        "mapping_id": clean(record.get("mapping_id")),
        "institution": clean(record.get("institution")),
        "institution_id": clean(record.get("institution_id")),
        "mapping_status": clean(record.get("mapping_status")),
        "institution_identity_status": clean(
            record.get("institution_identity_status")
        ),
        "institution_location_status": clean(
            record.get("institution_location_status")
        ),
        "institution_authors": record.get("institution_authors") or [],
        "city": clean(record.get("city")),
        "country_code": clean(record.get("country_code")),
        "latitude": record.get("latitude"),
        "longitude": record.get("longitude"),
        "lat": record.get("latitude"),
        "lon": record.get("longitude"),
        "resolution_method": clean(record.get("resolution_method")),
        "resolution_confidence": clean(record.get("resolution_confidence")),
        "needs_review": parse_boolean(record.get("needs_review")),
    }


def index_by_identity(
    records: Iterable[Mapping[str, Any]],
) -> DefaultDict[str, List[Mapping[str, Any]]]:
    index: DefaultDict[str, List[Mapping[str, Any]]] = defaultdict(list)
    for record in records:
        for key in identity_keys(record):
            index[key].append(record)
    return index


def matching_records(
    record: Mapping[str, Any],
    index: Mapping[str, Sequence[Mapping[str, Any]]],
) -> List[Mapping[str, Any]]:
    matches: List[Mapping[str, Any]] = []
    seen: set[int] = set()
    for key in identity_keys(record):
        for candidate in index.get(key, []):
            candidate_identity = id(candidate)
            if candidate_identity not in seen:
                seen.add(candidate_identity)
                matches.append(candidate)
    return matches


def strongest_matching_records(
    record: Mapping[str, Any],
    index: Mapping[str, Sequence[Mapping[str, Any]]],
) -> List[Mapping[str, Any]]:
    """Use title/year only when the paper has no stronger identifier."""
    keys = identity_keys(record)
    strong_keys = [key for key in keys if not key.startswith("title_year:")]
    candidate_keys = strong_keys or keys
    for key in candidate_keys:
        matches = index.get(key, [])
        if matches:
            return list(matches)
    return []


def merge_curated_fields(
    public_record: Dict[str, Any], curated_record: Mapping[str, Any]
) -> None:
    for field in (
        "title",
        "year",
        "authors",
        "venue",
        "venue_id",
        "venue_name",
        "venue_acronym",
        "venue_type",
        "venue_track",
        "raw_venue",
        "venue_aliases",
        "venue_label",
        "doi",
        "arxiv_id",
        "openalex_url",
        "paper_url",
        "publication_type",
        "abstract",
        "tasks",
        "image_scopes",
        "research_types",
        "scope_status",
        "source_database",
        "metadata_source",
        "curation_status",
        "review_status",
        "notes",
        "curation_note",
        "review_note",
        "is_active",
        "paper_status",
    ):
        if field in curated_record:
            public_record[field] = curated_record[field]
    public_record["publication_year"] = public_record.get("year")
    normalized = normalize_book_record(public_record)
    public_record.clear()
    public_record.update(normalized)


def load_admin_data(
    exclusions_path: Path = CURATED_EXCLUSIONS_PATH,
    curated_papers_path: Path = CURATED_PAPERS_PATH,
    curated_mappings_path: Path = CURATED_MAPPINGS_PATH,
    canonical_candidate_map_path: Path = CANONICAL_CANDIDATE_MAP_PATH,
    *,
    apply_venue_audit: bool = True,
    venue_aliases_path: Path = DEFAULT_VENUE_ALIASES_PATH,
    venue_decisions_path: Path = DEFAULT_REVIEW_DECISIONS_PATH,
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    public_papers = read_json_records(PUBLIC_PAPERS_PATH)
    map_records = read_json_records(PUBLIC_MAP_PATH)
    curated_rows = read_csv_rows(curated_papers_path)
    for record in (*public_papers, *map_records, *curated_rows):
        record.update(taxonomy_from_record(record))
        if "curation_status" in record:
            try:
                record["curation_status"] = normalize_curation_status(
                    record.get("curation_status")
                )
            except ValueError as error:
                raise AdminDataError(str(error)) from error
    exclusion_rows = read_csv_rows(exclusions_path)
    curated_mapping_rows = read_csv_rows(curated_mappings_path)
    canonical_candidate_maps = (
        read_json_records(canonical_candidate_map_path)
        if canonical_candidate_map_path.exists()
        else []
    )

    papers: List[Dict[str, Any]] = []
    paper_identity_index: DefaultDict[str, List[Mapping[str, Any]]] = defaultdict(list)
    for source_record in public_papers:
        record = normalize_book_record(source_record)
        record["record_source"] = "public_preview"
        record["is_in_curated_papers"] = False
        record["curated_record"] = None
        if strongest_matching_records(record, paper_identity_index):
            continue
        papers.append(record)
        for key in identity_keys(record):
            paper_identity_index[key].append(record)

    for curated_row in curated_rows:
        curated_record = curated_paper_record(curated_row)
        match = next(iter(strongest_matching_records(
            curated_record, paper_identity_index
        )), None)
        if match is None:
            match = curated_record
            match["is_in_curated_papers"] = True
            match["curated_record"] = dict(curated_row)
            papers.append(match)
            for key in identity_keys(match):
                paper_identity_index[key].append(match)
        else:
            match["is_in_curated_papers"] = True
            match["curated_record"] = dict(curated_row)
            previous_track = match.get("venue_track", "")
            previous_venue = match.get("venue_id")
            merge_curated_fields(match, curated_record)
            if not curated_row.get("venue_track") and previous_venue == match.get("venue_id") and previous_track:
                # A blank manual field is not confirmation to discard an
                # existing paper track, especially a disputed standalone one.
                match["venue_track"] = previous_track
            for key in identity_keys(match):
                if not any(item is match for item in paper_identity_index[key]):
                    paper_identity_index[key].append(match)

    # Keep durable exclusions visible after they disappear from public exports,
    # so maintainers can inspect or restore them later.
    for exclusion_row in exclusion_rows:
        exclusion_record = exclusion_only_paper_record(exclusion_row)
        match = next(iter(strongest_matching_records(
            exclusion_record, paper_identity_index
        )), None)
        if match is not None:
            continue
        papers.append(exclusion_record)
        for key in identity_keys(exclusion_record):
            paper_identity_index[key].append(exclusion_record)

    marker_index = index_by_identity(map_records)
    exclusion_index = index_by_identity(exclusion_rows)
    canonical_mapping_index = index_by_identity(curated_mapping_rows)
    canonical_candidate_map_index = index_by_identity(canonical_candidate_maps)
    merges = active_confirmed_merges(read_paper_version_merges())
    for paper in papers:
        # The editor, summaries, and curation filter share this normalized value.
        paper["curation_status"] = normalize_curation_status(paper.get("curation_status"))
        public_markers = [
            marker_for_api(record)
            for record in strongest_matching_records(paper, marker_index)
        ]
        exclusions = strongest_matching_records(paper, exclusion_index)
        active_exclusion = any(
            parse_boolean(exclusion.get("is_active")) for exclusion in exclusions
        )
        canonical_mappings = [
            mapping
            for mapping in strongest_matching_records(
                paper, canonical_mapping_index
            )
            if clean(mapping.get("mapping_status")).casefold() == "active"
            or (
                clean(mapping.get("mapping_status")).casefold() == "needs_review"
                and paper.get("curation_status") == "needs_review"
                and clean(mapping.get("raw_affiliation"))
                and clean(mapping.get("provenance_source"))
            )
        ]
        canonical_candidate_markers = strongest_matching_records(
            paper, canonical_candidate_map_index
        )
        # An active exclusion is authoritative for current public state even
        # before the next publish removes stale JSON. Retain explicit stale
        # counts so Admin can explain what Publish Changes still must clean.
        markers = [] if active_exclusion else public_markers
        aggregated_institutions = parse_people(
            paper.get("aggregated_institutions")
        )
        institutions = sorted(
            {
                institution
                for institution in (
                    aggregated_institutions
                    + [
                        clean(marker.get("institution"))
                        for marker in markers
                    ]
                )
                if institution
            },
            key=str.casefold,
        )
        paper["display_id"] = display_id(paper)
        paper["normalized_title_year_key"] = title_year_key(paper)
        paper["marker_records"] = markers
        paper["institutions"] = institutions
        paper["has_map_location"] = bool(markers) or (
            not active_exclusion
            and parse_boolean(paper.get("has_map_location"))
        )
        paper["map_record_count"] = len(markers)
        paper["is_currently_published"] = (
            paper.get("record_source") == "public_preview"
            and not active_exclusion
        )
        paper["stale_public_paper_record"] = (
            paper.get("record_source") == "public_preview"
            and active_exclusion
        )
        paper["stale_public_map_record_count"] = (
            len(public_markers) if active_exclusion else 0
        )
        canonical_institutions = {
            clean(record.get("institution")).casefold()
            or clean(record.get("institution_id")).casefold()
            for record in (*canonical_mappings, *canonical_candidate_markers)
            if clean(record.get("institution")) or clean(record.get("institution_id"))
        }
        paper["canonical_mapping_count"] = len(canonical_institutions)
        paper["source_backed_preliminary_mapping_count"] = sum(
            clean(record.get("mapping_status")).casefold() == "needs_review"
            for record in canonical_mappings
        )
        public_marker_mapping_ids = {
            clean(record.get("mapping_id")) for record in markers
            if clean(record.get("mapping_id"))
        }
        paper["map_eligible_preliminary_mapping_count"] = sum(
            clean(record.get("mapping_status")).casefold() == "needs_review"
            and clean(record.get("mapping_id")) in public_marker_mapping_ids
            for record in canonical_mappings
        )
        paper["canonical_map_record_count"] = len(canonical_candidate_markers)
        paper["canonical_has_map_location"] = any(
            record.get("latitude") not in (None, "")
            and record.get("longitude") not in (None, "")
            for record in canonical_candidate_markers
        )
        paper["has_canonical_mapping_data"] = bool(
            canonical_mappings or canonical_candidate_markers
        )
        paper["is_in_curated_exclusions"] = bool(exclusions)
        paper["has_active_exclusion"] = active_exclusion
        # Corpus lifecycle is separate from metadata/marker review completion.
        paper["is_active_corpus"] = not (
            active_exclusion
            or paper.get("record_source") == "exclusion_only"
            or str(paper.get("is_active", "")).strip().casefold() in {"false", "0", "no"}
            or any(clean(paper.get(field)).casefold() in {
                "excluded", "inactive", "superseded", "merged", "archived", "out_of_scope",
            } for field in ("paper_status", "scope_status"))
            or any(record_matches_merge_side(paper, merge, "duplicate") for merge in merges)
        )
        if active_exclusion:
            paper["coverage_status"] = "excluded"
            paper["missing_affiliation"] = False
            paper["missing_coordinates"] = False
        paper["exclusion_reasons"] = sorted(
            {
                clean(exclusion.get("reason"))
                for exclusion in exclusions
                if clean(exclusion.get("reason"))
            }
        )

    if apply_venue_audit:
        try:
            from .venue_audit import VenueAudit
        except ImportError:
            from venue_audit import VenueAudit
        audit = VenueAudit(read_venue_aliases(venue_aliases_path),
                           decisions=read_review_decisions(venue_decisions_path))
        for paper in papers:
            source = dict(paper)
            # Book display normalization clears venue taxonomy. Audit the
            # original curated fields first so a suspect chapter is not hidden
            # from the editor while it remains actionable in the Dashboard.
            if paper.get("publication_type") == "book" and paper.get("curated_record"):
                for field in ("publication_type", "venue", "venue_id", "venue_name", "venue_acronym",
                              "venue_type", "venue_track", "raw_venue"):
                    source[field] = paper["curated_record"].get(field, "")
            _, finding = audit.paper(source)
            effective = normalize_book_record(audit.effective(source))
            paper.clear()
            paper.update(effective)
            paper["venue_review_required"] = finding is not None
            paper["venue_review"] = finding
            if finding:
                paper["venue_review_reason"] = finding["reason"]
    papers.sort(key=lambda paper: clean(paper.get("title")).casefold())
    papers_by_id = {paper["display_id"]: paper for paper in papers}
    if len(papers_by_id) != len(papers):
        raise AdminDataError("paper display IDs are not unique")

    status = {
        "read_only": False,
        "public_site_read_only": True,
        "write_capabilities": [
            "paper_exclusion",
            "paper_restore",
            "paper_create",
            "paper_metadata_update",
            "mapping_create",
            "mapping_update",
            "mapping_exclude",
            "mapping_replace_all",
            "local_validation",
            "local_preview_export",
        ],
        "counts": {
            "total_papers": len(papers),
            "public_preview_papers": len(public_papers),
            "curated_papers": len(curated_rows),
            "map_records": len(map_records),
            "papers_with_map_locations": sum(
                bool(paper.get("has_map_location")) for paper in papers
            ),
            "papers_missing_affiliations": sum(
                parse_boolean(paper.get("missing_affiliation")) for paper in papers
            ),
            "papers_missing_coordinates": sum(
                parse_boolean(paper.get("missing_coordinates")) for paper in papers
            ),
            "active_exclusions": sum(
                parse_boolean(row.get("is_active")) for row in exclusion_rows
            ),
        },
    }
    return papers, {"status": status, "papers_by_id": papers_by_id}


def paper_summary(paper: Mapping[str, Any]) -> Dict[str, Any]:
    fields = (
        "venue_review_required",
        "venue_review_reason",
        "display_id",
        "title",
        "year",
        "publication_year",
        "publication_type",
        "authors",
        "venue",
        "venue_name",
        "venue_id",
        "venue_acronym",
        "venue_type",
        "venue_track",
        "raw_venue",
        "venue_label",
        "doi",
        "openalex_url",
        "paper_url",
        "tasks",
        "image_scopes",
        "research_types",
        "coverage_status",
        "has_map_location",
        "map_record_count",
        "is_currently_published",
        "stale_public_paper_record",
        "stale_public_map_record_count",
        "has_canonical_mapping_data",
        "canonical_mapping_count",
        "canonical_has_map_location",
        "canonical_map_record_count",
        "missing_affiliation",
        "missing_coordinates",
        "source_database",
        "metadata_source",
        "record_source",
        "institutions",
        "normalized_title_year_key",
        "is_in_curated_papers",
        "is_in_curated_exclusions",
        "has_active_exclusion",
        "exclusion_reasons",
        "curation_status",
        "review_status",
        "scope_status",
        "is_active_corpus",
        "notes",
        "curation_note",
        "review_note",
    )
    return {
        **{field: paper.get(field) for field in fields},
        **taxonomy_from_record(dict(paper)),
    }


def admin_taxonomy_record(record: Mapping[str, Any]) -> Dict[str, Any]:
    """Expose taxonomy arrays at the HTTP boundary without changing CSV rows."""
    return {**record, **taxonomy_from_record(dict(record))}


def filtered_curation_papers(papers, status):
    """Filter effective Admin papers, not diagnostics or review decisions."""
    return [paper for paper in papers
            if paper.get("is_active_corpus") and paper.get("curation_status") == status]


def workflow_failure_message(
    result: Mapping[str, Any],
    *,
    fallback: str = "workflow failed",
) -> str:
    for field in ("stderr_tail", "stdout_tail"):
        value = clean(result.get(field))
        if value:
            for line in value.splitlines():
                line = clean(line)
                if line and not line.startswith("$ "):
                    return line
    exit_code = result.get("exit_code")
    if exit_code not in (None, ""):
        return f"{fallback} with exit code {exit_code}"
    return fallback


def api_payload(
    *,
    success: bool = True,
    message: str = "",
    data: Any = None,
    warnings: Sequence[str] = (),
    errors: Sequence[str] = (),
    **details: Any,
) -> Dict[str, Any]:
    return {
        "success": success,
        "ok": success,
        "message": message,
        "data": data,
        "warnings": list(warnings),
        "errors": list(errors),
        **details,
    }


def prepare_mapping_candidates(
    paper: Mapping[str, Any],
    raw_candidates: Any,
    *,
    institution_locations: Sequence[Mapping[str, Any]],
    institution_aliases: Sequence[Mapping[str, Any]],
) -> Tuple[List[Dict[str, str]], List[str]]:
    """Normalize imported affiliation evidence and prefill reviewed canonicals."""
    candidates = raw_candidates if isinstance(raw_candidates, list) else []
    canonical_candidates_by_key: DefaultDict[str, set[Tuple[str, str]]] = defaultdict(set)
    for row in institution_locations:
        key = normalize_institution_name(
            row.get("normalized_institution") or row.get("institution")
        )
        canonical = clean(row.get("institution"))
        if key and canonical:
            canonical_candidates_by_key[key].add((
                clean(row.get("institution_id")),
                canonical,
            ))
    for alias in institution_aliases:
        if clean(alias.get("review_status")) != "confirmed":
            continue
        alias_key = normalize_institution_name(alias.get("alias_name"))
        canonical = clean(alias.get("canonical_institution_name"))
        if alias_key and canonical:
            canonical_candidates_by_key[alias_key].add((
                clean(alias.get("institution_id")),
                canonical,
            ))
    canonical_by_key = {
        key: next(iter(values))[1]
        for key, values in canonical_candidates_by_key.items()
        if len(values) == 1
    }

    normalized: List[Dict[str, str]] = []
    warnings: List[str] = []
    for candidate in candidates:
        if not isinstance(candidate, Mapping):
            continue
        raw_institution = clean(
            candidate.get("institution")
            or candidate.get("raw_institution_name")
        )
        authors_value = candidate.get("institution_authors")
        authors = (
            [clean(value) for value in authors_value if clean(value)]
            if isinstance(authors_value, list)
            else parse_people(authors_value)
        )
        if not raw_institution or not authors:
            warnings.append(
                "Skipped incomplete affiliation evidence without both an "
                "institution and associated author."
            )
            continue
        canonical = canonical_by_key.get(
            normalize_institution_name(raw_institution), ""
        )
        raw_affiliations = candidate.get("raw_affiliations")
        raw_affiliation = (
            " | ".join(
                clean(value) for value in raw_affiliations if clean(value)
            )
            if isinstance(raw_affiliations, list)
            else clean(candidate.get("raw_affiliation"))
        )
        source = clean(
            candidate.get("provenance_source")
            or candidate.get("evidence_source")
            or paper.get("source_database")
            or "manual"
        )
        latitude = candidate.get("latitude")
        if latitude in (None, ""):
            latitude = candidate.get("institution_latitude")
        longitude = candidate.get("longitude")
        if longitude in (None, ""):
            longitude = candidate.get("institution_longitude")
        normalized.append(
            {
                "institution": canonical or raw_institution,
                "institution_authors": "; ".join(authors),
                "author_order": "; ".join(
                    clean(value)
                    for value in candidate.get("author_order", [])
                    if clean(value)
                )
                if isinstance(candidate.get("author_order"), list)
                else clean(candidate.get("author_order")),
                "raw_affiliation": raw_affiliation or raw_institution,
                "openalex_institution_id": clean(
                    candidate.get("openalex_institution_id")
                ),
                "institution_city": clean(
                    candidate.get("city") or candidate.get("institution_city")
                ),
                "institution_country": clean(
                    candidate.get("country")
                    or candidate.get("institution_country")
                ),
                "institution_latitude": clean(latitude),
                "institution_longitude": clean(longitude),
                "provenance_source": source,
                "mapping_status": "active" if canonical else "needs_review",
            }
        )
    grouped: Dict[str, Dict[str, str]] = {}
    for candidate in normalized:
        key = normalize_institution_name(candidate["institution"])
        existing = grouped.get(key)
        if existing is None:
            grouped[key] = candidate
            continue
        existing["institution_authors"] = "; ".join(
            dict.fromkeys(
                parse_people(existing["institution_authors"])
                + parse_people(candidate["institution_authors"])
            )
        )
        for field in ("author_order", "raw_affiliation"):
            values = [
                value
                for value in (
                    clean(existing.get(field)),
                    clean(candidate.get(field)),
                )
                if value
            ]
            existing[field] = " | ".join(dict.fromkeys(values))
    normalized = list(grouped.values())
    if not normalized:
        warnings.append(
            "Missing author–institution mapping: this paper cannot produce "
            "institution markers or author affiliation numbers until reviewed."
        )
    return normalized, warnings


def original_public_record(paper: Mapping[str, Any]) -> Dict[str, Any] | None:
    index = index_by_identity(read_json_records(PUBLIC_PAPERS_PATH))
    matches = strongest_matching_records(paper, index)
    return dict(matches[0]) if matches else None


def queue_location_review(
    draft: Mapping[str, Any],
    *,
    path: Path,
    institutions_path: Path = DEFAULT_INSTITUTIONS_PATH,
    aliases_path: Path = DEFAULT_INSTITUTION_ALIASES_PATH,
) -> Dict[str, str]:
    institution = clean(draft.get("institution"))
    note = clean(draft.get("review_note"))
    if not institution:
        raise AdminDataError("institution is required for location review")
    if not note:
        raise AdminDataError("review note is required")
    entities = [
        row for row in load_institutions(institutions_path)
        if clean(row.get("institution_status")) == "active"
    ]
    entities_by_id = {
        clean(row.get("institution_id")): row for row in entities
    }
    requested_id = clean(draft.get("institution_id"))
    target = entities_by_id.get(requested_id)
    if target is None:
        matching_ids = set(exact_institution_matches(
            institution, entities, load_institution_aliases(aliases_path)
        ))
        if len(matching_ids) > 1:
            raise AdminDataError(
                "institution identity is ambiguous; choose a canonical institution"
            )
        if matching_ids:
            target = entities_by_id[next(iter(matching_ids))]
    if target is None:
        stale = f" ({requested_id})" if requested_id else ""
        raise AdminDataError(
            "institution is not registered in the canonical registry"
            f"{stale}; save the author–institution mapping first"
        )
    canonical_id = clean(target.get("institution_id"))
    canonical_name = clean(target.get("canonical_name"))
    if not canonical_id or not canonical_name:
        raise AdminDataError("canonical institution record is incomplete")
    rows = load_location_reviews(path)
    identity = (
        normalized_title(draft.get("title")),
        record_year(draft),
        canonical_id,
    )
    existing = next(
        (
            row
            for row in rows
            if (
                normalized_title(row.get("title")),
                record_year(row),
                clean(row.get("institution_id")),
            )
            == identity
        ),
        None,
    )
    now = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace(
        "+00:00", "Z"
    )
    row = {
        "institution": institution,
        "canonical_institution_name": canonical_name,
        "institution_id": canonical_id,
        "related_paper_id": clean(
            draft.get("paper_id") or draft.get("id")
        ),
        "title": clean(draft.get("title")),
        "year": record_year(draft),
        "doi": clean(draft.get("doi")),
        "openalex_url": clean(draft.get("openalex_url")),
        "institution_authors": clean(draft.get("institution_authors")),
        "raw_affiliation": clean(draft.get("raw_affiliation")),
        "evidence_source": clean(draft.get("evidence_source")),
        "evidence_url": clean(draft.get("evidence_url")),
        "suggested_city": clean(draft.get("city")),
        "suggested_country": clean(draft.get("country")),
        "review_status": "pending_review",
        "location_status": "needs_location_review",
        "coordinate_status": "missing",
        "created_at": clean((existing or {}).get("created_at")) or now,
        "updated_at": now,
    }
    if existing:
        rows[rows.index(existing)] = row
    else:
        rows.append(row)
    save_location_reviews(rows, path)
    return row


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Serve the local maintainer paper curation browser."
    )
    parser.add_argument(
        "--host",
        default=DEFAULT_HOST,
        help=f"Interface to bind (default: {DEFAULT_HOST}).",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=DEFAULT_PORT,
        help=f"Port to bind (default: {DEFAULT_PORT}).",
    )
    parser.add_argument(
        "--unsafe-bind-all",
        action="store_true",
        help="Permit binding to a non-loopback interface such as 0.0.0.0.",
    )
    parser.add_argument(
        "--paper-exclusions",
        type=Path,
        default=CURATED_EXCLUSIONS_PATH,
        help=(
            "Curated paper exclusion CSV "
            f"(default: {CURATED_EXCLUSIONS_PATH})."
        ),
    )
    parser.add_argument(
        "--curated-papers",
        type=Path,
        default=CURATED_PAPERS_PATH,
        help=(
            "Curated paper CSV "
            f"(default: {CURATED_PAPERS_PATH})."
        ),
    )
    parser.add_argument(
        "--curated-mappings",
        type=Path,
        default=CURATED_MAPPINGS_PATH,
        help=(
            "Curated author–institution mapping CSV "
            f"(default: {CURATED_MAPPINGS_PATH})."
        ),
    )
    parser.add_argument(
        "--location-review",
        type=Path,
        default=LOCATION_REVIEW_PATH,
        help=(
            "Institution location-review CSV "
            f"(default: {LOCATION_REVIEW_PATH})."
        ),
    )
    parser.add_argument(
        "--institution-locations",
        type=Path,
        default=INSTITUTION_LOCATIONS_PATH,
        help=(
            "Confirmed institution-location CSV "
            f"(default: {INSTITUTION_LOCATIONS_PATH})."
        ),
    )
    parser.add_argument(
        "--institution-aliases",
        type=Path,
        default=DEFAULT_INSTITUTION_ALIASES_PATH,
        help=f"Curated institution alias CSV (default: {DEFAULT_INSTITUTION_ALIASES_PATH}).",
    )
    parser.add_argument(
        "--institutions",
        type=Path,
        default=INSTITUTIONS_PATH,
        help=f"Canonical institution entity CSV (default: {INSTITUTIONS_PATH}).",
    )
    parser.add_argument(
        "--institution-audit",
        type=Path,
        default=DEFAULT_AUDIT_PATH,
        help=f"Institution action audit CSV (default: {DEFAULT_AUDIT_PATH}).",
    )
    parser.add_argument(
        "--institution-location-audit",
        type=Path,
        default=DEFAULT_LOCATION_AUDIT_PATH,
        help=(
            "Location-only confirmation audit CSV "
            f"(default: {DEFAULT_LOCATION_AUDIT_PATH})."
        ),
    )
    return parser.parse_args(argv)


def confirm_location_review_or_canonical(
    payload: Mapping[str, Any],
    *,
    institution_locations_path: Path,
    location_review_path: Path,
    institutions_path: Path,
    mappings_path: Path,
    institution_aliases_path: Path,
    institution_audit_path: Path,
    institution_location_audit_path: Path,
) -> Dict[str, Any]:
    """Persist a real queue decision or its canonical derived equivalent."""
    queue_id = clean(payload.get("queue_id"))
    persisted_queue_ids = {
        queue_row_id(row)
        for row in load_location_review_queue(location_review_path)
    }
    if queue_id in persisted_queue_ids:
        return create_or_update_confirmed_location(
            queue_id,
            payload,
            locations_path=institution_locations_path,
            review_path=location_review_path,
            institutions_path=institutions_path,
            mappings_path=mappings_path,
            aliases_path=institution_aliases_path,
            institution_audit_path=institution_audit_path,
        )
    identifier = clean(payload.get("institution_id"))
    had_canonical_location = any(
        clean(row.get("institution_id")) == identifier
        for row in load_confirmed_locations(institution_locations_path)
    )
    location = update_institution_location(
        identifier,
        {
            "institution_id": identifier,
            "city": payload.get("confirmed_city"),
            "region": payload.get("confirmed_region"),
            "country": payload.get("confirmed_country"),
            "country_code": payload.get("confirmed_country_code"),
            "lat": payload.get("confirmed_lat"),
            "lon": payload.get("confirmed_lon"),
            "coordinate_status": "known",
        },
        institutions_path=institutions_path,
        locations_path=institution_locations_path,
        location_reviews_path=location_review_path,
        location_audit_path=institution_location_audit_path,
    )
    return {
        "action": "updated" if had_canonical_location else "created",
        "location": location,
        "canonical_confirmation": True,
    }


def make_handler(
    token: str,
    exclusions_path: Path = CURATED_EXCLUSIONS_PATH,
    curated_papers_path: Path = CURATED_PAPERS_PATH,
    venue_aliases_path: Path = DEFAULT_VENUE_ALIASES_PATH,
    mappings_path: Path = CURATED_MAPPINGS_PATH,
    location_review_path: Path = LOCATION_REVIEW_PATH,
    institution_locations_path: Path = INSTITUTION_LOCATIONS_PATH,
    institution_aliases_path: Path = DEFAULT_INSTITUTION_ALIASES_PATH,
    institutions_path: Path = INSTITUTIONS_PATH,
    institution_audit_path: Path = DEFAULT_AUDIT_PATH,
    institution_location_audit_path: Path = DEFAULT_LOCATION_AUDIT_PATH,
    review_decisions_path: Path = DEFAULT_REVIEW_DECISIONS_PATH,
    author_mapping_report_path: Path = AUTHOR_MAPPING_REPORT_PATH,
    institution_consistency_report_path: Path = INSTITUTION_CONSISTENCY_REPORT_PATH,
    institution_review_queue_path: Path = INSTITUTION_REVIEW_QUEUE_PATH,
    institution_hierarchy_path: Path = INSTITUTION_HIERARCHY_PATH,
    institution_search_relationships_path: Path = INSTITUTION_SEARCH_RELATIONSHIPS_PATH,
    author_mapping_report_generator: Callable[
        [], Mapping[str, Any]
    ] = generate_author_mapping_report,
    autofill_runner: Callable[..., Mapping[str, Any]] = (
        discover_public_map_arxiv_candidates
    ),
    curated_arxiv_links_path: Path = DEFAULT_CURATED_ARXIV_LINKS_PATH,
    metadata_export_runner: Callable[[str], Mapping[str, Any]] = run_workflow,
    public_preview_sync_state_path: Path = DEFAULT_PUBLIC_PREVIEW_SYNC_STATE_PATH,
    public_preview_sync_coordinator: PublicPreviewSyncCoordinator | None = None,
    workflow_runner: Callable[..., Mapping[str, Any]] = run_workflow,
    geocoder: Any = None,
) -> type[BaseHTTPRequestHandler]:
    def review_context():
        return ReviewContext(
            mappings_path=mappings_path, exclusions_path=exclusions_path,
            papers_path=curated_papers_path, institutions_path=institutions_path,
            decisions_path=review_decisions_path,
        )

    def action_snapshot():
        context = review_context()
        papers, admin_data = load_admin_data(exclusions_path, curated_papers_path,
            venue_aliases_path=venue_aliases_path, venue_decisions_path=review_decisions_path)
        locations = location_review_payload(
            review_path=location_review_path, locations_path=institution_locations_path,
            aliases_path=institution_aliases_path, institutions_path=institutions_path,
            mappings=context.rows["mappings"], exclusions=context.rows["exclusions"],
            paper_is_suppressed=context.paper_suppression,
        )
        try:
            coverage = load_author_mapping_coverage(
                author_mapping_report_path, unresolved_only=True,
                current_state=author_mapping_report_path == AUTHOR_MAPPING_REPORT_PATH,
                curated_papers_path=curated_papers_path, mappings_path=mappings_path,
                exclusions_path=exclusions_path,
            )
        except AdminDataError:
            coverage = unavailable_author_mapping_coverage("Report missing")
        queues = build_action_queues(context, location_payload=locations,
                                     author_mapping_coverage=coverage, papers=papers,
                                     venue_aliases=read_venue_aliases(venue_aliases_path))
        admin_data["paper_list"] = [paper_summary(paper) for paper in papers]
        return queues, locations, coverage, admin_data

    institution_geocoder = geocoder or configured_geocoder()
    preview_sync = public_preview_sync_coordinator or PublicPreviewSyncCoordinator(
        public_preview_sync_state_path,
        lambda: metadata_export_runner("export_preview"),
        autostart=False,
    )
    workflow_lock = threading.Lock()
    workflow_status_lock = threading.Lock()
    latest_workflow_status: Dict[str, Any] = {
        "state": "idle",
        "workflow": None,
        "started_at": None,
        "completed_at": None,
        "current_stage": "",
        "current_command": "",
        "elapsed_seconds": 0,
        "result": None,
    }
    workflow_started_monotonic: Dict[str, float | None] = {"value": None}

    class AdminRequestHandler(BaseHTTPRequestHandler):
        server_version = "SyntheticImageResearchMapAdmin/0.1"

        def send_common_headers(self, content_type: str, length: int) -> None:
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(length))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Content-Security-Policy", "default-src 'self'")

        def send_bytes(
            self,
            status: HTTPStatus,
            payload: bytes,
            content_type: str,
        ) -> None:
            self.send_response(status)
            self.send_common_headers(content_type, len(payload))
            self.end_headers()
            self.wfile.write(payload)

        def send_json(self, status: HTTPStatus, payload: Mapping[str, Any]) -> None:
            body = json.dumps(
                payload, ensure_ascii=False, separators=(",", ":")
            ).encode("utf-8")
            self.send_bytes(status, body, "application/json; charset=utf-8")

        def is_authorized(self, query: Mapping[str, Sequence[str]]) -> bool:
            supplied = self.headers.get("X-Admin-Token", "")
            if not supplied:
                supplied = next(iter(query.get("token", [])), "")
            return bool(supplied) and hmac.compare_digest(supplied, token)

        def is_header_authorized(self) -> bool:
            supplied = self.headers.get("X-Admin-Token", "")
            return bool(supplied) and hmac.compare_digest(supplied, token)

        def is_loopback_client(self) -> bool:
            try:
                return ipaddress.ip_address(
                    self.client_address[0]
                ).is_loopback
            except ValueError:
                return False

        def send_method_not_allowed(self, allowed: str) -> None:
            payload = json.dumps(
                {"error": f"method not allowed; use {allowed}"},
                separators=(",", ":"),
            ).encode("utf-8")
            self.send_response(HTTPStatus.METHOD_NOT_ALLOWED)
            self.send_header("Allow", allowed)
            self.send_common_headers(
                "application/json; charset=utf-8", len(payload)
            )
            self.end_headers()
            self.wfile.write(payload)

        def workflow_status_snapshot(self) -> Dict[str, Any]:
            with workflow_status_lock:
                snapshot = dict(latest_workflow_status)
                started = workflow_started_monotonic["value"]
                if snapshot["state"] == "running" and started is not None:
                    snapshot["elapsed_seconds"] = round(
                        time.monotonic() - started, 3
                    )
                return snapshot

        def autofill_status_snapshot(self) -> Dict[str, Any]:
            with ARXIV_AUTOFILL_STATE_LOCK:
                return dict(ARXIV_AUTOFILL_STATE)

        def arxiv_enrichment_payload(self) -> Dict[str, Any]:
            missing = missing_public_map_arxiv_papers(
                links_path=curated_arxiv_links_path,
                exclusions_path=exclusions_path,
            )
            ignored = [
                row for row in read_review_decisions(review_decisions_path)
                if clean(row.get("review_queue")) == "arxiv_enrichment"
                and clean(row.get("action")) == "ignore_arxiv_candidate"
            ]

            def identity(record: Mapping[str, Any]) -> Tuple[str, str, str, str]:
                return (
                    clean(record.get("openalex_url")).casefold(),
                    clean(record.get("doi")).casefold(),
                    clean(record.get("title")).casefold(),
                    clean(record.get("year")),
                )

            ignored_identities = {identity(row) for row in ignored}
            records = [
                row for row in missing if identity(row) not in ignored_identities
            ]
            snapshot = self.autofill_status_snapshot()
            discovered = {
                identity(row): row
                for row in (snapshot.get("result") or {}).get(
                    "candidate_papers", []
                )
            }
            for row in records:
                row["candidates"] = list(
                    discovered.get(identity(row), {}).get("candidates", [])
                )
            return api_payload(data={
                "records": records,
                "summary": {
                    "missing": len(missing),
                    "unresolved": len(records),
                    "ignored": len(ignored_identities),
                    "with_candidates": sum(bool(row["candidates"]) for row in records),
                },
                "discovery": snapshot,
            })

        @staticmethod
        def update_autofill_progress(progress: Mapping[str, Any]) -> None:
            with ARXIV_AUTOFILL_STATE_LOCK:
                ARXIV_AUTOFILL_STATE.update({
                    "total_eligible_papers": int(
                        progress.get("eligible_public_map_papers", 0)
                    ),
                    "papers_requiring_lookup": int(
                        progress.get("papers_requiring_lookup", 0)
                    ),
                    "processed_lookups": int(
                        progress.get("processed_lookups", 0)
                    ),
                    "exact_matches_added": int(
                        progress.get("exact_matches_added", 0)
                    ),
                    "no_matches": int(progress.get("no_match_count", 0)),
                    "ambiguous_matches": int(
                        progress.get("ambiguous_match_count", 0)
                    ),
                    "failed_lookups": int(
                        progress.get("failed_lookup_count", 0)
                    ),
                    "current_paper_title": clean(
                        progress.get("current_paper_title")
                    ),
                })

        @classmethod
        def run_arxiv_autofill_job(cls) -> None:
            try:
                stats = dict(autofill_runner(
                    export=lambda: preview_sync.run_exclusive(
                        lambda: run_workflow("export_preview")
                    ),
                    progress=cls.update_autofill_progress,
                ))
                cls.update_autofill_progress(stats)
                with ARXIV_AUTOFILL_STATE_LOCK:
                    ARXIV_AUTOFILL_STATE.update({
                        "status": "completed",
                        "completion_time": datetime.now(timezone.utc).isoformat(),
                        "current_paper_title": "",
                        "final_error": "",
                        "result": stats,
                    })
            except Exception as error:  # Preserve status for polling clients.
                LOGGER.exception("arXiv autofill job failed")
                with ARXIV_AUTOFILL_STATE_LOCK:
                    ARXIV_AUTOFILL_STATE.update({
                        "status": "failed",
                        "completion_time": datetime.now(timezone.utc).isoformat(),
                        "current_paper_title": "",
                        "final_error": f"{type(error).__name__}: {error}",
                    })
            finally:
                ARXIV_AUTOFILL_LOCK.release()

        def run_admin_workflow(self, workflow_name: str) -> None:
            if not self.is_loopback_client():
                self.send_json(
                    HTTPStatus.FORBIDDEN,
                    {"error": "command workflows are restricted to loopback clients"},
                )
                return
            if not workflow_lock.acquire(blocking=False):
                self.send_json(
                    HTTPStatus.CONFLICT,
                    {
                        "error": "another admin workflow is already running",
                        "status": self.workflow_status_snapshot(),
                    },
                )
                return
            started_at = datetime.now(timezone.utc).isoformat()
            workflow_started_monotonic["value"] = time.monotonic()
            with workflow_status_lock:
                latest_workflow_status.update(
                    {
                        "state": "running",
                        "workflow": workflow_name,
                        "started_at": started_at,
                        "completed_at": None,
                        "current_stage": f"Starting {workflow_name}",
                        "current_command": "",
                        "elapsed_seconds": 0,
                        "result": None,
                    }
                )

            def update_progress(progress: Mapping[str, Any]) -> None:
                with workflow_status_lock:
                    if progress.get("stage"):
                        latest_workflow_status["current_stage"] = clean(
                            progress["stage"]
                        )
                    if progress.get("command"):
                        latest_workflow_status["current_command"] = clean(
                            progress["command"]
                        )
                    latest_workflow_status["elapsed_seconds"] = float(
                        progress.get(
                            "elapsed_seconds",
                            latest_workflow_status["elapsed_seconds"],
                        )
                    )

            response_status = HTTPStatus.OK
            try:
                def run() -> Mapping[str, Any]:
                    return workflow_runner(
                        workflow_name, progress=update_progress
                    )

                result = dict(
                    preview_sync.run_exclusive(run)
                    if workflow_name in {
                        "export_preview", "full_refresh", "publish_changes",
                    }
                    else run()
                )
            except AdminWorkflowError as error:
                response_status = HTTPStatus.BAD_REQUEST
                result = {
                    "success": False,
                    "command": [],
                    "exit_code": 2,
                    "stdout_tail": "",
                    "stderr_tail": str(error),
                    "duration_seconds": 0,
                    "changed_files": [],
                    "failed_stage": "workflow setup",
                    "error_summary": str(error),
                    "failure_kind": "workflow_setup",
                    "timed_out": False,
                }
            except Exception as error:  # Keep workflow state recoverable.
                response_status = HTTPStatus.INTERNAL_SERVER_ERROR
                result = {
                    "success": False,
                    "command": [],
                    "exit_code": 1,
                    "stdout_tail": "",
                    "stderr_tail": (
                        "Unexpected local workflow failure: "
                        f"{type(error).__name__}: {error}"
                    ),
                    "duration_seconds": 0,
                    "changed_files": [],
                    "failed_stage": "workflow execution",
                    "error_summary": f"{type(error).__name__}: {error}",
                    "failure_kind": "unexpected_error",
                    "timed_out": False,
                }
            completed_at = datetime.now(timezone.utc).isoformat()
            started = workflow_started_monotonic["value"]
            elapsed = (
                round(time.monotonic() - started, 3)
                if started is not None
                else result.get("duration_seconds", 0)
            )
            with workflow_status_lock:
                latest_workflow_status.update(
                    {
                        "state": (
                            "succeeded" if result["success"] else "failed"
                        ),
                        "completed_at": completed_at,
                        "current_stage": (
                            "Completed"
                            if result["success"]
                            else clean(result.get("failed_stage")) or "Failed"
                        ),
                        "elapsed_seconds": elapsed,
                        "result": result,
                    }
                )
                workflow_started_monotonic["value"] = None
            workflow_lock.release()
            try:
                self.send_json(response_status, result)
            except (BrokenPipeError, ConnectionResetError):
                LOGGER.warning(
                    "Admin client connection closed after %s finished; "
                    "the completed result remains available from workflow status.",
                    workflow_name,
                )

        def serve_static(self, path: Path, content_type: str) -> None:
            try:
                payload = path.read_bytes()
            except OSError as error:
                self.send_json(
                    HTTPStatus.INTERNAL_SERVER_ERROR,
                    {"error": f"could not read admin asset: {error}"},
                )
                return
            self.send_bytes(HTTPStatus.OK, payload, content_type)

        def read_json_body(self) -> Dict[str, Any]:
            length_text = self.headers.get("Content-Length", "")
            try:
                length = int(length_text)
            except ValueError as error:
                raise AdminDataError("valid Content-Length is required") from error
            if length < 1 or length > MAX_REQUEST_BYTES:
                raise AdminDataError(
                    f"request body must be between 1 and {MAX_REQUEST_BYTES} bytes"
                )
            try:
                payload = json.loads(self.rfile.read(length).decode("utf-8"))
            except (UnicodeError, json.JSONDecodeError) as error:
                raise AdminDataError("request body must be valid JSON") from error
            if not isinstance(payload, dict):
                raise AdminDataError("request body must be a JSON object")
            return payload

        def do_GET(self) -> None:  # noqa: N802 - BaseHTTPRequestHandler API
            request = urlsplit(self.path)
            query = parse_qs(request.query)
            if request.path == "/admin":
                self.send_response(HTTPStatus.TEMPORARY_REDIRECT)
                self.send_header("Location", f"/admin/?{request.query}")
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            if request.path in STATIC_ROUTES:
                path, content_type = STATIC_ROUTES[request.path]
                self.serve_static(path, content_type)
                return
            if not request.path.startswith("/api/"):
                self.send_json(HTTPStatus.NOT_FOUND, {"error": "not found"})
                return
            if not self.is_authorized(query):
                self.send_json(
                    HTTPStatus.UNAUTHORIZED,
                    {"error": "missing or invalid admin token"},
                )
                return
            if request.path in WORKFLOW_ENDPOINTS:
                self.send_method_not_allowed("POST")
                return
            if request.path == "/api/public-preview-sync":
                self.send_json(
                    HTTPStatus.OK,
                    api_payload(data={"public_preview_sync": preview_sync.snapshot()}),
                )
                return
            if request.path == "/api/admin/papers/autofill-arxiv/status":
                if not self.is_header_authorized():
                    self.send_json(
                        HTTPStatus.UNAUTHORIZED,
                        {"error": "X-Admin-Token header is required"},
                    )
                    return
                self.send_json(HTTPStatus.OK, self.autofill_status_snapshot())
                return
            if request.path == "/api/admin/papers/arxiv-enrichment":
                if not self.is_header_authorized() or not self.is_loopback_client():
                    self.send_json(
                        HTTPStatus.FORBIDDEN,
                        {"error": "arXiv enrichment is restricted to authorized loopback clients"},
                    )
                    return
                try:
                    self.send_json(HTTPStatus.OK, self.arxiv_enrichment_payload())
                except (ArxivLookupError, ReviewDecisionError) as error:
                    self.send_json(HTTPStatus.BAD_REQUEST, {"error": str(error)})
                return
            if request.path == "/api/latest-validation-status":
                if not self.is_header_authorized():
                    self.send_json(
                        HTTPStatus.UNAUTHORIZED,
                        {"error": "X-Admin-Token header is required"},
                    )
                    return
                self.send_json(
                    HTTPStatus.OK, self.workflow_status_snapshot()
                )
                return
            if request.path == "/api/git-status":
                if not self.is_header_authorized():
                    self.send_json(
                        HTTPStatus.UNAUTHORIZED,
                        {"error": "X-Admin-Token header is required"},
                    )
                    return
                if not self.is_loopback_client():
                    self.send_json(
                        HTTPStatus.FORBIDDEN,
                        {"error": "git status is restricted to loopback clients"},
                    )
                    return
                self.send_json(HTTPStatus.OK, git_status_result())
                return
            if request.path == "/api/location-review":
                if not self.is_header_authorized():
                    self.send_json(
                        HTTPStatus.UNAUTHORIZED,
                        {"error": "X-Admin-Token header is required"},
                    )
                    return
                if not self.is_loopback_client():
                    self.send_json(
                        HTTPStatus.FORBIDDEN,
                        {
                            "error": (
                                "location review is restricted to loopback clients"
                            )
                        },
                    )
                    return
                try:
                    payload = location_review_payload(
                        review_path=location_review_path,
                        locations_path=institution_locations_path,
                        aliases_path=institution_aliases_path,
                        mappings=load_mappings(mappings_path),
                        exclusions=read_csv_rows(exclusions_path),
                        institutions_path=institutions_path,
                        paper_is_suppressed=review_context().paper_suppression,
                    )
                except CuratedLocationError as error:
                    self.send_json(
                        HTTPStatus.INTERNAL_SERVER_ERROR, {"error": str(error)}
                    )
                    return
                self.send_json(HTTPStatus.OK, payload)
                return
            if request.path in {"/api/institutions", "/api/institution", "/api/institution/impact"}:
                if not self.is_header_authorized() or not self.is_loopback_client():
                    self.send_json(HTTPStatus.FORBIDDEN, {"error": "institution management is restricted to authorized loopback clients"})
                    return
                try:
                    institutions = load_institutions(institutions_path)
                    identifier = clean(parse_qs(request.query).get("institution_id", [""])[0])
                    if request.path == "/api/institution/impact":
                        public_markers = read_json_records(PUBLIC_MAP_PATH)
                        self.send_json(HTTPStatus.OK, institution_impact(identifier, load_mappings(mappings_path), public_markers))
                    elif request.path == "/api/institution":
                        aliases = load_institution_aliases(institution_aliases_path)
                        resolved_identifier = resolve_editable_institution_id(
                            identifier, institutions, aliases,
                            read_csv_rows(institution_audit_path),
                        )
                        matches = [row for row in institutions if clean(row.get("institution_id")) == resolved_identifier]
                        locations = load_confirmed_locations(institution_locations_path)
                        reviews = load_location_reviews(location_review_path)
                        mappings = load_mappings(mappings_path)
                        review_queue = load_institution_review_queue(
                            institution_review_queue_path
                        )
                        institution_locations = [
                            row for row in locations
                            if clean(row.get("institution_id")) == resolved_identifier
                        ]
                        current_location = institution_locations[0] if institution_locations else None
                        confirmed_alias_names = [
                            clean(row.get("alias_name")) for row in aliases
                            if clean(row.get("institution_id")) == resolved_identifier
                            and clean(row.get("review_status")) == "confirmed"
                        ]
                        resolved_type, type_rule, type_evidence = classify_institution_type(
                            matches[0].get("canonical_name"), confirmed_alias_names,
                            matches[0].get("institution_type"),
                        )
                        display_institution = {
                            **matches[0],
                            "institution_type": resolved_type,
                            "institution_type_rule": type_rule,
                            "institution_type_evidence": type_evidence,
                        }
                        self.send_json(HTTPStatus.OK, {"data": {
                            "institution": display_institution,
                            "requested_institution_id": identifier,
                            "editable_institution_id": resolved_identifier,
                            **institution_hierarchy_details(institutions, resolved_identifier),
                            "aliases": [row for row in aliases if clean(row.get("institution_id")) == resolved_identifier],
                            "current_location": current_location,
                            "location": current_location,
                            "locations": institution_locations,
                            "location_reviews": [row for row in reviews if clean(row.get("institution_id")) == resolved_identifier],
                            "review_queue": [row for row in review_queue if clean(row.get("institution_id")) == resolved_identifier],
                            "affiliation_evidence": [
                                {
                                    "raw_affiliation": clean(row.get("raw_affiliation")),
                                    "institution": clean(row.get("institution")),
                                }
                                for row in mappings
                                if clean(row.get("institution_id")) == resolved_identifier
                            ],
                        }})
                    else:
                        self.send_json(HTTPStatus.OK, institution_registry_payload(
                            institutions_path=institutions_path,
                            aliases_path=institution_aliases_path,
                            mappings_path=mappings_path,
                            locations_path=institution_locations_path,
                            public_map_path=PUBLIC_MAP_PATH,
                        ))
                except (CuratedInstitutionError, CuratedLocationError) as error:
                    self.send_json(HTTPStatus.BAD_REQUEST, {"error": str(error)})
                return
            if request.path in AUTHOR_MAPPING_COVERAGE_ENDPOINTS:
                if not self.is_header_authorized():
                    self.send_json(
                        HTTPStatus.UNAUTHORIZED,
                        api_payload(
                            success=False,
                            errors=("X-Admin-Token header is required",),
                        ),
                    )
                    return
                if not self.is_loopback_client():
                    self.send_json(
                        HTTPStatus.FORBIDDEN,
                        api_payload(
                            success=False,
                            errors=("admin report APIs are restricted to loopback clients",),
                        ),
                    )
                    return
                try:
                    report = load_author_mapping_coverage(
                        author_mapping_report_path,
                        unresolved_only=True,
                        current_state=(
                            author_mapping_report_path == AUTHOR_MAPPING_REPORT_PATH
                        ),
                        curated_papers_path=curated_papers_path,
                        mappings_path=mappings_path,
                        exclusions_path=exclusions_path,
                    )
                except AdminDataError as error:
                    self.send_json(
                        HTTPStatus.OK,
                        api_payload(
                            data=unavailable_author_mapping_coverage(
                                (
                                    "Author mapping report has not been generated."
                                    if not author_mapping_report_path.exists()
                                    else str(error)
                                )
                            )
                        ),
                    )
                    return
                self.send_json(HTTPStatus.OK, api_payload(data=report))
                return
            review_get_paths = {endpoint: name for name, endpoint in QUEUE_ENDPOINTS.items()}
            if request.path in {
                "/api/review/institution-consistency",
                "/api/review/institution-cleanup",
            }:
                if not self.is_header_authorized() or not self.is_loopback_client():
                    self.send_json(HTTPStatus.FORBIDDEN, api_payload(success=False, errors=("institution cleanup is restricted to authorized loopback clients",)))
                    return
                try:
                    data = institution_queue_payload(
                        load_institution_review_queue(institution_review_queue_path),
                        load_mappings(mappings_path),
                        load_institutions(institutions_path),
                        load_institution_aliases(institution_aliases_path),
                        read_csv_rows(INSTITUTION_HIERARCHY_PATH),
                        [
                            *read_csv_rows(curated_papers_path),
                            *read_json_records(PUBLIC_PAPERS_PATH),
                        ],
                        read_csv_rows(institution_audit_path),
                        read_json_records(PUBLIC_MAP_PATH),
                    )
                except (InstitutionReviewQueueError, AdminDataError, CuratedLocationError, CuratedInstitutionError) as error:
                    self.send_json(HTTPStatus.BAD_REQUEST, api_payload(success=False, errors=(str(error),)))
                    return
                self.send_json(HTTPStatus.OK, api_payload(data=data))
                return
            if request.path in review_get_paths or request.path in {
                "/api/review/manual-import",
                "/api/dashboard",
                "/api/paper/metadata",
                "/api/venues",
                "/api/admin/papers/autofill-arxiv/status",
            }:
                if not self.is_header_authorized():
                    self.send_json(
                        HTTPStatus.UNAUTHORIZED,
                        api_payload(
                            success=False,
                            errors=("X-Admin-Token header is required",),
                        ),
                    )
                    return
                if not self.is_loopback_client():
                    self.send_json(
                        HTTPStatus.FORBIDDEN,
                        api_payload(
                            success=False,
                            errors=("admin review APIs are restricted to loopback clients",),
                        ),
                    )
                    return
                try:
                    if request.path in review_get_paths:
                        name = review_get_paths[request.path]
                        if name in {"missing_coordinates", "missing_author_mappings", "missing_affiliations", "publication_venues"}:
                            queue = action_snapshot()[0][name]
                        elif name == "manual_import":
                            queue = load_manual_import_queue(context=review_context())
                        else:
                            queue = load_queue(name, context=review_context())
                        self.send_json(HTTPStatus.OK, api_payload(data=queue))
                        return
                    if request.path == "/api/dashboard":
                        queues, location_payload, author_mapping_coverage, admin_data = action_snapshot()
                        counts = admin_data["status"]["counts"]
                        curated_counts = {
                            "total_papers": counts["total_papers"],
                            "curated_papers": counts["curated_papers"],
                            "active_exclusions": counts["active_exclusions"],
                            "papers_missing_affiliations": counts[
                                "papers_missing_affiliations"
                            ],
                            "papers_missing_coordinates": location_payload[
                                "summary"
                            ]["needs_coordinates"],
                            "curated_mappings": len(load_mappings(mappings_path)),
                            "pending_location_reviews": location_payload[
                                "total_unresolved"
                            ],
                            "confirmed_institution_locations": len(
                                read_csv_rows(institution_locations_path)
                            ),
                        }
                        dashboard = dashboard_data(
                            curated_counts=curated_counts,
                            validation_status=self.workflow_status_snapshot(),
                            git_status=git_status_result(),
                            author_mapping_coverage=author_mapping_coverage,
                            queues=queues,
                        )
                        dashboard["location_review"] = location_payload
                        dashboard["papers"] = admin_data["paper_list"]
                        curation_records = filtered_curation_papers(dashboard["papers"], "needs_review")
                        dashboard["papers_needing_curation"] = {
                            "count": len(curation_records), "records": curation_records,
                        }
                        self.send_json(
                            HTTPStatus.OK, api_payload(data=dashboard)
                        )
                        return
                    if request.path == "/api/venues":
                        venue_alias_rows = read_venue_aliases(venue_aliases_path)
                        historical_papers = [
                            *read_csv_rows(curated_papers_path),
                            *read_json_records(PUBLIC_PAPERS_PATH),
                        ]
                        options = canonical_venue_options(
                            venue_alias_rows,
                            historical_papers,
                        )
                        self.send_json(
                            HTTPStatus.OK,
                            api_payload(data={"count": len(options), "records": options}),
                        )
                        return
                    paper_id = next(iter(query.get("id", [])), "")
                    if not paper_id:
                        raise AdminDataError("id query parameter is required")
                    _papers, admin_data = load_admin_data(
                        exclusions_path, curated_papers_path,
                        venue_aliases_path=venue_aliases_path, venue_decisions_path=review_decisions_path,
                    )
                    paper = admin_data["papers_by_id"].get(paper_id)
                    if paper is None:
                        self.send_json(
                            HTTPStatus.NOT_FOUND,
                            api_payload(
                                success=False, errors=("paper not found",)
                            ),
                        )
                        return
                    curated_record = paper.get("curated_record")
                    effective_record = apply_curated_arxiv_metadata(
                        paper, curated_arxiv_links_path
                    )
                    effective_record = admin_taxonomy_record(
                        normalize_book_record(effective_record)
                    )
                    try:
                        from .venue_audit import VenueAudit
                    except ImportError:
                        from venue_audit import VenueAudit
                    resolved_effective, venue_finding = VenueAudit(
                        read_venue_aliases(venue_aliases_path),
                        decisions=read_review_decisions(review_decisions_path)).paper(effective_record)
                    resolved_effective = normalize_book_record(resolved_effective)
                    venue_finding = venue_finding or paper.get("venue_review")
                    if venue_finding is None:
                        effective_record = resolved_effective
                        effective_record["venue_resolution_status"] = "resolved"
                        effective_record["venue_review_required"] = False
                    else:
                        effective_record = dict(effective_record)
                        effective_record["venue_resolution_status"] = resolved_effective.get(
                            "ambiguity_status", "unresolved"
                        )
                        effective_record["venue_review_required"] = True
                    self.send_json(
                        HTTPStatus.OK,
                        api_payload(
                            data={
                                "public_preview_record": original_public_record(
                                    paper
                                ),
                                "curated_record": (
                                    admin_taxonomy_record(curated_record)
                                    if curated_record is not None else None
                                ),
                                "effective_record": admin_taxonomy_record(effective_record),
                                "identity_keys": {
                                    "paper_id": clean(
                                        (curated_record or {}).get("paper_id")
                                        or paper.get("paper_id")
                                        or paper.get("display_id")
                                    ),
                                    "doi": clean(paper.get("doi")),
                                    "openalex_url": clean(
                                        paper.get("openalex_url")
                                    ),
                                    "normalized_title_year": title_year_key(
                                        paper
                                    ),
                                },
                            }
                        ),
                    )
                    return
                except (
                    AdminDataError,
                    AdminReviewQueueError,
                    CuratedLocationError,
                    CuratedMappingError,
                    VenueRegistryError,
                ) as error:
                    self.send_json(
                        HTTPStatus.BAD_REQUEST,
                        api_payload(success=False, errors=(str(error),)),
                    )
                    return
            try:
                papers, data = load_admin_data(
                    exclusions_path,
                    curated_papers_path,
                    venue_aliases_path=venue_aliases_path, venue_decisions_path=review_decisions_path,
                )
            except AdminDataError as error:
                self.send_json(
                    HTTPStatus.INTERNAL_SERVER_ERROR, {"error": str(error)}
                )
                return
            if request.path == "/api/status":
                self.send_json(HTTPStatus.OK, data["status"])
                return
            if request.path == "/api/papers":
                curation_filter = next(iter(query.get("curation_status", [])), "")
                if curation_filter:
                    if curation_filter not in {"needs_review", "confirmed"}:
                        self.send_json(HTTPStatus.BAD_REQUEST, {"error": "unsupported curation_status filter"})
                        return
                    papers = filtered_curation_papers(papers, curation_filter)
                self.send_json(
                    HTTPStatus.OK,
                    {
                        "count": len(papers),
                        "records": [paper_summary(paper) for paper in papers],
                    },
                )
                return
            if request.path == "/api/paper":
                paper_id = next(iter(query.get("id", [])), "")
                if not paper_id:
                    self.send_json(
                        HTTPStatus.BAD_REQUEST,
                        {"error": "id query parameter is required"},
                    )
                    return
                paper = data["papers_by_id"].get(paper_id)
                if paper is None:
                    self.send_json(
                        HTTPStatus.NOT_FOUND, {"error": "paper not found"}
                    )
                    return
                paper_view = admin_taxonomy_record(paper)
                if paper.get("curated_record") is not None:
                    paper_view["curated_record"] = admin_taxonomy_record(
                        paper["curated_record"]
                    )
                self.send_json(HTTPStatus.OK, {"paper": paper_view})
                return
            if request.path == "/api/paper/mappings":
                paper_id = next(iter(query.get("id", [])), "")
                if not paper_id:
                    self.send_json(
                        HTTPStatus.BAD_REQUEST,
                        {"error": "id query parameter is required"},
                    )
                    return
                paper = data["papers_by_id"].get(paper_id)
                if paper is None:
                    self.send_json(
                        HTTPStatus.NOT_FOUND, {"error": "paper not found"}
                    )
                    return
                try:
                    map_records = read_json_records(PUBLIC_MAP_PATH)
                    mapping_rows = mappings_for_paper(
                        paper, load_mappings(mappings_path)
                    )
                    location_rows = location_reviews_for_paper(
                        paper, load_location_reviews(location_review_path)
                    )
                except CuratedMappingError as error:
                    self.send_json(
                        HTTPStatus.INTERNAL_SERVER_ERROR, {"error": str(error)}
                    )
                    return
                for mapping in mapping_rows:
                    mapping["location_status"] = mapping_location_state(
                        mapping,
                        map_records=map_records,
                        location_rows=location_rows,
                    )
                self.send_json(
                    HTTPStatus.OK,
                    {
                        "paper": paper_summary(paper),
                        "public_marker_records": paper.get("marker_records", []),
                        "curated_mappings": mapping_rows,
                        "location_reviews": location_rows,
                        "mapping_diagnostic": {
                            "status": (
                                "available"
                                if any(
                                    clean(row.get("mapping_status"))
                                    in {"active", "needs_review"}
                                    for row in mapping_rows
                                )
                                else "missing_mapping"
                            ),
                            "message": (
                                ""
                                if any(
                                    clean(row.get("mapping_status"))
                                    in {"active", "needs_review"}
                                    for row in mapping_rows
                                )
                                else "No eligible author–institution mapping "
                                "exists; public markers and author affiliation "
                                "numbers are blocked."
                            ),
                        },
                    },
                )
                return
            self.send_json(HTTPStatus.NOT_FOUND, {"error": "not found"})

        def do_POST(self) -> None:  # noqa: N802 - BaseHTTPRequestHandler API
            request = urlsplit(self.path)
            query = parse_qs(request.query)
            if not request.path.startswith("/api/"):
                self.send_json(HTTPStatus.NOT_FOUND, {"error": "not found"})
                return
            if not self.is_authorized(query):
                self.send_json(
                    HTTPStatus.UNAUTHORIZED,
                    {"error": "missing or invalid admin token"},
                )
                return
            if request.path in {
                "/api/latest-validation-status",
                "/api/git-status",
                "/api/location-review",
                "/api/dashboard",
                "/api/review/high-risk-markers",
                "/api/review/marker-blockers",
                "/api/review/key-paper-coverage",
                "/api/review/manual-import",
                *AUTHOR_MAPPING_COVERAGE_ENDPOINTS,
                *QUEUE_ENDPOINTS.values(),
                "/api/paper/metadata",
                "/api/venues",
                "/api/admin/papers/arxiv-enrichment",
                "/api/public-preview-sync",
            }:
                self.send_method_not_allowed("GET")
                return
            if request.path == "/api/public-preview-sync/retry":
                if not self.is_header_authorized() or not self.is_loopback_client():
                    self.send_json(
                        HTTPStatus.FORBIDDEN,
                        api_payload(
                            success=False,
                            errors=(
                                "public-preview synchronization retry is restricted "
                                "to authorized loopback clients",
                            ),
                        ),
                    )
                    return
                self.send_json(
                    HTTPStatus.ACCEPTED,
                    api_payload(
                        message="Public-preview synchronization queued.",
                        data={"public_preview_sync": preview_sync.retry()},
                    ),
                )
                return
            if request.path in WORKFLOW_ENDPOINTS:
                if not self.is_header_authorized():
                    self.send_json(
                        HTTPStatus.UNAUTHORIZED,
                        {"error": "X-Admin-Token header is required"},
                    )
                    return
                if request.path == "/api/publish-changes":
                    try:
                        payload = self.read_json_body()
                    except AdminDataError as error:
                        self.send_json(
                            HTTPStatus.BAD_REQUEST,
                            {"error": str(error)},
                        )
                        return
                    if payload.get("confirmed") is not True:
                        self.send_json(
                            HTTPStatus.BAD_REQUEST,
                            {
                                "error": (
                                    "explicit confirmation is required "
                                    "before publishing"
                                )
                            },
                        )
                        return
                self.run_admin_workflow(WORKFLOW_ENDPOINTS[request.path])
                return
            if request.path == "/api/admin/papers/autofill-arxiv":
                if not self.is_header_authorized():
                    self.send_json(
                        HTTPStatus.UNAUTHORIZED,
                        {"error": "X-Admin-Token header is required"},
                    )
                    return
                if not self.is_loopback_client():
                    self.send_json(
                        HTTPStatus.FORBIDDEN,
                        {
                            "error": (
                                "arXiv auto-fill is restricted to "
                                "loopback clients"
                            )
                        },
                    )
                    return
                if not ARXIV_AUTOFILL_LOCK.acquire(blocking=False):
                    self.send_json(
                        HTTPStatus.CONFLICT,
                        {"error": "arXiv auto-fill is already running"},
                    )
                    return
                try:
                    with ARXIV_AUTOFILL_STATE_LOCK:
                        ARXIV_AUTOFILL_STATE.update({
                            "status": "running",
                            "total_eligible_papers": 0,
                            "papers_requiring_lookup": 0,
                            "processed_lookups": 0,
                            "exact_matches_added": 0,
                            "no_matches": 0,
                            "ambiguous_matches": 0,
                            "failed_lookups": 0,
                            "current_paper_title": "",
                            "start_time": datetime.now(timezone.utc).isoformat(),
                            "completion_time": None,
                            "final_error": "",
                            "result": None,
                        })
                    worker = threading.Thread(
                        target=self.run_arxiv_autofill_job,
                        name="arxiv-autofill",
                        daemon=True,
                    )
                    worker.start()
                    self.send_json(
                        HTTPStatus.ACCEPTED,
                        api_payload(
                            message="arXiv ID auto-fill started.",
                            data=self.autofill_status_snapshot(),
                        ),
                    )
                except Exception as error:
                    ARXIV_AUTOFILL_LOCK.release()
                    with ARXIV_AUTOFILL_STATE_LOCK:
                        ARXIV_AUTOFILL_STATE.update({
                            "status": "failed",
                            "completion_time": datetime.now(timezone.utc).isoformat(),
                            "final_error": f"{type(error).__name__}: {error}",
                        })
                    self.send_json(
                        HTTPStatus.INTERNAL_SERVER_ERROR,
                        api_payload(success=False, errors=(str(error),)),
                    )
                return
            if request.path == "/api/admin/papers/arxiv-enrichment/action":
                if not self.is_header_authorized() or not self.is_loopback_client():
                    self.send_json(
                        HTTPStatus.FORBIDDEN,
                        {"error": "arXiv enrichment writes are restricted to authorized loopback clients"},
                    )
                    return
                try:
                    payload = self.read_json_body()
                    action = clean(payload.get("action"))
                    if payload.get("confirmed") is not True:
                        raise AdminDataError(
                            "explicit confirmation is required before saving an arXiv decision"
                        )
                    paper = {
                        field: clean(payload.get(field))
                        for field in ("title", "year", "doi", "openalex_url")
                    }
                    if not paper["title"] and not paper["doi"] and not paper["openalex_url"]:
                        raise AdminDataError("paper identity is required")
                    if action == "accept":
                        arxiv_id = normalize_arxiv_id(payload.get("arxiv_id"))
                        if not arxiv_id:
                            raise AdminDataError("a valid candidate arXiv ID is required")
                        set_curated_arxiv_override(
                            paper,
                            arxiv_id,
                            curated_arxiv_links_path,
                            match_record=paper,
                        )
                        result = {"action": "accepted", "arxiv_id": arxiv_id}
                        message = "Confirmed arXiv link saved to paper_arxiv_links.csv."
                    elif action == "ignore":
                        decision = upsert_review_decision({
                            **paper,
                            "review_queue": "arxiv_enrichment",
                            "target_type": "paper",
                            "action": "ignore_arxiv_candidate",
                            "review_note": clean(payload.get("review_note"))
                            or (
                                "Ignored arXiv candidate "
                                + clean(payload.get("arxiv_id"))
                                + " after maintainer review."
                            ),
                        }, path=review_decisions_path)
                        result = {"action": "ignored", "decision": decision}
                        message = "Candidate ignored; paper_arxiv_links.csv was not changed."
                    else:
                        raise AdminDataError("action must be accept or ignore")
                except (AdminDataError, ArxivLookupError, ReviewDecisionError) as error:
                    self.send_json(HTTPStatus.BAD_REQUEST, {"error": str(error)})
                    return
                self.send_json(
                    HTTPStatus.OK,
                    api_payload(message=message, data=result),
                )
                return
            if request.path == AUTHOR_MAPPING_GENERATE_ENDPOINT:
                if not self.is_header_authorized():
                    self.send_json(
                        HTTPStatus.UNAUTHORIZED,
                        api_payload(
                            success=False,
                            errors=("X-Admin-Token header is required",),
                        ),
                    )
                    return
                if not self.is_loopback_client():
                    self.send_json(
                        HTTPStatus.FORBIDDEN,
                        api_payload(
                            success=False,
                            errors=("admin report generation is restricted to loopback clients",),
                        ),
                    )
                    return
                if not AUTHOR_MAPPING_REPORT_WRITE_LOCK.acquire(blocking=False):
                    self.send_json(
                        HTTPStatus.CONFLICT,
                        api_payload(
                            success=False,
                            errors=("Author mapping report generation is already running.",),
                        ),
                    )
                    return
                try:
                    result = dict(author_mapping_report_generator())
                    if not result.get("success"):
                        message = clean(
                            result.get("stderr_tail")
                            or result.get("stdout_tail")
                            or "Author mapping report generation failed."
                        )
                        self.send_json(
                            HTTPStatus.INTERNAL_SERVER_ERROR,
                            api_payload(success=False, errors=(message,)),
                        )
                        return
                    report = load_author_mapping_coverage(
                        author_mapping_report_path,
                        current_state=(
                            author_mapping_report_path == AUTHOR_MAPPING_REPORT_PATH
                        ),
                        curated_papers_path=curated_papers_path,
                        mappings_path=mappings_path,
                        exclusions_path=exclusions_path,
                    )
                    self.send_json(
                        HTTPStatus.OK,
                        api_payload(
                            message="Author mapping report generated.",
                            data=report,
                        ),
                    )
                except AdminDataError as error:
                    self.send_json(
                        HTTPStatus.INTERNAL_SERVER_ERROR,
                        api_payload(success=False, errors=(str(error),)),
                    )
                finally:
                    AUTHOR_MAPPING_REPORT_WRITE_LOCK.release()
                return
            if request.path in {
                "/api/institution/geocode",
                "/api/institution/resolve-city",
            }:
                if not self.is_header_authorized():
                    self.send_json(
                        HTTPStatus.UNAUTHORIZED,
                        api_payload(success=False, errors=("X-Admin-Token header is required",)),
                    )
                    return
                if not self.is_loopback_client():
                    self.send_json(
                        HTTPStatus.FORBIDDEN,
                        api_payload(success=False, errors=("institution geocoding is restricted to loopback clients",)),
                    )
                    return
                try:
                    payload = self.read_json_body()
                    identifier = clean(payload.get("institution_id"))
                    loaded_identifier = clean(payload.get("loaded_institution_id"))
                    if not identifier:
                        raise GeocodingInputError("institution_id is required")
                    if loaded_identifier != identifier:
                        raise GeocodingInputError(
                            "institution_id differs from the institution loaded by the editor"
                        )
                    institutions = load_institutions(institutions_path)
                    entity = next(
                        (row for row in institutions if clean(row.get("institution_id")) == identifier),
                        None,
                    )
                    if entity is None:
                        raise GeocodingInputError("institution_id is unknown")
                    aliases = [
                        row for row in load_institution_aliases(institution_aliases_path)
                        if clean(row.get("institution_id")) == identifier
                        and clean(row.get("review_status")) == "confirmed"
                    ]
                    location = next((
                        row for row in load_confirmed_locations(institution_locations_path)
                        if clean(row.get("institution_id")) == identifier
                    ), {})
                    reviews = [
                        row for row in load_location_reviews(location_review_path)
                        if clean(row.get("institution_id")) == identifier
                    ]
                    mappings = [
                        row for row in load_mappings(mappings_path)
                        if clean(row.get("institution_id")) == identifier
                    ]
                    context = {
                        "institution_name": clean(entity.get("canonical_name")),
                        "names": [clean(entity.get("canonical_name")), *[
                            clean(row.get("alias_name")) for row in aliases
                        ]],
                        "city": clean(payload.get("city") or location.get("city")),
                        "region": clean(payload.get("region") or location.get("region")),
                        "country": clean(payload.get("country") or location.get("country")),
                        "country_code": clean(payload.get("country_code") or location.get("country_code")).upper(),
                        "cities": [clean(payload.get("city") or location.get("city")), *[
                            clean(row.get("suggested_city")) for row in reviews
                        ], *[clean(row.get("institution_city")) for row in mappings]],
                        "authoritative_cities": [
                            clean(location.get("city")),
                            *[
                                clean(row.get("institution_city")) for row in mappings
                                if clean(row.get("institution_latitude"))
                                and clean(row.get("institution_longitude"))
                            ],
                        ],
                        "countries": [clean(payload.get("country") or location.get("country")), *[
                            clean(row.get("suggested_country")) for row in reviews
                        ], *[clean(row.get("institution_country")) for row in mappings]],
                        "country_codes": [
                            clean(payload.get("country_code") or location.get("country_code")).upper(),
                            *[clean(row.get("source_country_code")).upper() for row in mappings],
                        ],
                        "coordinates": [{"lat": location.get("lat"), "lon": location.get("lon")}]
                        if clean(location.get("lat")) and clean(location.get("lon")) else [
                            {
                                "lat": row.get("institution_latitude"),
                                "lon": row.get("institution_longitude"),
                            }
                            for row in mappings
                            if clean(row.get("institution_latitude"))
                            and clean(row.get("institution_longitude"))
                        ],
                        "affiliation_evidence": [
                            clean(row.get("raw_affiliation")) for row in mappings
                            if clean(row.get("raw_affiliation"))
                        ],
                    }
                    city_lookup = request.path.endswith("/resolve-city")
                    if city_lookup and not clean(payload.get("city")):
                        raise GeocodingInputError("city is required")
                    address = ", ".join(item for item in (
                        context["city"], context["region"], context["country"]
                    ) if item)
                    result = institution_geocoder.search(
                        "" if city_lookup else entity.get("canonical_name"),
                        clean(payload.get("city")) if city_lookup else address,
                        context=context,
                    )
                    if city_lookup:
                        result = city_resolution_result(result, payload.get("city"))
                    result["institution_id"] = identifier
                    self.send_json(HTTPStatus.OK, api_payload(data=result))
                except GeocodingInputError as error:
                    self.send_json(
                        HTTPStatus.BAD_REQUEST,
                        api_payload(success=False, errors=(str(error),)),
                    )
                except GeocodingRateLimitError as error:
                    self.send_json(
                        HTTPStatus.TOO_MANY_REQUESTS,
                        api_payload(success=False, errors=(str(error),)),
                    )
                except GeocodingProviderError as error:
                    self.send_json(
                        HTTPStatus.BAD_GATEWAY,
                        api_payload(success=False, errors=(str(error),)),
                    )
                return
            institution_actions = {
                "/api/institution/identity": "identity",
                "/api/institution/alias": "alias",
                "/api/institution/parent": "parent",
                "/api/institution/merge": "merge",
                "/api/institution/ignore": "ignore",
            }
            location_route = re.fullmatch(
                r"/api/admin/institutions/([^/]+)/confirm-location",
                request.path,
            )
            if location_route:
                if not self.is_header_authorized() or not self.is_loopback_client():
                    self.send_json(
                        HTTPStatus.FORBIDDEN,
                        {"error": "institution management is restricted to authorized loopback clients"},
                    )
                    return
                identifier = clean(unquote(location_route.group(1)))
                try:
                    payload = self.read_json_body()
                    institutions = load_institutions(institutions_path)
                    entity = next(
                        (
                            row for row in institutions
                            if clean(row.get("institution_id")) == identifier
                        ),
                        None,
                    )
                    if entity is None:
                        raise CuratedInstitutionError(
                            "path institution_id is unknown"
                        )
                    if clean(entity.get("institution_status")) != "active":
                        redirect = next(
                            (
                                clean(row.get("institution_id"))
                                for row in read_csv_rows(institution_audit_path)
                                if clean(row.get("action")) == "merge"
                                and clean(row.get("previous_institution_id")) == identifier
                            ),
                            "",
                        )
                        self.send_json(
                            HTTPStatus.CONFLICT,
                            {
                                "error": (
                                    f"institution {identifier} is inactive"
                                    + (
                                        f"; reload active canonical institution {redirect}"
                                        if redirect else ""
                                    )
                                ),
                                "error_code": "inactive_institution",
                                "institution_id": identifier,
                                "active_institution_id": redirect,
                            },
                        )
                        return
                    with INSTITUTION_CLEANUP_WRITE_LOCK, CURATED_INSTITUTION_WRITE_LOCK:
                        result = update_institution_location(
                            identifier,
                            payload,
                            institutions_path=institutions_path,
                            locations_path=institution_locations_path,
                            location_reviews_path=location_review_path,
                            location_audit_path=institution_location_audit_path,
                        )
                    self.send_json(
                        HTTPStatus.OK,
                        {
                            "data": result,
                            "message": (
                                f"Location confirmed for {identifier}; "
                                "institution identity and mappings were unchanged."
                            ),
                        },
                    )
                except CuratedInstitutionError as error:
                    self.send_json(HTTPStatus.BAD_REQUEST, {"error": str(error)})
                return
            if request.path in institution_actions:
                if not self.is_header_authorized() or not self.is_loopback_client():
                    self.send_json(HTTPStatus.FORBIDDEN, {"error": "institution management is restricted to authorized loopback clients"})
                    return
                try:
                    payload = self.read_json_body()
                    action = institution_actions[request.path]
                    with INSTITUTION_CLEANUP_WRITE_LOCK, CURATED_INSTITUTION_WRITE_LOCK:
                        if action == "identity":
                            result = update_institution_identity(payload.get("institution_id"), payload, institutions_path=institutions_path)
                        elif action == "alias":
                            result = add_institution_alias(payload.get("institution_id"), payload.get("alias_name"), note=payload.get("review_note"), institutions_path=institutions_path, aliases_path=institution_aliases_path)
                        elif action == "parent":
                            result = set_parent_institution(payload.get("institution_id"), payload.get("parent_institution_id"), institutions_path=institutions_path, hierarchy_path=institution_hierarchy_path)
                        elif action == "ignore":
                            result = ignore_institution(payload.get("institution_id"), confirmation=payload.get("confirmation") is True, review_note=payload.get("review_note"), institutions_path=institutions_path, mappings_path=mappings_path, audit_path=institution_audit_path)
                        else:
                            result = merge_institutions(payload.get("source_institution_id"), payload.get("target_institution_id"), confirmation=payload.get("confirmation"), review_note="Merged through Institution Management.", location_resolution=payload.get("location_resolution"), institutions_path=institutions_path, mappings_path=mappings_path, aliases_path=institution_aliases_path, locations_path=institution_locations_path, location_reviews_path=location_review_path, location_audit_path=institution_location_audit_path, hierarchy_path=institution_hierarchy_path, search_relationships_path=institution_search_relationships_path, review_queue_path=institution_review_queue_path, audit_path=institution_audit_path)
                    self.send_json(HTTPStatus.OK, {"data": result, "message": f"Institution {action} action saved."})
                except CuratedInstitutionError as error:
                    self.send_json(HTTPStatus.BAD_REQUEST, {"error": str(error)})
                return
            location_actions = {
                "/api/location-review/confirm": "confirm",
                "/api/location-review/mark-ambiguous": "ambiguous",
                "/api/location-review/mark-ignore": "ignore",
                "/api/location-review/mark-excluded": "excluded",
                "/api/location-review/confirm-alias": "confirm_alias",
            }
            if request.path in location_actions:
                if not self.is_header_authorized():
                    self.send_json(
                        HTTPStatus.UNAUTHORIZED,
                        {"error": "X-Admin-Token header is required"},
                    )
                    return
                if not self.is_loopback_client():
                    self.send_json(
                        HTTPStatus.FORBIDDEN,
                        {
                            "error": (
                                "location review is restricted to loopback clients"
                            )
                        },
                    )
                    return
                try:
                    payload = self.read_json_body()
                    with INSTITUTION_CLEANUP_WRITE_LOCK, CURATED_LOCATION_WRITE_LOCK:
                        action = location_actions[request.path]
                        if action == "confirm":
                            result = confirm_location_review_or_canonical(
                                payload,
                                institution_locations_path=institution_locations_path,
                                location_review_path=location_review_path,
                                institutions_path=institutions_path,
                                mappings_path=mappings_path,
                                institution_aliases_path=institution_aliases_path,
                                institution_audit_path=institution_audit_path,
                                institution_location_audit_path=institution_location_audit_path,
                            )
                            message = (
                                "Location saved. Run full refresh pipeline "
                                "to update markers."
                            )
                        elif action == "confirm_alias":
                            result = confirm_alias(
                                payload.get("queue_id"),
                                payload.get("canonical_institution_name"),
                                alias_language=payload.get("detected_language"),
                                alias_source=payload.get("alias_source"),
                                note="",
                                review_path=location_review_path,
                                locations_path=institution_locations_path,
                                aliases_path=institution_aliases_path,
                            )
                            message = "Alias confirmed against the canonical institution."
                        else:
                            result = {
                                "queue_row": mark_queue_row(
                                    payload.get("queue_id"),
                                    action,
                                    "",
                                    review_path=location_review_path,
                                )
                            }
                            message = (
                                "Location review status saved. "
                                "No coordinates were created."
                            )
                except (AdminDataError, CuratedLocationError, CuratedInstitutionError) as error:
                    if isinstance(error, CuratedLocationError):
                        self.send_json(
                            HTTPStatus.BAD_REQUEST,
                            api_payload(
                                success=False,
                                errors=(str(error),),
                                stage=(
                                    "location_identity_validation"
                                    if error.error_code
                                    == "institution_identity_change_not_allowed"
                                    else "location_validation"
                                ),
                                field=error.field,
                                error_code=error.error_code,
                                submitted_institution_id=(
                                    error.submitted_institution_id
                                ),
                                current_institution_id=(
                                    error.current_institution_id
                                ),
                            ),
                        )
                    else:
                        self.send_json(
                            HTTPStatus.BAD_REQUEST, {"error": str(error)}
                        )
                    return
                self.send_json(
                    (
                        HTTPStatus.CREATED
                        if result.get("action") == "created"
                        else HTTPStatus.OK
                    ),
                    {**result, "message": message},
                )
                return
            if request.path not in {
                "/api/paper/delete-or-exclude",
                "/api/paper/restore",
                "/api/openalex/search-paper",
                "/api/paper/create",
                "/api/paper/mapping/create",
                "/api/paper/mapping/update",
                "/api/paper/mapping/exclude",
                "/api/paper/mappings/reorder",
                "/api/paper/mappings/replace-all",
                "/api/paper/metadata/update",
                "/api/venues/create",
                "/api/review/high-risk-markers/action",
                "/api/review/marker-blockers/action",
                "/api/review/key-paper-coverage/action",
                "/api/review/manual-import/action",
                "/api/review/institution-consistency/action",
                "/api/review/institution-cleanup/action",
                "/api/review/institution-cleanup/batch",
            }:
                self.send_json(HTTPStatus.NOT_FOUND, {"error": "not found"})
                return
            try:
                payload = self.read_json_body()
                new_write_paths = {
                    "/api/paper/metadata/update",
                    "/api/venues/create",
                    "/api/review/high-risk-markers/action",
                    "/api/review/marker-blockers/action",
                    "/api/review/key-paper-coverage/action",
                    "/api/review/manual-import/action",
                    "/api/review/institution-consistency/action",
                    "/api/review/institution-cleanup/action",
                    "/api/review/institution-cleanup/batch",
                }
                if request.path in new_write_paths:
                    if not self.is_header_authorized():
                        self.send_json(
                            HTTPStatus.UNAUTHORIZED,
                            api_payload(
                                success=False,
                                errors=("X-Admin-Token header is required",),
                            ),
                        )
                        return
                    if not self.is_loopback_client():
                        self.send_json(
                            HTTPStatus.FORBIDDEN,
                            api_payload(
                                success=False,
                                errors=(
                                    "admin review writes are restricted to loopback clients",
                                ),
                            ),
                        )
                        return

                if request.path == "/api/venues/create":
                    try:
                        with VENUE_REGISTRY_WRITE_LOCK:
                            venue = create_canonical_venue(
                                payload,
                                path=venue_aliases_path,
                            )
                    except VenueRegistryError as error:
                        possible_matches = getattr(error, "possible_matches", [])
                        self.send_json(
                            HTTPStatus.CONFLICT if possible_matches else HTTPStatus.BAD_REQUEST,
                            api_payload(
                                success=False,
                                data={"possible_matches": possible_matches},
                                errors=(str(error),),
                            ),
                        )
                        return
                    self.send_json(
                        HTTPStatus.CREATED,
                        api_payload(
                            message="Canonical venue created and added to the reviewed alias registry.",
                            data={"venue": venue},
                        ),
                    )
                    return

                if request.path == "/api/paper/metadata/update":
                    perf = PerfTrace("paper_metadata_update")
                    for field in ("tasks", "image_scopes", "research_types"):
                        if field in payload and not isinstance(payload[field], list):
                            raise AdminDataError(f"{field} must be an array")
                    if any(field in payload for field in ("task", "paper_categories", "entry_type")):
                        raise AdminDataError("legacy taxonomy fields are read-only")
                    paper_id = clean(payload.get("id"))
                    perf.mark("parse_request")
                    if not paper_id:
                        raise AdminDataError("paper id is required")
                    _papers, admin_data = load_admin_data(
                        exclusions_path, curated_papers_path,
                        venue_aliases_path=venue_aliases_path, venue_decisions_path=review_decisions_path,
                    )
                    perf.mark("load_admin_data")
                    paper = admin_data["papers_by_id"].get(paper_id)
                    if paper is None:
                        self.send_json(
                            HTTPStatus.NOT_FOUND,
                            api_payload(
                                success=False, errors=("paper not found",)
                            ),
                        )
                        return
                    try:
                        arxiv_id_changed = payload.get("arxiv_id_changed") is True
                        requested_arxiv_id = clean(payload.get("arxiv_id"))
                        curated_record = paper.get("curated_record")
                        existing_override = curated_arxiv_override_for_record(
                            paper, curated_arxiv_links_path
                        )
                        base_record = curated_record or paper
                        base_arxiv_id = clean(base_record.get("arxiv_id"))
                        base_paper_url = clean(base_record.get("paper_url"))
                        if curated_record is None and existing_override:
                            base_arxiv_id = ""
                            override_pdf_url = (
                                "https://arxiv.org/pdf/"
                                f"{clean(existing_override.get('arxiv_id'))}.pdf"
                            )
                            if base_paper_url == override_pdf_url:
                                base_paper_url = ""
                        draft = dict(payload)
                        draft["arxiv_id"] = base_arxiv_id
                        auto_pdf_url = (
                            f"https://arxiv.org/pdf/{requested_arxiv_id}.pdf"
                            if requested_arxiv_id else ""
                        )
                        existing_override_pdf_url = (
                            "https://arxiv.org/pdf/"
                            f"{clean((existing_override or {}).get('arxiv_id'))}.pdf"
                            if existing_override else ""
                        )
                        if (
                            not base_paper_url
                            and clean(draft.get("paper_url"))
                            in {auto_pdf_url, existing_override_pdf_url}
                        ):
                            draft["paper_url"] = ""
                        perf.mark("prepare_draft")
                        venue_resolution = None
                        confirm_venue_review = payload.get("venue_review_confirmed") is True
                        venue_review_note = clean(payload.get("venue_review_note"))
                        if "venue_review_confirmed" in payload and not isinstance(payload["venue_review_confirmed"], bool):
                            raise VenueRegistryError("venue_review_confirmed must be a boolean")
                        if confirm_venue_review and not venue_review_note:
                            raise VenueRegistryError("Confirming a venue review requires a source/reason note")
                        with (
                            CURATED_PAPER_WRITE_LOCK,
                            CURATED_ARXIV_LINK_WRITE_LOCK,
                            VENUE_REGISTRY_WRITE_LOCK,
                            REVIEW_DECISION_WRITE_LOCK,
                        ):
                            snapshots = snapshot_files((
                                curated_papers_path,
                                curated_arxiv_links_path,
                                venue_aliases_path,
                                review_decisions_path,
                            ))
                            perf.mark("snapshot_files")
                            curated_change_started = False
                            try:
                                preview_sync.begin_curated_change()
                                curated_change_started = True
                                perf.mark("mark_preview_intent")
                                venue_proposal = payload.get("venue_proposal")
                                if venue_proposal is not None and not isinstance(
                                    venue_proposal, dict
                                ):
                                    raise VenueRegistryError(
                                        "venue_proposal must be an object"
                                    )
                                existing_venue_id = clean(
                                    base_record.get("venue_id")
                                )
                                submitted_venue_id = clean(payload.get("venue_id"))
                                selection_confirmed = payload.get(
                                    "venue_selection_confirmed"
                                ) is True
                                if (
                                    "venue_selection_confirmed" in payload
                                    and not isinstance(
                                        payload.get("venue_selection_confirmed"),
                                        bool,
                                    )
                                ):
                                    raise VenueRegistryError(
                                        "venue_selection_confirmed must be a boolean"
                                    )
                                venue_alias_rows = read_venue_aliases(
                                    venue_aliases_path
                                )
                                submitted_canonical = None
                                if submitted_venue_id:
                                    submitted_canonical = canonical_venue_by_id(
                                        submitted_venue_id,
                                        venue_alias_rows,
                                    )
                                    if (
                                        submitted_venue_id != existing_venue_id
                                        and not selection_confirmed
                                    ):
                                        error = VenueRegistryError(
                                            "canonical venue identity replacement "
                                            "requires explicit selection confirmation"
                                        )
                                        error.confirmation_required = True  # type: ignore[attr-defined]
                                        error.possible_matches = [  # type: ignore[attr-defined]
                                            submitted_canonical
                                        ]
                                        raise error
                                    draft.update(materialize_canonical_venue_metadata(
                                        {
                                            **base_record,
                                            **draft,
                                            "venue_id": submitted_venue_id,
                                        },
                                        venue_alias_rows,
                                    ))
                                    # An explicit canonical selection is
                                    # authoritative over stale legacy repair
                                    # proposals included in the same request.
                                    venue_proposal = None
                                elif selection_confirmed:
                                    raise VenueRegistryError(
                                        "explicit venue selection confirmation "
                                        "requires a canonical venue_id"
                                    )
                                elif (
                                    venue_proposal is None
                                    and any(
                                        clean(payload.get(field))
                                        for field in (
                                            "venue", "venue_name", "venue_acronym"
                                        )
                                    )
                                    and clean(payload.get("publication_type"))
                                    != "book"
                                ):
                                    error = VenueRegistryError(
                                        "canonical venue text requires an explicit "
                                        "canonical venue selection"
                                    )
                                    error.confirmation_required = True  # type: ignore[attr-defined]
                                    raise error
                                if (
                                    venue_proposal is None
                                    and submitted_canonical is None
                                ):
                                    if existing_venue_id:
                                        try:
                                            canonical_venue_by_id(
                                                existing_venue_id,
                                                venue_alias_rows,
                                            )
                                        except VenueRegistryError:
                                            # Deterministically repair a
                                            # legitimate legacy dangling
                                            # reference during an otherwise
                                            # unrelated metadata edit.
                                            venue_proposal = {
                                                "venue_name": clean(
                                                    base_record.get("venue_name")
                                                    or base_record.get("venue")
                                                ),
                                                "venue_acronym": clean(
                                                    base_record.get(
                                                        "venue_acronym"
                                                    )
                                                ),
                                                "venue_type": clean(
                                                    base_record.get("venue_type")
                                                    or base_record.get(
                                                        "publication_type"
                                                    )
                                                ),
                                                "venue_track": clean(
                                                    base_record.get(
                                                        "venue_track"
                                                    )
                                                ),
                                                "raw_alias": clean(
                                                    base_record.get("raw_venue")
                                                    or base_record.get(
                                                        "venue_name"
                                                    )
                                                    or base_record.get("venue")
                                                ),
                                                "create_if_missing": True,
                                                "review_note": (
                                                    "Deterministically repaired "
                                                    "legacy dangling venue "
                                                    "reference during Admin "
                                                    "metadata update."
                                                ),
                                            }
                                if venue_proposal is not None:
                                    venue_resolution = (
                                        resolve_or_create_canonical_venue(
                                            venue_proposal,
                                            path=venue_aliases_path,
                                        )
                                    )
                                    draft.update({
                                        "venue": venue_resolution["venue_name"],
                                        "venue_id": venue_resolution["venue_id"],
                                        "venue_name": venue_resolution["venue_name"],
                                        "venue_acronym": venue_resolution["venue_acronym"],
                                        "venue_type": venue_resolution["venue_type"],
                                        "venue_track": clean(
                                            venue_resolution.get("paper_venue_track")
                                            or payload.get("venue_track")
                                            or base_record.get("venue_track")
                                            or ("Main" if venue_resolution["venue_type"] == "conference" else "")
                                        ),
                                        "raw_venue": clean(
                                            venue_proposal.get("raw_alias")
                                            or venue_proposal.get("raw_venue")
                                            or venue_resolution["venue_name"]
                                        ),
                                        "publication_type": (
                                            draft.get("publication_type")
                                            or venue_resolution["venue_type"]
                                        ),
                                    })
                                row = update_curated_paper(
                                    paper,
                                    draft,
                                    preview_records=read_json_records(
                                        PUBLIC_PAPERS_PATH
                                    ),
                                    path=curated_papers_path,
                                    venue_aliases_path=venue_aliases_path,
                                )
                                perf.mark("update_curated_paper")
                                if confirm_venue_review or payload.get("publication_type_override") is True:
                                    try:
                                        from .venue_audit import confirmation_fingerprint
                                    except ImportError:
                                        from venue_audit import confirmation_fingerprint
                                    upsert_review_decision({
                                        "review_queue": "publication_venues", "target_type": "paper",
                                        **{key: row.get(key, "") for key in ("title", "year", "doi", "openalex_url")},
                                        "action": "no_action_after_review" if confirm_venue_review else "unresolved",
                                        "review_note": (venue_review_note or "Explicit Admin publication-type override; verify source before normalization.") + " [venue-state:" + confirmation_fingerprint(row) + "]",
                                        "created_by": "admin",
                                    }, path=review_decisions_path)
                                if arxiv_id_changed:
                                    set_curated_arxiv_override(
                                        row,
                                        requested_arxiv_id,
                                        curated_arxiv_links_path,
                                        match_record=paper,
                                    )
                                perf.mark("update_arxiv_override")
                                sync_state = preview_sync.request_sync()
                                perf.mark("mark_preview_dirty")
                                curated_change_started = False
                                try:
                                    preview_sync.complete_curated_change()
                                except Exception as error:
                                    LOGGER.warning(
                                        "Could not clear public-preview curated-change "
                                        "intent after generation commit; startup will "
                                        "replay it safely: %s",
                                        error,
                                    )
                                perf.mark("clear_preview_intent")
                            except Exception:
                                restore_file_snapshots(snapshots)
                                if curated_change_started:
                                    preview_sync.cancel_curated_change()
                                raise
                    except VenueRegistryError as error:
                        possible_matches = getattr(error, "possible_matches", [])
                        self.send_json(
                            HTTPStatus.CONFLICT
                            if possible_matches
                            or getattr(error, "confirmation_required", False)
                            else HTTPStatus.BAD_REQUEST,
                            api_payload(
                                success=False,
                                data={"possible_matches": possible_matches},
                                errors=(str(error),),
                                stage="venue_resolution",
                                saved=False,
                                preview_refreshed=False,
                            ),
                        )
                        return
                    except DuplicatePaperError as error:
                        self.send_json(
                            HTTPStatus.CONFLICT,
                            api_payload(
                                success=False,
                                data={"duplicate_matches": error.matches},
                                errors=("paper identity collides with another paper",),
                            ),
                        )
                        return
                    effective_row = admin_taxonomy_record(
                        apply_curated_arxiv_metadata(row, curated_arxiv_links_path)
                    )
                    perf.mark("apply_arxiv_metadata")
                    refreshed_summary = paper_summary({
                        **paper,
                        **effective_row,
                        "curated_record": row,
                    })
                    perf.mark("refresh_saved_summary")
                    timings = perf.finish()
                    response_data = {
                        "paper": effective_row,
                        "paper_summary": refreshed_summary,
                        "export": None,
                        "venue": venue_resolution,
                        "public_preview_sync": sync_state,
                    }
                    if PERF_LOG_ENABLED:
                        response_data["timings"] = timings
                    self.send_json(
                        HTTPStatus.OK,
                        api_payload(
                            message="Saved metadata; public preview synchronization queued.",
                            success=True,
                            data=response_data,
                            saved=True,
                            preview_refreshed=False,
                            stage="curated_save_complete",
                            warning_code="",
                        ),
                    )
                    return

                if request.path in {
                    "/api/review/institution-consistency/action",
                    "/api/review/institution-cleanup/action",
                    "/api/review/institution-cleanup/batch",
                }:
                    action = {
                        "accept_mapping": "accept_suggestion",
                        "ignore_warning": "ignore",
                    }.get(clean(payload.get("action")), clean(payload.get("action")))
                    queue_ids = payload.get("queue_ids")
                    if not isinstance(queue_ids, list):
                        queue_ids = [payload.get("queue_id")]
                    if request.path.endswith("/batch") and action != "accept_suggestion":
                        self.send_json(HTTPStatus.BAD_REQUEST, api_payload(success=False, errors=("batch cleanup supports compatible suggested fixes only",)))
                        return
                    try:
                        with INSTITUTION_CLEANUP_WRITE_LOCK, CURATED_MAPPING_WRITE_LOCK:
                            result = apply_cleanup_action(
                                queue_ids,
                                action,
                                payload.get("review_note"),
                                replacement_institution_id=payload.get("replacement_institution_id"),
                                confirmed=payload.get("confirmed") is True,
                                queue_path=institution_review_queue_path,
                                mappings_path=mappings_path,
                                location_review_path=location_review_path,
                                institutions_path=institutions_path,
                                institution_audit_path=institution_audit_path,
                                map_records=read_json_records(PUBLIC_MAP_PATH),
                                expected_mapping_id=payload.get("expected_mapping_id"),
                                expected_institution_id=payload.get("expected_institution_id"),
                                expected_mapping_updated_at=payload.get("expected_mapping_updated_at"),
                                expected_review_updated_at=payload.get("expected_review_updated_at"),
                                resolved_by="local-admin",
                            )
                    except (
                        InstitutionReviewQueueError,
                        CuratedInstitutionError,
                        CuratedMappingError,
                        DuplicateMappingError,
                    ) as error:
                        self.send_json(HTTPStatus.BAD_REQUEST, api_payload(success=False, errors=(str(error),)))
                        return
                    message = "Institution cleanup action saved."
                    if result.get("reaudit"):
                        message += " The next Full Refresh or Publish Changes run will re-audit the transition."
                    self.send_json(HTTPStatus.OK, api_payload(message=message, data=result))
                    return

                review_action_paths = {
                    "/api/review/high-risk-markers/action": "high_risk_marker",
                    "/api/review/marker-blockers/action": "marker_blocker",
                    "/api/review/key-paper-coverage/action": "key_paper_coverage",
                    "/api/review/manual-import/action": "manual_import",
                }
                if request.path in review_action_paths:
                    note = clean(payload.get("review_note"))
                    if not note:
                        raise AdminDataError("review note is required")
                    action = clean(payload.get("action"))
                    action_warnings: List[str] = []
                    mapping_result = None
                    exclusion_result = None
                    if action == "send_to_location_review":
                        with INSTITUTION_CLEANUP_WRITE_LOCK, CURATED_LOCATION_WRITE_LOCK:
                            location_row = queue_location_review(
                                payload,
                                path=location_review_path,
                                institutions_path=institutions_path,
                                aliases_path=institution_aliases_path,
                            )
                    else:
                        location_row = None
                    if action == "confirm_marker":
                        papers, admin_data = load_admin_data(
                            exclusions_path, curated_papers_path
                        )
                        requested_id = clean(
                            payload.get("id") or payload.get("paper_id")
                        )
                        paper = admin_data["papers_by_id"].get(requested_id)
                        if paper is None:
                            requested_keys = set(identity_keys(payload))
                            paper = next(
                                (
                                    candidate
                                    for candidate in papers
                                    if requested_keys
                                    & set(identity_keys(candidate))
                                ),
                                None,
                            )
                        institution = clean(payload.get("institution"))
                        institution_authors = clean(
                            payload.get("institution_authors")
                        )
                        if paper and institution and institution_authors:
                            mapping_draft = {
                                "institution": institution,
                                "institution_authors": institution_authors,
                                "raw_affiliation": clean(
                                    payload.get("raw_affiliation")
                                    or payload.get("resolution_notes")
                                    or institution
                                ),
                                "provenance_source": "admin_marker_review",
                                "mapping_status": "active",
                            }
                            existing = next(
                                (
                                    row
                                    for row in mappings_for_paper(
                                        paper, load_mappings(mappings_path)
                                    )
                                    if clean(row.get("institution")).casefold()
                                    == institution.casefold()
                                    and clean(row.get("institution_authors")).casefold()
                                    == institution_authors.casefold()
                                ),
                                None,
                            )
                            with INSTITUTION_CLEANUP_WRITE_LOCK, CURATED_MAPPING_WRITE_LOCK:
                                if existing and clean(
                                    existing.get("mapping_status")
                                ) == "active":
                                    mapping_result = {
                                        "mapping": existing,
                                        "status": "already_active",
                                    }
                                elif existing:
                                    mapping_result = update_mapping(
                                        paper,
                                        clean(existing.get("mapping_id")),
                                        mapping_draft,
                                        map_records=read_json_records(
                                            PUBLIC_MAP_PATH
                                        ),
                                        mappings_path=mappings_path,
                                        location_review_path=location_review_path,
                                        institutions_path=institutions_path,
                                        institution_aliases_path=institution_aliases_path,
                                        institution_audit_path=institution_audit_path,
                                        change_source="admin_review_action",
                                        changed_by="local-admin",
                                    )
                                else:
                                    mapping_result = create_mapping(
                                        paper,
                                        mapping_draft,
                                        map_records=read_json_records(
                                            PUBLIC_MAP_PATH
                                        ),
                                        mappings_path=mappings_path,
                                        location_review_path=location_review_path,
                                        institutions_path=institutions_path,
                                        institution_aliases_path=institution_aliases_path,
                                    )
                        else:
                            action_warnings.append(
                                "Marker confirmation was recorded, but no curated "
                                "mapping was created because paper, institution, or "
                                "institution-author evidence was incomplete."
                            )
                    if action == "exclude_wrong_mapping":
                        papers, admin_data = load_admin_data(
                            exclusions_path, curated_papers_path
                        )
                        requested_keys = set(identity_keys(payload))
                        paper = next(
                            (
                                candidate
                                for candidate in papers
                                if requested_keys
                                & set(identity_keys(candidate))
                            ),
                            None,
                        )
                        institution = clean(payload.get("institution"))
                        matching_mappings = (
                            [
                                row
                                for row in mappings_for_paper(
                                    paper, load_mappings(mappings_path)
                                )
                                if clean(row.get("institution")).casefold()
                                == institution.casefold()
                                and clean(row.get("mapping_status"))
                                in {"active", "needs_review"}
                            ]
                            if paper and institution
                            else []
                        )
                        if matching_mappings:
                            excluded_mappings = []
                            with CURATED_MAPPING_WRITE_LOCK:
                                for mapping in matching_mappings:
                                    excluded_mappings.append(
                                        exclude_mapping(
                                            paper,
                                            clean(mapping.get("mapping_id")),
                                            note,
                                            mappings_path=mappings_path,
                                            institution_audit_path=institution_audit_path,
                                        )
                                    )
                            mapping_result = {
                                "excluded_mappings": excluded_mappings
                            }
                        else:
                            action_warnings.append(
                                "No curated mapping matched; the durable review "
                                "decision will suppress matching automatic markers "
                                "during export."
                            )
                    if action == "exclude_paper_scope":
                        if identity_keys(payload):
                            with EXCLUSION_WRITE_LOCK:
                                exclusion_result = upsert_active_exclusion(
                                    payload,
                                    "out_of_scope",
                                    note,
                                    exclusions_path,
                                )
                        else:
                            action_warnings.append(
                                "The scope decision was recorded, but no paper "
                                "exclusion was created because stable identity "
                                "evidence was missing."
                            )
                    if mapping_result is not None:
                        with INSTITUTION_CLEANUP_WRITE_LOCK:
                            reconcile_mapping_changes(
                                load_mappings(mappings_path),
                                path=institution_review_queue_path,
                            )
                    decision_draft = {
                        **payload,
                        "review_queue": review_action_paths[request.path],
                    }
                    with REVIEW_DECISION_WRITE_LOCK:
                        decision = upsert_review_decision(
                            decision_draft, path=review_decisions_path
                        )
                    self.send_json(
                        HTTPStatus.OK,
                        api_payload(
                            message=(
                                "Saved to curated database. Run full refresh "
                                "pipeline to update public preview."
                            ),
                            data={
                                "decision": decision,
                                "location_review": location_row,
                                "mapping": mapping_result,
                                "exclusion": exclusion_result,
                            },
                            warnings=action_warnings,
                        ),
                    )
                    return

                if request.path == "/api/openalex/search-paper":
                    try:
                        results = search_openalex_papers(payload)
                    except OpenAlexSearchInputError as error:
                        self.send_json(
                            HTTPStatus.BAD_REQUEST,
                            {
                                "error": str(error),
                                "manual_fallback_available": True,
                            },
                        )
                        return
                    except OpenAlexFetchError as error:
                        self.send_json(
                            HTTPStatus.BAD_GATEWAY,
                            {
                                "error": (
                                    f"OpenAlex search failed: {error}. "
                                    "You can still add the paper manually."
                                ),
                                "manual_fallback_available": True,
                            },
                        )
                        return
                    self.send_json(HTTPStatus.OK, results)
                    return

                if request.path == "/api/paper/create":
                    for field in ("tasks", "image_scopes", "research_types"):
                        if field in payload and not isinstance(payload[field], list):
                            raise AdminDataError(f"{field} must be an array")
                    if any(field in payload for field in ("task", "paper_categories", "entry_type")):
                        raise AdminDataError("legacy taxonomy fields are read-only")
                    preview_records = read_json_records(PUBLIC_PAPERS_PATH)
                    exclusion_records = read_csv_rows(exclusions_path)
                    candidate_drafts, mapping_warnings = prepare_mapping_candidates(
                        payload,
                        payload.get("mapping_candidates"),
                        institution_locations=load_confirmed_locations(
                            institution_locations_path
                        ),
                        institution_aliases=load_institution_aliases(
                            institution_aliases_path
                        ),
                    )
                    if (
                        not candidate_drafts
                        and payload.get("acknowledge_missing_mappings") is not True
                    ):
                        self.send_json(
                            HTTPStatus.UNPROCESSABLE_ENTITY,
                            {
                                "error": mapping_warnings[-1],
                                "code": "missing_author_institution_mapping",
                                "warnings": mapping_warnings,
                            },
                        )
                        return
                    try:
                        # Preflight both stores before the first write, then hold
                        # their existing locks for the coupled create operation.
                        load_mappings(mappings_path)
                        load_location_reviews(location_review_path)
                        with (
                            CURATED_PAPER_WRITE_LOCK,
                            INSTITUTION_CLEANUP_WRITE_LOCK,
                            CURATED_MAPPING_WRITE_LOCK,
                        ):
                            row = create_curated_paper(
                                payload,
                                preview_records=preview_records,
                                exclusion_records=exclusion_records,
                                path=curated_papers_path,
                            )
                            mapping_result = create_mapping_candidates(
                                row,
                                candidate_drafts,
                                map_records=read_json_records(PUBLIC_MAP_PATH),
                                mappings_path=mappings_path,
                                location_review_path=location_review_path,
                                institutions_path=institutions_path,
                                institution_aliases_path=institution_aliases_path,
                                institution_locations_path=institution_locations_path,
                            )
                    except DuplicatePaperError as error:
                        self.send_json(
                            HTTPStatus.CONFLICT,
                            {
                                "error": (
                                    "Paper already exists in the public preview, "
                                    "curated database, or exclusion history."
                                ),
                                "duplicate_matches": error.matches,
                            },
                        )
                        return
                    self.send_json(
                        HTTPStatus.CREATED,
                        {
                            "paper": row,
                            "mapping_candidates": mapping_result["mappings"],
                            "mapping_diagnostic": {
                                "status": (
                                    "candidates_created"
                                    if mapping_result["mappings"]
                                    else "missing_mapping"
                                ),
                                "candidate_count": len(
                                    mapping_result["mappings"]
                                ),
                                "warnings": mapping_warnings,
                            },
                            "warnings": mapping_warnings,
                            "message": (
                                f"Saved to curated database with "
                                f"{len(mapping_result['mappings'])} "
                                "author–institution mapping candidate(s). "
                                "Run Export preview or Full refresh to update "
                                "local public-preview JSON."
                            ),
                        },
                    )
                    return

                if request.path == "/api/paper/mappings/reorder":
                    paper_id = clean(payload.get("id"))
                    if not paper_id:
                        raise AdminDataError("paper id is required")
                    mapping_ids = payload.get("mapping_ids")
                    if not isinstance(mapping_ids, list):
                        raise CuratedMappingError(
                            "mapping_ids must be a JSON array"
                        )
                    if not mapping_ids:
                        raise CuratedMappingError(
                            "mapping_ids must be a non-empty JSON array"
                        )
                    requested_mapping_ids = [
                        clean(mapping_id) for mapping_id in mapping_ids
                    ]
                    if any(not mapping_id for mapping_id in requested_mapping_ids):
                        raise CuratedMappingError(
                            "mapping_ids cannot contain blank values"
                        )
                    if len(set(requested_mapping_ids)) != len(requested_mapping_ids):
                        raise CuratedMappingError(
                            "mapping_ids must not contain duplicates"
                        )
                    # Reorder needs only the persisted mappings. Avoid the full
                    # Admin paper/venue/public-data pipeline on this hot path.
                    with INSTITUTION_CLEANUP_WRITE_LOCK, CURATED_MAPPING_WRITE_LOCK:
                        mapping_rows = load_mappings(mappings_path)
                        paper = next(
                            (
                                row for row in mapping_rows
                                if clean(row.get("mapping_id"))
                                in requested_mapping_ids
                                and display_id(row) == paper_id
                            ),
                            None,
                        )
                        if paper is None:
                            self.send_json(
                                HTTPStatus.NOT_FOUND, {"error": "paper not found"}
                            )
                            return
                        result = reorder_mappings(
                            paper,
                            requested_mapping_ids,
                            mappings_path=mappings_path,
                        )
                        reconcile_mapping_changes(
                            load_mappings(mappings_path),
                            path=institution_review_queue_path,
                        )
                    self.send_json(
                        HTTPStatus.OK,
                        {**result, "message": "Affiliation order saved."},
                    )
                    return

                _papers, data = load_admin_data(
                    exclusions_path,
                    curated_papers_path,
                )
                paper_id = clean(payload.get("id"))
                if not paper_id:
                    raise AdminDataError("paper id is required")
                paper = data["papers_by_id"].get(paper_id)
                if paper is None:
                    self.send_json(
                        HTTPStatus.NOT_FOUND, {"error": "paper not found"}
                    )
                    return
                if request.path.startswith("/api/paper/mapping"):
                    map_records = read_json_records(PUBLIC_MAP_PATH)
                    try:
                        with INSTITUTION_CLEANUP_WRITE_LOCK, CURATED_MAPPING_WRITE_LOCK:
                            if request.path == "/api/paper/mapping/create":
                                result = create_mapping(
                                    paper,
                                    payload,
                                    map_records=map_records,
                                    mappings_path=mappings_path,
                                    location_review_path=location_review_path,
                                    institutions_path=institutions_path,
                                    institution_aliases_path=institution_aliases_path,
                                    institution_locations_path=institution_locations_path,
                                )
                                response_status = HTTPStatus.CREATED
                                message = (
                                    "Mapping saved and provisional institution added "
                                    "to Needs Coordinates."
                                    if result.get("institution_resolution") == "provisional"
                                    else "Mapping saved using existing canonical institution."
                                )
                            elif request.path == "/api/paper/mapping/update":
                                result = update_mapping(
                                    paper,
                                    clean(payload.get("mapping_id")),
                                    payload,
                                    map_records=map_records,
                                    mappings_path=mappings_path,
                                    location_review_path=location_review_path,
                                    institutions_path=institutions_path,
                                    institution_aliases_path=institution_aliases_path,
                                    institution_locations_path=institution_locations_path,
                                    institution_audit_path=institution_audit_path,
                                    change_source="admin_mapping_update",
                                    changed_by="local-admin",
                                )
                                response_status = HTTPStatus.OK
                                message = "Curated author–institution mapping updated."
                            elif request.path == "/api/paper/mapping/exclude":
                                result = {
                                    "mapping": exclude_mapping(
                                        paper,
                                        clean(payload.get("mapping_id")),
                                        clean(payload.get("transition_note")),
                                        mappings_path=mappings_path,
                                        institution_audit_path=institution_audit_path,
                                    )
                                }
                                response_status = HTTPStatus.OK
                                message = "Curated mapping excluded; audit history preserved."
                            else:
                                drafts = payload.get("mappings")
                                if not isinstance(drafts, list):
                                    raise CuratedMappingError(
                                        "mappings must be a JSON array"
                                    )
                                result = replace_all_mappings(
                                    paper,
                                    drafts,
                                    clean(payload.get("transition_note")),
                                    confirm_replace_all=(
                                        payload.get("confirm_replace_all") is True
                                    ),
                                    map_records=map_records,
                                    mappings_path=mappings_path,
                                    location_review_path=location_review_path,
                                    institutions_path=institutions_path,
                                    institution_aliases_path=institution_aliases_path,
                                    institution_locations_path=institution_locations_path,
                                    institution_audit_path=institution_audit_path,
                                )
                                response_status = HTTPStatus.OK
                                message = (
                                    "All active curated mappings were replaced; "
                                    "prior rows remain as excluded audit records."
                                )
                            reconcile_mapping_changes(
                                load_mappings(mappings_path),
                                path=institution_review_queue_path,
                            )
                    except DuplicateMappingError as error:
                        self.send_json(
                            HTTPStatus.CONFLICT,
                            {
                                "error": str(error),
                                "duplicate_mapping": error.mapping,
                            },
                        )
                        return
                    self.send_json(
                        response_status,
                        {**result, "message": message},
                    )
                    return
                if request.path == "/api/paper/delete-or-exclude":
                    reason = clean(payload.get("reason"))
                    review_note = clean(payload.get("review_note"))
                    if not reason:
                        raise AdminDataError("exclusion reason is required")
                    if reason not in ALLOWED_EXCLUSION_REASONS:
                        raise AdminDataError(
                            f"unsupported exclusion reason: {reason!r}"
                        )
                    if not review_note:
                        raise AdminDataError("review note is required")
                    with EXCLUSION_WRITE_LOCK:
                        result = upsert_active_exclusion(
                            paper,
                            reason,
                            review_note,
                            exclusions_path,
                        )
                    response_status = (
                        HTTPStatus.CREATED
                        if result["status"] == "created"
                        else HTTPStatus.OK
                    )
                    self.send_json(
                        response_status,
                        {
                            **result,
                            "message": (
                                "Paper exclusion saved. Run "
                                "export_public_preview.py to update public preview JSON."
                            ),
                        },
                    )
                    return

                restore_note = clean(payload.get("restore_note"))
                if not restore_note:
                    raise AdminDataError("restore note is required")
                with EXCLUSION_WRITE_LOCK:
                    result = restore_active_exclusions(
                        paper,
                        restore_note,
                        exclusions_path,
                    )
                self.send_json(
                    HTTPStatus.OK,
                    {
                        **result,
                        "message": (
                            "Paper exclusion restored. Run "
                            "export_public_preview.py to update public preview JSON."
                        ),
                    },
                )
            except (
                AdminDataError,
                CuratedPaperError,
                CuratedMappingError,
                PaperExclusionError,
                ReviewDecisionError,
                AdminReviewQueueError,
            ) as error:
                if request.path in {
                    "/api/paper/metadata/update",
                    "/api/review/high-risk-markers/action",
                    "/api/review/marker-blockers/action",
                    "/api/review/key-paper-coverage/action",
                    "/api/review/manual-import/action",
                }:
                    details = {}
                    if (
                        request.path == "/api/paper/metadata/update"
                        and isinstance(error, CuratedPaperError)
                    ):
                        details = {
                            "stage": "metadata_validation",
                            "field": error.field,
                            "error_code": error.error_code,
                            "saved": False,
                            "preview_refreshed": False,
                        }
                    self.send_json(
                        HTTPStatus.BAD_REQUEST,
                        api_payload(
                            success=False,
                            errors=(str(error),),
                            **details,
                        ),
                    )
                else:
                    self.send_json(
                        HTTPStatus.BAD_REQUEST,
                        {"error": str(error)},
                    )

        def log_message(self, format_string: str, *args: Any) -> None:
            sys.stderr.write(
                f"{self.address_string()} - {format_string % args}\n"
            )

    AdminRequestHandler.public_preview_sync = preview_sync  # type: ignore[attr-defined]
    return AdminRequestHandler


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    if not 1 <= args.port <= 65535:
        print("ERROR: --port must be between 1 and 65535", file=sys.stderr)
        return 2
    if args.host not in LOOPBACK_HOSTS and not args.unsafe_bind_all:
        print(
            "ERROR: refusing to bind to a non-loopback interface without "
            "--unsafe-bind-all",
            file=sys.stderr,
        )
        return 2

    startup_report = ensure_author_mapping_report(
        companion_path=AUTHOR_MAPPING_MARKDOWN_PATH
    )
    if startup_report.get("generated"):
        print("Generated missing Author Mapping Coverage report.")
    elif not startup_report.get("success"):
        detail = clean(
            startup_report.get("stderr_tail")
            or startup_report.get("stdout_tail")
            or startup_report.get("message")
        )
        print(
            f"WARNING: Author Mapping Coverage report is unavailable: {detail}",
            file=sys.stderr,
        )

    token = secrets.token_urlsafe(32)
    handler = make_handler(
        token,
        exclusions_path=args.paper_exclusions,
        curated_papers_path=args.curated_papers,
        mappings_path=args.curated_mappings,
        location_review_path=args.location_review,
        institution_locations_path=args.institution_locations,
        institution_aliases_path=args.institution_aliases,
        institutions_path=args.institutions,
        institution_audit_path=args.institution_audit,
        institution_location_audit_path=args.institution_location_audit,
    )
    handler.public_preview_sync.start()  # type: ignore[attr-defined]
    try:
        server = ThreadingHTTPServer((args.host, args.port), handler)
    except OSError as error:
        handler.public_preview_sync.close()  # type: ignore[attr-defined]
        print(f"ERROR: could not start admin server: {error}", file=sys.stderr)
        return 1
    server.daemon_threads = True

    display_host = "localhost" if args.host == DEFAULT_HOST else args.host
    print("Local admin server")
    print(f"Admin token: {token}")
    print(f"Open: http://{display_host}:{args.port}/admin/?token={token}")
    print("API authentication: X-Admin-Token header or token query parameter")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping admin server.")
    finally:
        server.server_close()
        handler.public_preview_sync.close()  # type: ignore[attr-defined]
    return 0


if __name__ == "__main__":
    sys.exit(main())
