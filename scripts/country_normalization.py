"""Shared country/region normalization for public map records."""

from __future__ import annotations

import re
import unicodedata
from typing import Any, Dict, Optional


CHINA_REGION_BY_CODE = {
    "HK": "Hong Kong",
    "MO": "Macau",
    "TW": "Taiwan",
}
CHINA_REGION_NAME_ALIASES = {
    "hong kong": "HK",
    "hong kong sar": "HK",
    "hong kong sar china": "HK",
    "hk": "HK",
    "macao": "MO",
    "macao sar": "MO",
    "macao sar china": "MO",
    "macau": "MO",
    "macau sar": "MO",
    "macau sar china": "MO",
    "mo": "MO",
    "taiwan": "TW",
    "taiwan province of china": "TW",
    "tw": "TW",
}

COUNTRY_NAME_BY_CODE = {
    "AE": "United Arab Emirates", "AT": "Austria", "AU": "Australia",
    "BD": "Bangladesh", "BG": "Bulgaria", "BR": "Brazil",
    "BE": "Belgium", "CA": "Canada", "CH": "Switzerland", "CN": "China",
    "CO": "Colombia", "CZ": "Czechia",
    "DE": "Germany", "DK": "Denmark", "DZ": "Algeria", "EG": "Egypt",
    "ES": "Spain", "FI": "Finland", "FR": "France", "GB": "United Kingdom", "GE": "Georgia",
    "GR": "Greece", "HR": "Croatia", "ID": "Indonesia", "IE": "Ireland",
    "IL": "Israel", "IN": "India", "IQ": "Iraq", "IR": "Iran",
    "IT": "Italy", "JO": "Jordan", "JP": "Japan", "KR": "South Korea",
    "HK": "Hong Kong", "LB": "Lebanon", "ME": "Montenegro",
    "MO": "Macau", "MT": "Malta", "MX": "Mexico",
    "MY": "Malaysia", "NL": "Netherlands", "NO": "Norway", "NP": "Nepal",
    "NZ": "New Zealand", "PK": "Pakistan", "PL": "Poland",
    "PT": "Portugal", "RU": "Russia", "SA": "Saudi Arabia",
    "SE": "Sweden", "SG": "Singapore", "SI": "Slovenia",
    "SK": "Slovakia", "SY": "Syria", "TH": "Thailand", "TR": "Turkey",
    "TW": "Taiwan", "UA": "Ukraine", "US": "United States",
    "VN": "Vietnam", "ZA": "South Africa",
}

ENGLISH_CITY_ALIASES = {
    "montreal": "Montreal",
}
ENGLISH_REGION_ALIASES = {
    "quebec": "Quebec",
    "trentino alto adige sudtirol": "Trentino-South Tyrol",
}


def clean_text(value: Any) -> str:
    if value is None:
        return ""
    return " ".join(str(value).split())


def normalized_location_name(value: Any) -> str:
    decomposed = unicodedata.normalize("NFKD", clean_text(value).casefold())
    without_marks = "".join(
        character for character in decomposed
        if unicodedata.category(character) != "Mn"
    )
    return " ".join(
        re.sub(r"[^\w]+", " ", without_marks, flags=re.UNICODE).split()
    )


_CODE_BY_NAME = {}
for _code, _name in COUNTRY_NAME_BY_CODE.items():
    _key = normalized_location_name(_name)
    # An ambiguous label must never choose whichever code was added last.
    _CODE_BY_NAME[_key] = "" if _key in _CODE_BY_NAME else _code


def country_code_for_name(country: Any) -> str:
    """Return an alpha-2 code for an unambiguous supported country name."""
    value = clean_text(country)
    if len(value) == 2 and value.isalpha():
        code = value.upper()
        if code in COUNTRY_NAME_BY_CODE:
            return code
    normalized = normalized_location_name(value)
    aliases = {
        "the netherlands": "NL",
        "great britain": "GB",
        "uk": "GB",
        "united states of america": "US",
        "usa": "US",
        "republic of korea": "KR",
        "south korea": "KR",
        "turkey": "TR",
        "turkiye": "TR",
    }
    if normalized in aliases:
        return aliases[normalized]
    return _CODE_BY_NAME.get(normalized, "")


def country_identity_issue(country: Any, code: Any, *, require_code: bool = True) -> str:
    """Check a structured identity without guessing from free text or coordinates."""
    name, code = clean_text(country), clean_text(code)
    if not code and require_code:
        return "missing country code"
    if code and code not in COUNTRY_NAME_BY_CODE:
        return f"unsupported country code {code!r}"
    inferred = country_code_for_name(name)
    if name and not inferred:
        return f"unrecognized country {name!r} requires review"
    if inferred and code and inferred != code:
        return f"country {name!r} contradicts country code {code!r}"
    return ""


