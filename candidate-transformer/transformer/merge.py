from __future__ import annotations

import hashlib
import re
from collections import defaultdict
from typing import Any

from rapidfuzz import fuzz

from .models import FieldValue, RawCandidate, WarningEvent
from .score import overall_confidence, score_field_sources, skill_confidences


SCALAR_FIELDS = ["full_name", "headline", "years_experience"]


def _dedupe(values: list[Any]) -> list[Any]:
    seen: set[str] = set()
    result: list[Any] = []
    for value in values:
        key = repr(value).lower()
        if key not in seen:
            seen.add(key)
            result.append(value)
    return result


def _flatten_values(candidate: RawCandidate, field: str) -> list[FieldValue]:
    return candidate.fields.get(field, [])


def _first(values: list[FieldValue]) -> FieldValue | None:
    if not values:
        return None
    return sorted(values, key=lambda item: (item.source != "csv", -_completeness(item.value)))[0]


def _completeness(value: Any) -> int:
    if isinstance(value, dict):
        return sum(1 for item in value.values() if item not in (None, "", [], {}))
    if isinstance(value, list):
        return sum(_completeness(item) for item in value)
    return 1 if value not in (None, "", [], {}) else 0


def _record_emails(candidate: RawCandidate) -> set[str]:
    return {fv.value for fv in candidate.fields.get("emails", []) if isinstance(fv.value, str)}


def _record_name_city(candidate: RawCandidate) -> tuple[str, str]:
    name = next((fv.value for fv in candidate.fields.get("full_name", []) if fv.value), "")
    city = ""
    for fv in candidate.fields.get("location", []):
        if isinstance(fv.value, dict) and fv.value.get("city"):
            city = str(fv.value["city"])
            break
    name_key = re.sub(r"[^a-z0-9]", "", name.lower())
    city_key = re.sub(r"[^a-z0-9]", "", city.lower())
    return name_key, city_key


def group_candidates(candidates: list[RawCandidate]) -> list[list[RawCandidate]]:
    groups: list[list[RawCandidate]] = []
    email_to_group: dict[str, int] = {}

    for candidate in candidates:
        emails = _record_emails(candidate)
        matched_index: int | None = None
        for email in emails:
            if email in email_to_group:
                matched_index = email_to_group[email]
                break

        if matched_index is None:
            name, city = _record_name_city(candidate)
            for index, group in enumerate(groups):
                group_name, group_city = _record_name_city(group[0])
                if city and city == group_city and fuzz.ratio(name, group_name) >= 90:
                    matched_index = index
                    break

        if matched_index is None:
            groups.append([candidate])
            matched_index = len(groups) - 1
        else:
            groups[matched_index].append(candidate)

        for email in emails:
            email_to_group[email] = matched_index
    return groups


def merge_candidates(candidates: list[RawCandidate], warnings: list[WarningEvent]) -> tuple[list[dict[str, Any]], int]:
    profiles = []
    merged_count = 0
    for group in group_candidates(candidates):
        if len(group) > 1:
            merged_count += 1
        profiles.append(_merge_group(group, warnings))
    profiles.sort(key=lambda profile: profile["candidate_id"])
    return profiles, merged_count


def _merge_group(group: list[RawCandidate], warnings: list[WarningEvent]) -> dict[str, Any]:
    field_sources: dict[str, list[tuple[Any, str, float]]] = defaultdict(list)
    provenance: list[dict[str, Any]] = []
    profile: dict[str, Any] = {
        "candidate_id": "",
        "full_name": None,
        "emails": [],
        "phones": [],
        "location": {"city": None, "region": None, "country": None},
        "links": {"linkedin": None, "github": None, "portfolio": None, "other": []},
        "headline": None,
        "years_experience": None,
        "skills": [],
        "experience": [],
        "education": [],
        "provenance": provenance,
        "overall_confidence": 0.0,
    }

    for candidate in group:
        if candidate.source_error:
            provenance.append({"field": "source_error", "source": candidate.source, "method": candidate.source_error})

    for field in ["full_name", "headline"]:
        values = [fv for candidate in group for fv in _flatten_values(candidate, field)]
        chosen = _first(values)
        if chosen:
            profile[field] = chosen.value
            field_sources[field].append((chosen.value, chosen.source, chosen.confidence))
            provenance.append({"field": field, "source": chosen.source, "method": chosen.method})

    _merge_unique_list(group, "emails", profile, field_sources, provenance)
    _merge_unique_list(group, "phones", profile, field_sources, provenance)
    _merge_location(group, profile, field_sources, provenance)
    _merge_links(group, profile, field_sources, provenance)
    _merge_skills(group, profile, field_sources, provenance)
    _merge_experience(group, profile, field_sources, provenance, warnings)
    _merge_list_objects(group, "education", profile, field_sources, provenance)

    match_key = profile["emails"][0] if profile["emails"] else f"{profile['full_name']}:{profile['location'].get('city')}"
    profile["candidate_id"] = hashlib.sha256(str(match_key).lower().encode("utf-8")).hexdigest()
    field_sources["candidate_id"].append((profile["candidate_id"], "system", 0.98))
    provenance.append({"field": "candidate_id", "source": "system", "method": "sha256(match_key)"})

    field_conf = score_field_sources(field_sources)
    for skill in profile["skills"]:
        skill["confidence"] = skill.pop("_confidence")
    profile["overall_confidence"] = overall_confidence(field_conf)
    return profile


