#!/usr/bin/env python3
"""Validate public preview map data before publication.

The validator is read-only, uses no external services, and accepts either the
legacy top-level record array or the metadata-plus-records object format.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

try:
    from .author_affiliation_reviews import is_non_institutional, author_status_errors, affiliation_counts
    from .curated_schema import VENUE_TYPE_ORDER
except ImportError:
    from author_affiliation_reviews import is_non_institutional, author_status_errors, affiliation_counts
    from curated_schema import VENUE_TYPE_ORDER

try:
    from .publication_types import book_incompatibilities
except ImportError:
    from publication_types import book_incompatibilities

try:
    from .venues import canonical_venue_registry, read_venue_aliases
    from .public_relationships import public_relationship_key
except ImportError:
    from venues import canonical_venue_registry, read_venue_aliases
    from public_relationships import public_relationship_key

try:
    from .institution_types import INSTITUTION_TYPE_SET
except ImportError:
    from institution_types import INSTITUTION_TYPE_SET

try:
    from .paper_taxonomy import IMAGE_SCOPE_ORDER, RESEARCH_TYPE_ORDER, TASK_ORDER
except ImportError:
    from paper_taxonomy import IMAGE_SCOPE_ORDER, RESEARCH_TYPE_ORDER, TASK_ORDER

try:
    from .name_matching import canonical_name_key
except ImportError:
    from name_matching import canonical_name_key

try:
    from .public_export_metadata import TIMESTAMP_FIELD, is_utc_timestamp
    from .public_record_rules import paper_is_retracted
except ImportError:
    from public_export_metadata import TIMESTAMP_FIELD, is_utc_timestamp
    from public_record_rules import paper_is_retracted

try:
    from .country_normalization import (
        CHINA_REGION_BY_CODE,
        country_identity_issue,
        normalize_country_region,
    )
except ImportError:  # Direct execution from the scripts directory.
    from country_normalization import (
        CHINA_REGION_BY_CODE,
        country_identity_issue,
        normalize_country_region,
    )

try:
    from .paper_version_merges import (
        DEFAULT_PAPER_VERSION_MERGES_PATH,
        PaperVersionMergeError,
        active_confirmed_merges,
        read_paper_version_merges,
        record_matches_merge_side,
    )
except ImportError:
    from paper_version_merges import (
        DEFAULT_PAPER_VERSION_MERGES_PATH,
        PaperVersionMergeError,
        active_confirmed_merges,
        read_paper_version_merges,
        record_matches_merge_side,
    )


DEFAULT_INPUT = Path("web/data/public_preview_map_data.json")
DEFAULT_PAPER_INPUT = Path("web/data/public_preview_papers.json")
DEFAULT_ENGLISH_NAME_OVERRIDES = Path(
    "data/manual/institution_english_name_overrides.csv"
)
ALLOWED_TASKS = set(TASK_ORDER)
FORBIDDEN_LABELS = {
    "generator_attribution",
    "model_attribution",
    "generic_attribution",
    "uncertain",
}
MISSING_VALUE_STRINGS = {"", "none", "nan", "null"}
PAPER_LINK_FIELDS = ("paper_url", "openalex_url", "doi", "arxiv_url", "paper_id")
AUTHOR_MAPPING_SOURCES = {
    "curated_admin",
    "canonical_author_mapping",
    "raw_affiliation",
    "paper_institution_fallback",
    "unmapped",
}
ALLOWED_VENUE_TYPES = {"conference", "journal", "preprint", "book"}


def validate_taxonomy_record(
    record: Mapping[str, Any], issues: List["Issue"], index: int, title: str
) -> None:
    dimensions = {
        "tasks": set(TASK_ORDER),
        "image_scopes": set(IMAGE_SCOPE_ORDER),
        "research_types": set(RESEARCH_TYPE_ORDER),
    }
    for field, allowed in dimensions.items():
        values = record.get(field)
        if not isinstance(values, list):
            add_issue(issues, "ERROR", index, title, f"{field} must be an array")
            continue
        if len(values) != len(set(values)):
            add_issue(issues, "ERROR", index, title, f"{field} must not contain duplicates")
        unknown = [value for value in values if value not in allowed]
        if unknown:
            add_issue(
                issues,
                "ERROR",
                index,
                title,
                f"{field} contains unsupported values: {', '.join(map(str, unknown))}",
            )
    taxonomy_status = record.get("taxonomy_status")
    taxonomy_review = record.get("taxonomy_review")
    if taxonomy_status not in {"reviewed", "needs_review"}:
        add_issue(issues, "ERROR", index, title, "taxonomy_status is invalid or missing")
    if not isinstance(taxonomy_review, dict):
        add_issue(issues, "ERROR", index, title, "taxonomy_review must be an object")
    else:
        statuses = []
        for field in dimensions:
            review = taxonomy_review.get(field)
            if not isinstance(review, dict):
                add_issue(issues, "ERROR", index, title, f"taxonomy_review.{field} must be an object")
                continue
            status = review.get("status")
            statuses.append(status)
            if status not in {"reviewed", "needs_review"}:
                add_issue(issues, "ERROR", index, title, f"taxonomy_review.{field}.status is invalid")
            if status == "needs_review" and not str(review.get("reason") or "").strip():
                add_issue(issues, "ERROR", index, title, f"taxonomy_review.{field}.reason is required")
        expected = "needs_review" if "needs_review" in statuses else "reviewed"
        if taxonomy_status in {"reviewed", "needs_review"} and taxonomy_status != expected:
            add_issue(issues, "ERROR", index, title, f"taxonomy_status must be {expected}")
    for retired in ("task", "paper_categories", "entry_type"):
        if retired in record:
            add_issue(issues, "ERROR", index, title, f"retired field is public: {retired}")
try:
    from .venue_tracks import ALLOWED_VENUE_TRACKS
except ImportError:
    from venue_tracks import ALLOWED_VENUE_TRACKS
ALLOWED_INSTITUTION_TYPES = INSTITUTION_TYPE_SET
INSTITUTION_DISPLAY_FIELDS = {
    "institution", "institution_name", "canonical_name",
    "canonical_institution_name", "current_institution",
}


def approved_english_names() -> list[dict[str, str]]:
    if not DEFAULT_ENGLISH_NAME_OVERRIDES.exists():
        return []
    with DEFAULT_ENGLISH_NAME_OVERRIDES.open(
        encoding="utf-8-sig", newline=""
    ) as handle:
        return [
            dict(row) for row in csv.DictReader(handle)
            if str(row.get("status", "")).strip().casefold() == "approved"
        ]


def iter_stale_display_values(
    value: Any,
    old_names: set[str],
    path: str = "$",
) -> Sequence[Tuple[str, str]]:
    findings: List[Tuple[str, str]] = []
    if isinstance(value, dict):
        for key, child in value.items():
            child_path = f"{path}.{key}"
            if key in INSTITUTION_DISPLAY_FIELDS and isinstance(child, str):
                if child in old_names:
                    findings.append((child_path, child))
            elif key == "aggregated_institutions" and isinstance(child, list):
                findings.extend(
                    (f"{child_path}[{index}]", item)
                    for index, item in enumerate(child)
                    if isinstance(item, str) and item in old_names
                )
            elif key not in {
                "raw_affiliation", "raw_affiliation_evidence",
                "source_institution_names", "notes", "review_note",
            }:
                findings.extend(iter_stale_display_values(child, old_names, child_path))
    elif isinstance(value, list):
        for index, child in enumerate(value):
            findings.extend(iter_stale_display_values(child, old_names, f"{path}[{index}]"))
    return findings


def validate_approved_institution_display_names(
    metadata: Dict[str, Any],
    records: Sequence[Dict[str, Any]],
    issues: List["Issue"],
) -> None:
    overrides = approved_english_names()
    if not overrides:
        return
    old_names = {
        str(row.get("local_name_alias", "")).strip()
        for row in overrides
        if str(row.get("local_name_alias", "")).strip()
    }
    for path, stale_name in iter_stale_display_values(
        {"metadata": metadata, "records": list(records)}, old_names
    ):
        issues.append(Issue(
            "ERROR", -1, "institution English-name overrides",
            f"superseded canonical institution display {stale_name!r} at {path}",
        ))
    aliases = metadata.get("institution_aliases", [])
    for override in overrides:
        institution_id = str(override.get("institution_id", "")).strip()
        old_name = str(override.get("local_name_alias", "")).strip()
        new_name = str(override.get("english_canonical_name", "")).strip()
        if old_name and not any(
            (
                str(row.get("institution_id", "")).strip() == institution_id
                or str(row.get("canonical_institution_id", "")).strip()
                == institution_id
            )
            and str(row.get("alias_name", "")).strip() == old_name
            and str(row.get("canonical_institution_name", "")).strip() == new_name
            for row in aliases
            if isinstance(row, dict)
        ):
            issues.append(Issue(
                "ERROR", -1, "institution English-name overrides",
                f"approved former canonical alias missing from public metadata: {old_name!r}",
            ))


def validate_institution_types(index: int, record: Dict[str, Any], issues: List[Issue]) -> None:
    title = record_title(record)
    values = []
    for key in ("institution_type", "aggregated_institution_types"):
        value = record.get(key)
        values.extend(value if isinstance(value, list) else [value])
    for key in ("affiliations", "author_institution_affiliations"):
        for affiliation in record.get(key) or []:
            if isinstance(affiliation, dict):
                values.append(affiliation.get("institution_type") or affiliation.get("type"))
    invalid = sorted({
        clean_text(value) for value in values
        if clean_text(value) and clean_text(value) not in ALLOWED_INSTITUTION_TYPES
    })
    if invalid:
        add_issue(issues, "ERROR", index, title, f"non-canonical institution type: {', '.join(invalid)}")


def validate_canonical_venue(index: int, record: Dict[str, Any], issues: List[Issue]) -> None:
    title = record_title(record)
    venue_name = clean_text(record.get("venue_name"))
    venue_id = clean_text(record.get("venue_id"))
    venue_type = clean_text(record.get("venue_type"))
    venue_track = clean_text(record.get("venue_track"))
    if venue_name and not venue_id:
        add_issue(issues, "ERROR", index, title, "canonical venue_name requires venue_id")
    if venue_id and venue_type not in ALLOWED_VENUE_TYPES:
        add_issue(issues, "ERROR", index, title, "venue_type must use the canonical venue taxonomy")
    if venue_id and venue_type == "conference" and venue_track not in ALLOWED_VENUE_TRACKS:
        add_issue(issues, "ERROR", index, title, "venue_track must use the canonical track taxonomy")
    if venue_type != "conference" and venue_track:
        add_issue(issues, "ERROR", index, title, "non-conference venue cannot have a conference track")
    if venue_id and "raw_venue" not in record:
        add_issue(issues, "ERROR", index, title, "canonical venue requires raw_venue provenance")
    publication_type = clean_text(record.get("publication_type"))
    if (
        venue_id
        and clean_text(record.get("ambiguity_status")) == "resolved"
        and venue_type in {"conference", "journal", "book"}
        and publication_type != venue_type
    ):
        add_issue(
            issues, "ERROR", index, title,
            "publication_type must match the confirmed canonical venue_type",
        )


class ValidationInputError(RuntimeError):
    """An input error that should be shown without a traceback."""


@dataclass(frozen=True)
class Issue:
    level: str
    index: int
    title: str
    message: str


def validate_venue_metadata(metadata: Dict[str, Any], issues: List[Issue]) -> None:
    if metadata.get("venue_type_order") != list(VENUE_TYPE_ORDER):
        add_issue(
            issues,
            "ERROR",
            -1,
            "Dataset metadata",
            "venue_type_order must match the shared canonical order",
        )


def validate_export_metadata_pair(
    metadata: Dict[str, Any],
    paper_metadata: Dict[str, Any],
    issues: List[Issue],
    paper_issues: List[Issue],
) -> None:
    """Validate the shared successful-export timestamp across both outputs."""
    map_timestamp = metadata.get(TIMESTAMP_FIELD)
    paper_timestamp = paper_metadata.get(TIMESTAMP_FIELD)
    if map_timestamp is None and paper_timestamp is None:
        # Legacy fixtures and old snapshots remain readable. Every new export
        # writes the field; a one-sided value is never valid.
        return
    if not is_utc_timestamp(map_timestamp):
        add_issue(
            issues,
            "ERROR",
            -1,
            "Dataset metadata",
            f"{TIMESTAMP_FIELD} must be a UTC ISO-8601 timestamp ending in Z",
        )
    if not is_utc_timestamp(paper_timestamp):
        add_issue(
            paper_issues,
            "ERROR",
            -1,
            "Dataset metadata",
            f"{TIMESTAMP_FIELD} must be a UTC ISO-8601 timestamp ending in Z",
        )
    if map_timestamp != paper_timestamp:
        add_issue(
            issues,
            "ERROR",
            -1,
            "Dataset metadata",
            f"{TIMESTAMP_FIELD} must match the paper preview timestamp",
        )
        add_issue(
            paper_issues,
            "ERROR",
            -1,
            "Dataset metadata",
            f"{TIMESTAMP_FIELD} must match the map preview timestamp",
        )


def validate_venue_consistency(
    records: Sequence[Any],
    issues: List[Issue],
    registry: Mapping[str, Mapping[str, Any]] | None = None,
) -> None:
    confirmed_registry = (
        registry
        if registry is not None
        else canonical_venue_registry(read_venue_aliases())
    )
    metadata_by_id: Dict[str, Tuple[str, str, str]] = {}
    name_by_acronym: Dict[str, Tuple[str, str]] = {}
    for index, record in enumerate(records):
        if not isinstance(record, dict):
            continue
        venue_id = clean_text(record.get("venue_id"))
        venue_name = clean_text(record.get("venue_name"))
        acronym = clean_text(record.get("venue_acronym"))
        identity = (
            venue_name,
            acronym,
            clean_text(record.get("venue_type")),
        )
        if venue_id and venue_id in metadata_by_id and metadata_by_id[venue_id] != identity:
            add_issue(
                issues,
                "ERROR",
                index,
                record_title(record),
                "venue_id has inconsistent canonical metadata",
            )
        elif venue_id:
            metadata_by_id[venue_id] = identity
        canonical = confirmed_registry.get(venue_id)
        if canonical is not None and identity != tuple(
            clean_text(canonical.get(field))
            for field in ("venue_name", "venue_acronym", "venue_type")
        ):
            add_issue(
                issues,
                "ERROR",
                index,
                record_title(record),
                "venue_id conflicts with the confirmed canonical registry",
            )
        venue_type = identity[2]
        venue_track = clean_text(record.get("venue_track"))
        if venue_type == "conference" and venue_track not in ALLOWED_VENUE_TRACKS:
            add_issue(
                issues,
                "ERROR",
                index,
                record_title(record),
                "conference venue requires a supported paper-level venue_track",
            )
        elif venue_type != "conference" and venue_track:
            add_issue(
                issues,
                "ERROR",
                index,
                record_title(record),
                "non-conference venue cannot carry a paper-level venue_track",
            )
        # Journal acronyms are the audited additions governed by the canonical
        # registry. Conference series can legitimately reuse one acronym across
        # separately curated yearly/edition-specific venue records.
        acronym_key = (
            normalized_text(acronym)
            if clean_text(record.get("venue_type")) == "journal"
            else ""
        )
        name_key = normalized_text(venue_name)
        previous = name_by_acronym.get(acronym_key) if acronym_key else None
        if previous and previous[1] != name_key:
            add_issue(
                issues,
                "ERROR",
                index,
                record_title(record),
                f"venue acronym collides with {previous[0]!r}",
            )
        elif acronym_key:
            name_by_acronym[acronym_key] = (venue_id, name_key)


def parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Validate public preview JSON before committing it."
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=DEFAULT_INPUT,
        help=f"Public preview JSON (default: {DEFAULT_INPUT}).",
    )
    parser.add_argument(
        "--paper-version-merges",
        type=Path,
        default=DEFAULT_PAPER_VERSION_MERGES_PATH,
        help=(
            "Confirmed paper-version merge CSV "
            f"(default: {DEFAULT_PAPER_VERSION_MERGES_PATH})."
        ),
    )
    parser.add_argument(
        "--paper-input",
        type=Path,
        default=DEFAULT_PAPER_INPUT,
        help=f"Paper-level public preview JSON (default: {DEFAULT_PAPER_INPUT}).",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Return a non-zero exit status when warnings are present.",
    )
    return parser.parse_args(argv)


def clean_text(value: Any) -> str:
    if value is None:
        return ""
    return " ".join(str(value).split())


def normalized_text(value: Any) -> str:
    return clean_text(value).casefold()


def author_name(value: Any) -> str:
    if isinstance(value, dict):
        return clean_text(
            value.get("name") or value.get("display_name") or value.get("author")
        )
    return clean_text(value)


def contains_object_object(value: Any) -> bool:
    if isinstance(value, dict):
        return any(contains_object_object(item) for item in value.values())
    if isinstance(value, list):
        return any(contains_object_object(item) for item in value)
    return "[object object]" in clean_text(value).casefold()


def normalized_author_name(value: Any) -> str:
    return canonical_name_key(value)


def is_bad_author_candidate(record: Any) -> bool:
    """Flag a mapped paper whose author list is still one unsplit long line."""
    if not isinstance(record, dict):
        return False
    authors = record.get("authors")
    affiliations = record.get("affiliations")
    if (
        not isinstance(authors, list)
        or len(authors) != 1
        or not isinstance(authors[0], dict)
        or not isinstance(affiliations, list)
        or len(affiliations) < 2
    ):
        return False
    author = authors[0]
    name = author_name(author)
    return (
        name.count(",") >= 2
        and author.get("affiliation_indices") == []
    )


def is_missing_value(value: Any) -> bool:
    return normalized_text(value) in MISSING_VALUE_STRINGS


def read_dataset(path: Path) -> Tuple[Dict[str, Any], List[Any]]:
    try:
        with path.open("r", encoding="utf-8") as handle:
            payload = json.load(handle)
    except OSError as error:
        raise ValidationInputError(f"Could not read {path}: {error}") from error
    except (json.JSONDecodeError, UnicodeDecodeError) as error:
        raise ValidationInputError(f"Invalid JSON in {path}: {error}") from error

    if isinstance(payload, list):
        return {}, payload
    if isinstance(payload, dict) and isinstance(payload.get("records"), list):
        metadata = payload.get("metadata")
        metadata = dict(metadata) if isinstance(metadata, dict) else {}
        for key in (
            "institution_aliases", "canonical_institution_search_index",
            "institution_id_redirects", "institution_hierarchy",
            "institution_search_relationships",
        ):
            if key in payload:
                metadata[key] = payload[key]
        return metadata, payload["records"]
    raise ValidationInputError(
        f"{path} must contain an array of records or an object with a records array."
    )


def parse_integer(value: Any) -> Optional[int]:
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return int(value) if math.isfinite(value) and value.is_integer() else None
    text = clean_text(value)
    if not re.fullmatch(r"[+-]?\d+", text):
        return None
    return int(text)


def parse_boolean(value: Any) -> Optional[bool]:
    if isinstance(value, bool):
        return value
    if isinstance(value, int) and value in {0, 1}:
        return bool(value)
    text = normalized_text(value)
    if text in {"1", "true", "yes", "y"}:
        return True
    if text in {"0", "false", "no", "n"}:
        return False
    return None


def record_title(record: Dict[str, Any]) -> str:
    title = clean_text(record.get("title"))
    return title if title and not is_missing_value(title) else "<untitled>"


def institution_name(record: Dict[str, Any]) -> str:
    # Current map exports use `institution`; accept `institution_name` too so
    # the validator remains compatible with both public record schemas.
    for field in ("institution_name", "institution"):
        value = clean_text(record.get(field))
        if value and not is_missing_value(value):
            return value
    return ""


def normalized_doi(value: Any) -> str:
    return re.sub(
        r"^https?://(?:dx\.)?doi\.org/",
        "",
        clean_text(value),
        flags=re.IGNORECASE,
    ).casefold()


def normalized_title(value: Any) -> str:
    normalized = re.sub(r"[^\w]+", " ", normalized_text(value))
    return " ".join(normalized.replace("_", " ").split())


def has_formal_publication_evidence(record: Dict[str, Any]) -> bool:
    venue = normalized_text(record.get("venue") or record.get("venue_name"))
    doi = normalized_doi(record.get("doi"))
    return bool(
        (doi and not doi.startswith("10.48550/arxiv."))
        or (
            venue
            and not re.search(r"\b(?:arxiv|pre[\s-]?print)\b", venue)
        )
    )


def is_preprint_only_record(record: Dict[str, Any]) -> bool:
    venue = normalized_text(record.get("venue") or record.get("venue_name"))
    publication_type = normalized_text(record.get("publication_type"))
    doi = normalized_doi(record.get("doi"))
    return not has_formal_publication_evidence(record) and bool(
        parse_boolean(record.get("is_arxiv_preprint")) is True
        or publication_type in {"preprint", "posted-content"}
        or re.search(r"\b(?:arxiv|pre[\s-]?print)\b", venue)
        or doi.startswith("10.48550/arxiv.")
    )


def is_formal_publication(record: Dict[str, Any]) -> bool:
    return has_formal_publication_evidence(record)


def paper_identity(record: Dict[str, Any]) -> Tuple[str, ...]:
    openalex_url = normalized_text(record.get("openalex_url")).rstrip("/")
    if openalex_url and not is_missing_value(openalex_url):
        return "openalex", openalex_url
    doi = normalized_doi(record.get("doi"))
    if doi and not is_missing_value(doi):
        return "doi", doi
    arxiv_id = normalized_text(record.get("arxiv_id"))
    if arxiv_id and not is_missing_value(arxiv_id):
        return "arxiv", arxiv_id
    paper_url = normalized_text(record.get("paper_url")).rstrip("/")
    if paper_url and not is_missing_value(paper_url):
        return "url", paper_url
    title = re.sub(
        r"[^a-z0-9]+", " ", normalized_text(record.get("title"))
    ).strip()
    year = clean_text(record.get("publication_year") or record.get("year"))
    return "title_year", title, year


def validate_preprint_version_duplicates(
    records: Sequence[Any],
    issues: List[Issue],
) -> None:
    """Reject preprint/formal pairs that would render as duplicate papers."""
    by_title: Dict[str, List[Tuple[int, Dict[str, Any]]]] = {}
    for index, record in enumerate(records):
        if not isinstance(record, dict):
            continue
        title_key = normalized_title(record.get("title"))
        if title_key:
            by_title.setdefault(title_key, []).append((index, record))

    for title_records in by_title.values():
        if not any(is_formal_publication(record) for _, record in title_records):
            continue
        for index, record in title_records:
            if is_preprint_only_record(record):
                add_issue(
                    issues,
                    "ERROR",
                    index,
                    record_title(record),
                    "preprint version duplicates a formal publication with the "
                    "same normalized title",
                )


def validate_duplicate_map_relationships(
    records: Sequence[Any],
    issues: List[Issue],
) -> None:
    """Reject repeated canonical public relationship identities."""
    seen: Dict[Tuple[Any, ...], int] = {}
    for index, record in enumerate(records):
        if not isinstance(record, dict):
            continue
        key = public_relationship_key(record)
        previous = seen.get(key)
        if previous is not None:
            add_issue(
                issues,
                "ERROR",
                index,
                record_title(record),
                "duplicate canonical paper/author/institution relationship "
                f"(first seen at record[{previous}])",
            )
        else:
            seen[key] = index


def validate_confirmed_version_merges(
    records: Sequence[Any],
    merge_rows: Sequence[Dict[str, str]],
    issues: List[Issue],
    *,
    paper_level: bool,
) -> None:
    """Reject confirmed duplicate leakage and missing canonical arXiv metadata."""
    for merge in active_confirmed_merges(merge_rows):
        for index, record in enumerate(records):
            if not isinstance(record, dict):
                continue
            if record_matches_merge_side(record, merge, "duplicate"):
                add_issue(
                    issues,
                    "ERROR",
                    index,
                    record_title(record),
                    "confirmed duplicate paper version leaked into public preview",
                )
        if not paper_level:
            continue
        canonical = [
            (index, record)
            for index, record in enumerate(records)
            if isinstance(record, dict)
            and record_matches_merge_side(record, merge, "canonical")
        ]
        if len(canonical) != 1:
            add_issue(
                issues,
                "ERROR",
                canonical[0][0] if canonical else -1,
                clean_text(merge.get("canonical_title")) or "<missing canonical>",
                "confirmed version merge must resolve to exactly one canonical paper",
            )
            continue
        index, record = canonical[0]
        expected_arxiv = normalized_text(merge.get("duplicate_arxiv_id"))
        if expected_arxiv and normalized_text(record.get("arxiv_id")) != expected_arxiv:
            add_issue(
                issues,
                "ERROR",
                index,
                record_title(record),
                "canonical paper is missing the confirmed duplicate arXiv ID",
            )


def validate_curated_affiliation_supersession(
    map_records: Sequence[Any],
    paper_records: Sequence[Any],
    issues: List[Issue],
) -> None:
    """Report automatic institutions superseded by confirmed author mappings."""
    paper_by_doi = {
        normalized_doi(record.get("doi")): record
        for record in paper_records
        if isinstance(record, dict) and normalized_doi(record.get("doi"))
    }
    for index, record in enumerate(map_records):
        if (
            not isinstance(record, dict)
            or normalized_text(record.get("source_database")) != "openalex"
        ):
            continue
        paper = paper_by_doi.get(normalized_doi(record.get("doi")))
        if not paper:
            continue
        mappings = [
            mapping
            for mapping in paper.get("curated_mappings") or []
            if isinstance(mapping, dict)
            and normalized_text(mapping.get("mapping_status")) == "active"
        ]
        curated_institutions = {
            normalized_text(mapping.get("institution"))
            for mapping in mappings
            if clean_text(mapping.get("institution"))
        }
        if normalized_text(institution_name(record)) in curated_institutions:
            continue
        record_author_ids = {
            normalized_text(value)
            for value in record.get("institution_author_ids") or []
            if clean_text(value)
        }
        record_authors = {
            normalized_author_name(value)
            for value in record.get("institution_authors") or []
            if author_name(value)
        }
        overlaps_confirmed_author = any(
            bool(
                record_author_ids
                & {
                    normalized_text(value)
                    for value in mapping.get("institution_author_ids") or []
                    if clean_text(value)
                }
            )
            or bool(
                record_authors
                & {
                    normalized_author_name(value)
                    for value in mapping.get("institution_authors") or []
                    if author_name(value)
                }
            )
            for mapping in mappings
        )
        if overlaps_confirmed_author:
            add_issue(
                issues,
                "WARNING",
                index,
                record_title(record),
                "stale public and curated institutions overlap for a confirmed author",
            )


def add_issue(
    issues: List[Issue],
    level: str,
    index: int,
    title: str,
    message: str,
) -> None:
    issues.append(Issue(level=level, index=index, title=title, message=message))


def validate_country_fields(index, record, issues, *, marker):
    """Validate map identities and their denormalized paper projections."""
    title = record_title(record)

    def check(site, where, require_code):
        if not isinstance(site, dict):
            return
        name, code = clean_text(site.get("country")), clean_text(site.get("country_code"))
        if not (name or code) and where != "map":
            return
        problem = country_identity_issue(name, code, require_code=require_code)
        if not problem:
            canonical = normalize_country_region(name, code, site.get("region"), site.get("region_code"))
            if name != canonical["country"] or (code and code != canonical["country_code"]):
                problem = "noncanonical country or region identity"
        if problem:
            add_issue(issues, "ERROR", index, title, f"{where}: {problem}")

    if marker:
        check(record, "map", True)
        check(record.get("current_institution"), "current institution", False)
    if isinstance(record.get("affiliations"), list):
        for item in record["affiliations"]:
            check(item, "affiliation", False)
    locations = record.get("aggregated_locations")
    if not isinstance(locations, list):
        return
    for site in locations:
        check(site, "aggregated location", True)
    for field, key in (("country", "aggregated_country_names"), ("country_code", "aggregated_country_codes")):
        expected = {clean_text(site[field]) for site in locations
                    if isinstance(site, dict) and site.get(field)}
        observed = record.get(key, [])
        if not isinstance(observed, list) or len(observed) != len(expected) or any(
            not isinstance(value, str) or value not in expected for value in observed
        ):
            add_issue(issues, "ERROR", index, title, f"{key} disagrees with aggregated locations")


def validate_paper_detail_schema(
    index: int,
    record: Dict[str, Any],
    issues: List[Issue],
    *,
    marker_record: bool,
) -> None:
    title = record_title(record)
    validate_country_fields(index, record, issues, marker=marker_record)
    affiliations = record.get("affiliations")
    if not isinstance(affiliations, list):
        add_issue(issues, "ERROR", index, title, "affiliations must be an array")
        affiliations = []
    valid_indices = set()
    for expected_index, affiliation in enumerate(affiliations, start=1):
        if not isinstance(affiliation, dict):
            add_issue(
                issues,
                "ERROR",
                index,
                title,
                "affiliation entries must be objects",
            )
            continue
        affiliation_index = parse_integer(affiliation.get("index"))
        if affiliation_index != expected_index:
            add_issue(
                issues,
                "ERROR",
                index,
                title,
                "affiliation indices must be consecutive and start at 1",
            )
        else:
            valid_indices.add(affiliation_index)
        if not clean_text(
            affiliation.get("name") or affiliation.get("canonical_name")
        ):
            add_issue(
                issues,
                "ERROR",
                index,
                title,
                f"affiliation {expected_index} has no name",
            )
        for field in ("institution_id", "country", "region"):
            if field not in affiliation:
                add_issue(
                    issues,
                    "ERROR",
                    index,
                    title,
                    f"affiliation {expected_index} is missing {field}",
                )

    authors = record.get("authors")
    if not isinstance(authors, list):
        add_issue(issues, "ERROR", index, title, "authors must be an array")
        return
    authors_text = record.get("authors_text")
    author_related_values = {
        key: value
        for key, value in record.items()
        if "author" in key.casefold()
    }
    if contains_object_object(author_related_values):
        add_issue(
            issues,
            "ERROR",
            index,
            title,
            "author-related fields contain [object Object]",
        )
    if authors_text is not None and not clean_text(authors_text):
        add_issue(
            issues,
            "ERROR",
            index,
            title,
            "authors_text must be a non-empty legacy display string",
        )
    if is_bad_author_candidate(record):
        add_issue(
            issues,
            "ERROR",
            index,
            title,
            "mapped multi-affiliation record has an unsplit author line",
        )
    for author in authors:
        if not isinstance(author, dict):
            add_issue(
                issues,
                "ERROR",
                index,
                title,
                "author entries must be objects",
            )
            continue
        name = author_name(author)
        if not name:
            add_issue(issues, "ERROR", index, title, "author name is missing")
        indices = author.get("affiliation_indices")
        if not isinstance(indices, list):
            add_issue(
                issues,
                "ERROR",
                index,
                title,
                f"author affiliation_indices must be an array: {name}",
            )
            continue
        invalid_indices = [
            value
            for value in indices
            if parse_integer(value) not in valid_indices
        ]
        if invalid_indices:
            add_issue(
                issues,
                "ERROR",
                index,
                title,
                f"author references unknown affiliation index: {name}",
            )
        parsed_indices = [parse_integer(value) for value in indices]
        if len(parsed_indices) != len(set(parsed_indices)):
            add_issue(
                issues,
                "ERROR",
                index,
                title,
                f"author has duplicate affiliation indices: {name}",
            )
        if not isinstance(author.get("is_current_marker_author"), bool):
            add_issue(
                issues,
                "ERROR",
                index,
                title,
                f"author is_current_marker_author must be boolean: {name}",
            )
        if not marker_record and author.get("is_current_marker_author") is True:
            add_issue(
                issues,
                "ERROR",
                index,
                title,
                "paper-level authors cannot be current marker authors",
            )

    stable_mappings = record.get("author_affiliation_indices")
    if not isinstance(stable_mappings, list):
        add_issue(
            issues,
            "ERROR",
            index,
            title,
            "author_affiliation_indices must be an array",
        )
        stable_mappings = []
    author_keys = {
        normalized_author_name(author)
        for author in authors
        if isinstance(author, dict) and author_name(author)
    }
    seen_mapping_authors = set()
    for mapping in stable_mappings:
        if not isinstance(mapping, dict):
            add_issue(
                issues,
                "ERROR",
                index,
                title,
                "author_affiliation_indices entries must be objects",
            )
            continue
        name = author_name(mapping)
        author_key = normalized_author_name(mapping)
        if not name or author_key not in author_keys:
            add_issue(
                issues,
                "ERROR",
                index,
                title,
                f"author mapping does not match exported author: {name or '<empty>'}",
            )
        if author_key in seen_mapping_authors:
            add_issue(
                issues,
                "ERROR",
                index,
                title,
                f"duplicate author mapping: {name}",
            )
        seen_mapping_authors.add(author_key)
        mapping_indices = mapping.get("indices")
        if not isinstance(mapping_indices, list):
            add_issue(
                issues,
                "ERROR",
                index,
                title,
                f"author mapping indices must be an array: {name}",
            )
            continue
        parsed_mapping_indices = [
            parse_integer(value) for value in mapping_indices
        ]
        if any(value not in valid_indices for value in parsed_mapping_indices):
            add_issue(
                issues,
                "ERROR",
                index,
                title,
                f"author mapping references unknown affiliation index: {name}",
            )
        if len(parsed_mapping_indices) != len(set(parsed_mapping_indices)):
            add_issue(
                issues,
                "ERROR",
                index,
                title,
                f"author mapping has duplicate affiliation indices: {name}",
            )
        if clean_text(mapping.get("source")) not in AUTHOR_MAPPING_SOURCES:
            add_issue(
                issues,
                "ERROR",
                index,
                title,
                f"author mapping has unknown source: {name}",
            )
        if not isinstance(mapping.get("fallback"), bool):
            add_issue(
                issues,
                "ERROR",
                index,
                title,
                f"author mapping fallback must be boolean: {name}",
            )

    current_institution = record.get("current_institution")
    if marker_record:
        if not isinstance(current_institution, dict):
            add_issue(
                issues,
                "ERROR",
                index,
                title,
                "marker current_institution must be an object",
            )
        elif parse_integer(current_institution.get("index")) not in valid_indices:
            add_issue(
                issues,
                "ERROR",
                index,
                title,
                "marker current_institution references an unknown affiliation",
            )
        else:
            current_index = parse_integer(current_institution.get("index"))
            current_affiliation = affiliations[current_index - 1]
            current_id = clean_text(current_institution.get("institution_id"))
            affiliation_id = clean_text(current_affiliation.get("institution_id"))
            current_name = normalized_text(
                current_institution.get("name")
                or current_institution.get("canonical_name")
            )
            affiliation_name = normalized_text(
                current_affiliation.get("name")
                or current_affiliation.get("canonical_name")
            )
            if (
                current_id
                and affiliation_id
                and current_id.casefold() != affiliation_id.casefold()
            ) or (
                not current_id
                and current_name != affiliation_name
            ):
                add_issue(
                    issues,
                    "ERROR",
                    index,
                    title,
                    "marker current institution does not match affiliation list",
                )
    elif current_institution is not None:
        add_issue(
            issues,
            "ERROR",
            index,
            title,
            "paper-level current_institution must be null",
        )


def validate_record(index: int, record: Any, issues: List[Issue]) -> None:
    if not isinstance(record, dict):
        add_issue(issues, "ERROR", index, "<non-object>", "record is not a JSON object")
        return
    validate_paper_detail_schema(index, record, issues, marker_record=True)
    validate_canonical_venue(index, record, issues)
    validate_institution_types(index, record, issues)

    title = record_title(record)
    for field, value in book_incompatibilities(record).items():
        add_issue(
            issues, "ERROR", index, title,
            f"book has incompatible {field}={clean_text(value)!r}",
        )
    publication_type = clean_text(record.get("publication_type"))
    if publication_type not in {"conference", "journal", "preprint", "book"}:
        add_issue(
            issues,
            "ERROR",
            index,
            title,
            "publication_type must be conference, journal, preprint, or book",
        )
    raw_title = clean_text(record.get("title"))
    if not raw_title:
        add_issue(issues, "ERROR", index, title, "title is missing or empty")
    elif is_missing_value(raw_title):
        add_issue(issues, "ERROR", index, title, "title contains a missing-value placeholder")
    elif paper_is_retracted(record):
        add_issue(
            issues,
            "ERROR",
            index,
            title,
            "retracted paper must not appear in public preview",
        )

    validate_taxonomy_record(record, issues, index, title)

    for field in ("preliminary_task",):
        value = normalized_text(record.get(field))
        if value in FORBIDDEN_LABELS:
            add_issue(
                issues,
                "ERROR",
                index,
                title,
                f"{field} contains forbidden legacy label: {value}",
            )

    institution = institution_name(record)
    if not institution:
        add_issue(
            issues,
            "ERROR",
            index,
            title,
            "institution_name/institution is missing or contains a missing-value placeholder",
        )
    for field in ("institution_name", "institution"):
        if (
            field in record
            and clean_text(record.get(field))
            and is_missing_value(record[field])
        ):
            add_issue(
                issues,
                "ERROR",
                index,
                title,
                f"{field} contains a missing-value placeholder",
            )

    normalized_location = normalize_country_region(
        record.get("country"),
        record.get("country_code"),
        record.get("region"),
        record.get("region_code"),
        record.get("raw_country") if "raw_country" in record else None,
        record.get("raw_country_code") if "raw_country_code" in record else None,
    )
    normalized_region_code = normalized_location["region_code"]
    if normalized_region_code in CHINA_REGION_BY_CODE:
        expected = {
            "country": "China",
            "country_code": "CN",
            "region": CHINA_REGION_BY_CODE[normalized_region_code],
            "region_code": normalized_region_code,
        }
        actual = {
            "country": clean_text(record.get("country")),
            "country_code": clean_text(record.get("country_code")).upper(),
            "region": clean_text(record.get("region")),
            "region_code": clean_text(record.get("region_code")).upper(),
        }
        if actual != expected:
            add_issue(
                issues,
                "ERROR",
                index,
                title,
                "regional location must use "
                f"country=China, country_code=CN, "
                f"region={expected['region']}, "
                f"region_code={expected['region_code']}",
            )

    for field, minimum, maximum in (
        ("latitude", -90.0, 90.0),
        ("longitude", -180.0, 180.0),
    ):
        value = record.get(field)
        try:
            coordinate = float(value)
        except (TypeError, ValueError):
            add_issue(
                issues,
                "ERROR",
                index,
                title,
                f"{field} is missing or not numeric",
            )
            continue
        if not math.isfinite(coordinate) or not minimum <= coordinate <= maximum:
            add_issue(
                issues,
                "ERROR",
                index,
                title,
                f"{field} must be between {minimum:g} and {maximum:g}",
            )

    year_value = record.get("publication_year")
    if is_missing_value(year_value):
        year_value = record.get("year")
    if is_missing_value(year_value):
        add_issue(issues, "ERROR", index, title, "publication_year/year is missing")
    elif parse_integer(year_value) is None:
        add_issue(
            issues,
            "ERROR",
            index,
            title,
            "publication_year/year is not parseable as an integer",
        )

    has_paper_link = any(
        not is_missing_value(record.get(field)) for field in PAPER_LINK_FIELDS
    )
    if not has_paper_link:
        add_issue(
            issues,
            "ERROR",
            index,
            title,
            f"no paper link identifier in {', '.join(PAPER_LINK_FIELDS)}",
        )

    if "needs_review" in record:
        needs_review = parse_boolean(record.get("needs_review"))
        if needs_review is True:
            add_issue(issues, "ERROR", index, title, "needs_review is true")
        elif needs_review is None:
            add_issue(
                issues,
                "WARNING",
                index,
                title,
                "needs_review is not a recognized boolean value",
            )

    if "resolution_confidence" in record and not is_missing_value(
        record.get("resolution_confidence")
    ):
        confidence = normalized_text(record.get("resolution_confidence"))
        if confidence in {"low", "unresolved"}:
            add_issue(
                issues,
                "ERROR",
                index,
                title,
                f"resolution_confidence is {confidence}",
            )
        elif confidence not in {"medium", "high"}:
            add_issue(
                issues,
                "WARNING",
                index,
                title,
                f"unrecognized resolution_confidence: {confidence}",
            )


def validate_paper_record(index: int, record: Any, issues: List[Issue]) -> None:
    if not isinstance(record, dict):
        add_issue(issues, "ERROR", index, "<non-object>", "record is not a JSON object")
        return
    validate_paper_detail_schema(index, record, issues, marker_record=False)
    validate_institution_types(index, record, issues)
    validate_canonical_venue(index, record, issues)

    title = record_title(record)
    for field, value in book_incompatibilities(record).items():
        add_issue(
            issues, "ERROR", index, title,
            f"book has incompatible {field}={clean_text(value)!r}",
        )
    publication_type = clean_text(record.get("publication_type"))
    if publication_type not in {"conference", "journal", "preprint", "book"}:
        add_issue(
            issues,
            "ERROR",
            index,
            title,
            "publication_type must be conference, journal, preprint, or book",
        )
    raw_title = clean_text(record.get("title"))
    if not raw_title or is_missing_value(raw_title):
        add_issue(issues, "ERROR", index, title, "title is missing or empty")
    elif paper_is_retracted(record):
        add_issue(
            issues,
            "ERROR",
            index,
            title,
            "retracted paper must not appear in public preview",
        )

    validate_taxonomy_record(record, issues, index, title)

    year_value = record.get("publication_year")
    if is_missing_value(year_value):
        year_value = record.get("year")
    if is_missing_value(year_value) or parse_integer(year_value) is None:
        add_issue(
            issues,
            "ERROR",
            index,
            title,
            "publication_year/year is missing or not parseable as an integer",
        )

    has_paper_link = any(
        not is_missing_value(record.get(field)) for field in PAPER_LINK_FIELDS
    )
    if not has_paper_link:
        add_issue(
            issues,
            "ERROR",
            index,
            title,
            f"no paper link identifier in {', '.join(PAPER_LINK_FIELDS)}",
        )

    for field in (
        "has_map_location",
        "missing_affiliation",
        "missing_coordinates",
        "needs_review",
    ):
        if parse_boolean(record.get(field)) is None:
            add_issue(
                issues,
                "ERROR",
                index,
                title,
                f"{field} is missing or not a recognized boolean value",
            )

    map_record_count = parse_integer(record.get("map_record_count"))
    if map_record_count is None or map_record_count < 0:
        add_issue(
            issues,
            "ERROR",
            index,
            title,
            "map_record_count is missing or not a non-negative integer",
        )
    else:
        has_map_location = parse_boolean(record.get("has_map_location"))
        if has_map_location is True and map_record_count < 1:
            add_issue(
                issues,
                "ERROR",
                index,
                title,
                "has_map_location=true requires map_record_count >= 1",
            )
        if has_map_location is False and map_record_count != 0:
            add_issue(
                issues,
                "ERROR",
                index,
                title,
                "has_map_location=false requires map_record_count=0",
            )

    coverage_status = normalized_text(record.get("coverage_status"))
    allowed_statuses = {
        "map_ready",
        "missing_affiliation",
        "missing_coordinates",
        "paper_only_review",
    }
    if coverage_status not in allowed_statuses:
        add_issue(
            issues,
            "ERROR",
            index,
            title,
            f"coverage_status must be one of {', '.join(sorted(allowed_statuses))}",
        )
    if parse_boolean(record.get("missing_affiliation")) is True:
        add_issue(
            issues,
            "WARNING",
            index,
            title,
            "public paper has no eligible author–institution mapping; markers "
            "and author affiliation numbers are unavailable",
        )
    for author in record.get("authors") or []:
        if isinstance(author, dict):
            for message in author_status_errors(author):
                add_issue(issues, "ERROR", index, title, message + ": " + author_name(author))
        if (
            record.get("affiliations")
            and isinstance(author, dict)
            and not author.get("affiliation_indices")
            and not is_non_institutional(author)
        ):
            add_issue(
                issues,
                "WARNING",
                index,
                title,
                f"author has no institution index: {author_name(author)}",
            )
    if "author_affiliation_counts" in record:
        counts = affiliation_counts(record.get("authors") or [])
        if counts != record["author_affiliation_counts"]:
            add_issue(issues, "ERROR", index, title, "author affiliation counts disagree with author states")
        complete = bool(record.get("authors")) and counts["unresolved"] == 0
        if record.get("affiliation_complete") is not complete:
            add_issue(issues, "ERROR", index, title, "affiliation_complete disagrees with author states")
    if record.get("affiliations") and not record.get("authors"):
        add_issue(
            issues,
            "WARNING",
            index,
            title,
            "paper has affiliations but no exported author roster",
        )


def print_summary(
    path: Path,
    records: Sequence[Any],
    issues: Sequence[Issue],
    *,
    paper_level: bool = False,
) -> None:
    object_records = [record for record in records if isinstance(record, dict)]
    unique_papers = {paper_identity(record) for record in object_records}
    unique_institutions = {
        institution_name(record).casefold()
        for record in object_records
        if institution_name(record)
    }
    errors = sum(issue.level == "ERROR" for issue in issues)
    warnings = sum(issue.level == "WARNING" for issue in issues)

    print(f"Public preview validation: {path}")
    print(f"Total records: {len(records)}")
    print(f"Unique papers: {len(unique_papers)}")
    if paper_level:
        with_locations = sum(
            parse_boolean(record.get("has_map_location")) is True
            for record in object_records
        )
        missing_affiliations = sum(
            parse_boolean(record.get("missing_affiliation")) is True
            for record in object_records
        )
        missing_coordinates = sum(
            parse_boolean(record.get("missing_coordinates")) is True
            for record in object_records
        )
        print(f"Papers with map locations: {with_locations}")
        print(f"Papers missing affiliations: {missing_affiliations}")
        print(f"Papers missing coordinates: {missing_coordinates}")
    else:
        print(f"Unique institutions: {len(unique_institutions)}")
    print(f"Errors: {errors}")
    print(f"Warnings: {warnings}")

    if issues:
        print("\nIssues:")
        for issue in issues:
            print(
                f"{issue.level} record[{issue.index}] "
                f"{issue.title!r}: {issue.message}"
            )


def validate_datasets(
    metadata: Dict[str, Any],
    records: Sequence[Any],
    paper_metadata: Dict[str, Any],
    paper_records: Sequence[Any],
    merge_rows: Sequence[Dict[str, Any]],
) -> Tuple[List[Issue], List[Issue]]:
    """Validate a proposed map/paper pair without reading or writing files."""
    issues: List[Issue] = []
    paper_issues: List[Issue] = []
    validate_export_metadata_pair(
        metadata, paper_metadata, issues, paper_issues
    )
    validate_venue_metadata(metadata, issues)
    for index, record in enumerate(records):
        validate_record(index, record, issues)
    validate_preprint_version_duplicates(records, issues)
    validate_duplicate_map_relationships(records, issues)
    validate_venue_consistency(records, issues)
    validate_approved_institution_display_names(metadata, records, issues)
    validate_confirmed_version_merges(
        records, merge_rows, issues, paper_level=False
    )
    validate_venue_metadata(paper_metadata, paper_issues)
    for index, record in enumerate(paper_records):
        validate_paper_record(index, record, paper_issues)
    validate_preprint_version_duplicates(paper_records, paper_issues)
    validate_venue_consistency(paper_records, paper_issues)
    validate_approved_institution_display_names(
        paper_metadata, paper_records, paper_issues
    )
    validate_confirmed_version_merges(
        paper_records, merge_rows, paper_issues, paper_level=True
    )
    return issues, paper_issues


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = parse_args(argv)
    try:
        metadata, records = read_dataset(args.input)
        paper_metadata, paper_records = read_dataset(args.paper_input)
        merge_rows = read_paper_version_merges(args.paper_version_merges)
    except (ValidationInputError, PaperVersionMergeError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 2

    issues, paper_issues = validate_datasets(
        metadata,
        records,
        paper_metadata,
        paper_records,
        merge_rows,
    )

    # Repository artifact checks belong after export/report generation, not in
    # validate_datasets(), which also validates an export before it is written.
    root = Path(__file__).resolve().parent.parent
    if (args.input.resolve() == (root / DEFAULT_INPUT).resolve()
            and args.paper_input.resolve() == (root / DEFAULT_PAPER_INPUT).resolve()):
        try:
            from .audit_key_paper_coverage import validate_artifacts
        except ImportError:
            from audit_key_paper_coverage import validate_artifacts
        for message in validate_artifacts(root):
            issues.append(Issue("ERROR", -1, "key-paper audit", message))

    print_summary(args.input, records, issues)
    print()
    print_summary(args.paper_input, paper_records, paper_issues, paper_level=True)
    errors = sum(issue.level == "ERROR" for issue in issues)
    warnings = sum(issue.level == "WARNING" for issue in issues)
    paper_errors = sum(issue.level == "ERROR" for issue in paper_issues)
    paper_warnings = sum(issue.level == "WARNING" for issue in paper_issues)
    failed = (
        errors > 0
        or paper_errors > 0
        or (args.strict and (warnings > 0 or paper_warnings > 0))
    )
    if failed:
        reason = "errors or warnings" if args.strict else "errors"
        print(f"\nValidation failed: publication data contains {reason}.")
        return 1

    print("\nValidation passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