def canonical_english_location_fields(record: Dict[str, Any]) -> Dict[str, str]:
    """Normalize persisted structured geographic fields to reviewed English forms."""
    result = {key: clean_text(value) for key, value in record.items()}
    city_key = normalized_location_name(result.get("city"))
    region_key = normalized_location_name(result.get("region"))
    if city_key in ENGLISH_CITY_ALIASES:
        result["city"] = ENGLISH_CITY_ALIASES[city_key]
    if region_key in ENGLISH_REGION_ALIASES:
        result["region"] = ENGLISH_REGION_ALIASES[region_key]

    code = clean_text(result.get("country_code")).upper()
    if not code:
        code = country_code_for_name(result.get("country"))
    # Geocoders may supply a localized label alongside a verified code.
    # Never overwrite a recognized, contradictory identity (e.g. Germany/GE).
    named_code = country_code_for_name(result.get("country"))
    if code in COUNTRY_NAME_BY_CODE and (not named_code or named_code == code):
        result["country_code"] = code
        result["country"] = COUNTRY_NAME_BY_CODE[code]
    return result


def public_country_name(country: Any, country_code: Any = "") -> str:
    """Return a concise country name without exposing a raw alpha-2 code."""
    country_text = clean_text(country)
    country_as_code = country_text.upper()
    if len(country_as_code) == 2 and country_as_code.isalpha():
        return COUNTRY_NAME_BY_CODE.get(country_code_for_name(country_text), "")
    if country_text:
        return COUNTRY_NAME_BY_CODE.get(country_code_for_name(country_text), country_text)
    return COUNTRY_NAME_BY_CODE.get(clean_text(country_code).upper(), "")


def public_location_display(
    region: Any, country: Any, country_code: Any = ""
) -> str:
    """Format a public institution location without including its city."""
    values = []
    for value in (clean_text(region), public_country_name(country, country_code)):
        normalized = normalized_location_name(value)
        if value and normalized not in {
            normalized_location_name(existing) for existing in values
        }:
            values.append(value)
    return ", ".join(values)


def normalize_country_region(
    country: Any,
    country_code: Any,
    region: Any = "",
    region_code: Any = "",
    raw_country: Optional[Any] = None,
    raw_country_code: Optional[Any] = None,
) -> Dict[str, str]:
    """Return canonical public location fields while retaining source values."""
    country_text = clean_text(country)
    country_code_source = clean_text(country_code)
    country_code_text = country_code_source.upper()
    region_text = clean_text(region)
    region_code_text = clean_text(region_code).upper()
    raw_country_text = (
        country_text if raw_country is None else clean_text(raw_country)
    )
    raw_country_code_text = (
        country_code_source
        if raw_country_code is None
        else clean_text(raw_country_code)
    )

    normalized_region_code = ""
    for code in (
        region_code_text,
        country_code_text,
        clean_text(raw_country_code_text).upper(),
    ):
        if code in CHINA_REGION_BY_CODE:
            normalized_region_code = code
            break

    if not normalized_region_code:
        for name in (region_text, country_text, raw_country_text):
            normalized_region_code = CHINA_REGION_NAME_ALIASES.get(
                normalized_location_name(name),
                "",
            )
            if normalized_region_code:
                break

    if normalized_region_code:
        return {
            "country": "China",
            "country_code": "CN",
            "region": CHINA_REGION_BY_CODE[normalized_region_code],
            "region_code": normalized_region_code,
            "raw_country": raw_country_text,
            "raw_country_code": raw_country_code_text,
        }

    # Only recover a missing code from consistent structured alpha-2 evidence.
    # Name-only affiliation details deliberately have an optional code.
    if not country_code_text:
        sources = {text.upper() for text in (country_text, raw_country_text, raw_country_code_text)
                   if text and text.upper() in COUNTRY_NAME_BY_CODE}
        if len(sources) == 1:
            candidate = next(iter(sources))
            if all(not text or country_code_for_name(text) == candidate
                   for text in (country_text, raw_country_text, raw_country_code_text)):
                country_code_text = candidate

    normalized_country = public_country_name(country_text, country_code_text)
    return {
        "country": normalized_country,
        "country_code": country_code_text,
        "region": region_text,
        "region_code": region_code_text,
        "raw_country": raw_country_text,
        "raw_country_code": raw_country_code_text,
    }