def _merge_unique_list(group: list[RawCandidate], field: str, profile: dict[str, Any], field_sources: dict, provenance: list[dict[str, Any]]) -> None:
    values = []
    for candidate in group:
        for fv in candidate.fields.get(field, []):
            values.append(fv.value)
            field_sources[field].append((fv.value, fv.source, fv.confidence))
            provenance.append({"field": field, "source": fv.source, "method": fv.method})
    profile[field] = _dedupe(values)
    if len(values) != len(profile[field]):
        provenance.append({"field": field, "source": "system", "method": "duplicate_values_deduped"})


def _merge_location(group: list[RawCandidate], profile: dict[str, Any], field_sources: dict, provenance: list[dict[str, Any]]) -> None:
    values = [fv for candidate in group for fv in candidate.fields.get("location", [])]
    chosen = _first(values)
    if chosen and isinstance(chosen.value, dict):
        profile["location"] = {key: chosen.value.get(key) for key in ["city", "region", "country"]}
        field_sources["location"].append((chosen.value, chosen.source, chosen.confidence))
        provenance.append({"field": "location", "source": chosen.source, "method": chosen.method})


def _merge_links(group: list[RawCandidate], profile: dict[str, Any], field_sources: dict, provenance: list[dict[str, Any]]) -> None:
    linkedin_values = [fv for candidate in group for fv in candidate.fields.get("links.linkedin", [])]
    chosen = _first(linkedin_values)
    if chosen:
        profile["links"]["linkedin"] = chosen.value
        field_sources["links"].append((chosen.value, chosen.source, chosen.confidence))
        provenance.append({"field": "links.linkedin", "source": chosen.source, "method": chosen.method})


def _merge_skills(group: list[RawCandidate], profile: dict[str, Any], field_sources: dict, provenance: list[dict[str, Any]]) -> None:
    skill_sources: dict[str, list[tuple[str, float]]] = defaultdict(list)
    skill_order: list[str] = []
    for candidate in group:
        for fv in candidate.fields.get("skills", []):
            for skill in fv.value:
                if skill.lower() not in [item.lower() for item in skill_order]:
                    skill_order.append(skill)
                skill_sources[skill].append((fv.source, fv.confidence))
                field_sources["skills"].append((skill, fv.source, fv.confidence))
                provenance.append({"field": "skills", "source": fv.source, "method": fv.method})
    confidences = skill_confidences(skill_sources)
    profile["skills"] = [
        {"name": skill, "_confidence": confidences.get(skill, 0.0), "sources": sorted({source for source, _ in skill_sources[skill]})}
        for skill in skill_order
    ]


def _merge_experience(group: list[RawCandidate], profile: dict[str, Any], field_sources: dict, provenance: list[dict[str, Any]], warnings: list[WarningEvent]) -> None:
    items = []
    for candidate in group:
        for fv in candidate.fields.get("experience", []):
            for item in fv.value:
                items.append(item)
                field_sources["experience"].append((item, fv.source, fv.confidence))
                provenance.append({"field": "experience", "source": fv.source, "method": fv.method})
    profile["experience"] = _dedupe(items)

    companies = [item.get("company") for item in items if item.get("company")]
    if len({company.lower() for company in companies}) > 1:
        warnings.append(WarningEvent("merge", f"Conflicting current employer values: {companies}", None))
        provenance.append({"field": "experience.company", "source": "system", "method": f"conflict_alternatives={companies}"})


def _merge_list_objects(group: list[RawCandidate], field: str, profile: dict[str, Any], field_sources: dict, provenance: list[dict[str, Any]]) -> None:
    items = []
    for candidate in group:
        for fv in candidate.fields.get(field, []):
            for item in fv.value:
                items.append(item)
                field_sources[field].append((item, fv.source, fv.confidence))
                provenance.append({"field": field, "source": fv.source, "method": fv.method})
    profile[field] = _dedupe(items)
