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
