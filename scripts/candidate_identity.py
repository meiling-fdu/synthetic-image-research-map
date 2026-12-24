"""Reviewed identity assignments for automatic markers without a curated mapping.

The mapping_replaced audit is the source of truth. Its mapping key is the
unchanged candidate record ID. The confirmation JSON freezes the source DOI
and site, independently of any later decision to confirm a location.
"""

import json
import math
import re


def candidate_scope(event):
    """Return the exact source scope, or None for a different audit workflow."""
    if event.get("evidence_source") != "publisher_candidate_affiliation":
        return None
    key = event.get("mapping_id", "")
    if not (
        event.get("action") == "mapping_replaced"
        and re.fullmatch(r"openalex-candidate-[0-9a-f]{16}", key)
        and event.get("previous_mapping_id") == key
        and event.get("paper_id")
        and event.get("previous_authors")
        and event["previous_authors"] == event.get("new_authors")
        and event.get("previous_institution_id") and event.get("institution_id")
        and event["institution_id"] != event["previous_institution_id"]
        and not event.get("previous_location_id")
        and event.get("evidence_url", "").startswith("https://")
    ):
        raise ValueError("Invalid candidate identity transition")
    scope = json.loads(event.get("confirmation_text") or "null")
    fields = {"doi", "country_code", "city", "latitude", "longitude"}
    if event.get("location_id"):
        # A site-qualified split must also authenticate the pre-split name.
        fields.add("institution")
    if (not isinstance(scope, dict)
            or set(scope) != fields
            or ("institution" in fields and not (
                isinstance(scope["institution"], str) and scope["institution"].strip()))
            or not all(isinstance(scope[k], str) and scope[k].strip()
                       for k in ("doi", "country_code", "city"))
            or not all(type(scope[k]) in (int, float) and math.isfinite(scope[k])
                       for k in ("latitude", "longitude"))):
        raise ValueError("Incomplete candidate identity scope")
    return scope


def reviewed_candidate_scope(event):
    """Validate an automatic credit removal, site selection or byline repair."""
    if event.get("evidence_source") != "publisher_candidate_review":
        return None
    key = event.get("mapping_id", "")
    old = event.get("previous_institution_id")
    authors = event.get("previous_authors", "").split("; ")
    if not (
        re.fullmatch(r"openalex-candidate-[0-9a-f]{16}", key)
        and key == event.get("previous_mapping_id")
        and event.get("paper_id") and old and all(authors)
        and not event.get("previous_location_id")
        and event.get("evidence_url", "").startswith("https://")
    ):
        raise ValueError("Invalid automatic relationship evidence")
    scope = json.loads(event.get("confirmation_text") or "null")
    fields = {"doi", "institution", "country_code", "city", "latitude", "longitude"}
    if not isinstance(scope, dict) or not all(
        isinstance(scope.get(k), str) and scope[k].strip()
        for k in ("doi", "country_code", "city", "institution")
    ) or not all(type(scope.get(k)) in (int, float) and math.isfinite(scope[k])
                 for k in ("latitude", "longitude")):
        raise ValueError("Incomplete automatic relationship scope")
    if event.get("action") == "mapping_removed":
        retained = scope.get("retained_id")
        if (event.get("institution_id") or event.get("new_authors") or event.get("location_id")
                or not isinstance(retained, str) or retained == key
                or not re.fullmatch(r"openalex-candidate-[0-9a-f]{16}", retained)):
            raise ValueError("Invalid automatic credit removal")
        fields.add("retained_id")
    elif event.get("action") == "mapping_replaced" and "reviewed_institution" in scope:
        # DOI-only, single-credit candidates have no curated paper or mapping ID.
        fields.update(("openalex_url", "reviewed_institution"))
        new = event.get("new_authors", "").split("; ")
        if (event["paper_id"] != "doi:" + scope["doi"]
                or not re.fullmatch(r"https://openalex[.]org/W[0-9]+", scope.get("openalex_url", ""))
                or not isinstance(scope["reviewed_institution"], str)
                or not scope["reviewed_institution"].strip()
                or not event.get("institution_id")
                or (old != event["institution_id"]) != bool(event.get("location_id"))
                or not all(name.strip() for name in new) or len(set(new)) != len(new)):
            raise ValueError("Invalid reviewed candidate roster")
    elif event.get("action") == "mapping_replaced" and event.get("institution_id") == old:
        if event.get("location_id"):
            if event["previous_authors"] != event.get("new_authors"):
                raise ValueError("Site change cannot change authors")
        else:
            fields.add("author_position")
            position = scope.get("author_position")
            new = event.get("new_authors", "").split("; ")
            if (type(position) is not int or position < 1 or len(authors) != len(new)
                    or not all(new) or sum(a != b for a, b in zip(authors, new)) != 1):
                raise ValueError("Expected one publisher byline correction")
    else:
        raise ValueError("Unsupported automatic relationship review")
    if set(scope) != fields:
        raise ValueError("Unexpected automatic relationship fields")
    return scope
