from __future__ import annotations

import re
from datetime import datetime
from typing import Any

import phonenumbers
from dateutil import parser as date_parser

from .models import WarningEvent


SKILL_ALIASES = {
    "ml": "Machine Learning",
    "machine learning": "Machine Learning",
    "js": "JavaScript",
    "javascript": "JavaScript",
    "react.js": "React",
    "reactjs": "React",
    "ci/cd": "CI/CD",
    "aws": "AWS",
    "sql": "SQL",
}

COUNTRY_ALIASES = {
    "united states": "US",
    "usa": "US",
    "us": "US",
    "u.s.": "US",
    "india": "IN",
    "in": "IN",
    "united kingdom": "GB",
    "uk": "GB",
    "gb": "GB",
    "great britain": "GB",
}

REGION_BY_COUNTRY = {"US": "US", "IN": "IN", "GB": "GB"}


def normalize_name(value: str | None) -> str:
    return re.sub(r"\s+", " ", (value or "").strip()).title()


def normalize_email(value: str | None) -> str | None:
    if not value:
        return None
    email = value.strip().lower()
    return email if "@" in email else None


def normalize_country(value: str | None) -> str | None:
    if not value:
        return None
    cleaned = value.strip().lower()
    if cleaned in COUNTRY_ALIASES:
        return COUNTRY_ALIASES[cleaned]
    if len(value.strip()) == 2:
        return value.strip().upper()
    return None


def parse_location(value: Any) -> dict[str, str | None]:
    if isinstance(value, dict):
        country = normalize_country(value.get("country"))
        return {
            "city": value.get("city") or None,
            "region": value.get("region") or None,
            "country": country,
        }
    parts = [part.strip() for part in str(value or "").split(",") if part.strip()]
    city = parts[0] if parts else None
    region = parts[1] if len(parts) > 2 else None
    country = normalize_country(parts[-1]) if parts else None
    return {"city": city, "region": region, "country": country}


def normalize_phone(value: str | None, country: str | None, warnings: list[WarningEvent], source_id: str | None) -> str | None:
    if not value:
        return None
    raw = value.strip()
    regions = [REGION_BY_COUNTRY[country]] if country in REGION_BY_COUNTRY else [None, "US", "IN", "GB"]
    for region in regions:
        try:
            parsed = phonenumbers.parse(raw, region)
        except phonenumbers.NumberParseException:
            continue
        if phonenumbers.is_valid_number(parsed):
            return phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164)
    warnings.append(WarningEvent("normalize", f"Phone could not be normalized to E.164: {raw}", source_id))
    return None


def normalize_date(value: Any, warnings: list[WarningEvent], source_id: str | None) -> str | None:
    if value in (None, "", "Present", "present"):
        return None
    try:
        parsed = date_parser.parse(str(value), default=datetime(1900, 1, 1))
    except (ValueError, TypeError, OverflowError):
        warnings.append(WarningEvent("normalize", f"Date could not be parsed: {value}", source_id))
        return None
    return f"{parsed.year:04d}-{parsed.month:02d}"


def canonical_skill(value: str | None) -> str | None:
    if not value:
        return None
    cleaned = re.sub(r"\s+", " ", value.strip())
    return SKILL_ALIASES.get(cleaned.lower(), cleaned)


def split_skills(value: Any) -> list[str]:
    if isinstance(value, list):
        candidates = value
    else:
        candidates = re.split(r"[;,]", str(value or ""))
    result: list[str] = []
    seen: set[str] = set()
    for item in candidates:
        skill = canonical_skill(str(item))
        if skill and skill.lower() not in seen:
            seen.add(skill.lower())
            result.append(skill)
    return result
