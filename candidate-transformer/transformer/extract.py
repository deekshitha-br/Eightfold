from __future__ import annotations

from .models import RawCandidate, SourceRecord, WarningEvent
from .normalize import normalize_date, normalize_email, normalize_name, normalize_phone, parse_location, split_skills


CSV_CONFIDENCE = 0.85
LINKEDIN_CONFIDENCE = 0.75


def extract_csv(record: SourceRecord, warnings: list[WarningEvent]) -> RawCandidate:
    row = record.payload
    candidate = RawCandidate(record.source, record.source_id, record.ingested_at)
    location = parse_location(row.get("location"))
    country = location.get("country")

    candidate.add("full_name", normalize_name(row.get("name")), "csv_column:name", CSV_CONFIDENCE)
    candidate.add("emails", normalize_email(row.get("email")), "csv_column:email", CSV_CONFIDENCE)
    candidate.add("phones", normalize_phone(row.get("phone"), country, warnings, record.source_id), "csv_column:phone", CSV_CONFIDENCE)
    candidate.add("location", location, "csv_column:location", CSV_CONFIDENCE)
    candidate.add("links.linkedin", row.get("linkedin_url"), "csv_column:linkedin_url", CSV_CONFIDENCE)
    candidate.add("skills", split_skills(row.get("skills")), "csv_column:skills", CSV_CONFIDENCE)
    start = normalize_date(row.get("start_date"), warnings, record.source_id)
    candidate.add(
        "experience",
        [{
            "company": row.get("current_company") or None,
            "title": row.get("title") or None,
            "start": start,
            "end": None,
            "summary": "",
        }],
        "csv_columns:current_company,title,start_date",
        CSV_CONFIDENCE,
    )
    return candidate


def extract_linkedin(record: SourceRecord, warnings: list[WarningEvent]) -> RawCandidate:
    payload = record.payload
    candidate = RawCandidate(record.source, record.source_id, record.ingested_at)
    if payload.get("blocked") or payload.get("error"):
        candidate.add("emails", normalize_email(payload.get("email")), "linkedin:email", LINKEDIN_CONFIDENCE)
        candidate.add("links.linkedin", payload.get("url"), "linkedin:url", LINKEDIN_CONFIDENCE)
        candidate.source_error = str(payload.get("error") or "profile_unavailable")
        warnings.append(WarningEvent("extract", f"LinkedIn source error: {candidate.source_error}", record.source_id))
        return candidate

    full_name = normalize_name(f"{payload.get('firstName', '')} {payload.get('lastName', '')}")
    location = parse_location(payload.get("location") or {})
    country = location.get("country")
    candidate.add("full_name", full_name, "linkedin:firstName,lastName", LINKEDIN_CONFIDENCE)
    candidate.add("headline", payload.get("headline"), "linkedin:headline", LINKEDIN_CONFIDENCE)
    candidate.add("location", location, "linkedin:location", LINKEDIN_CONFIDENCE)
    candidate.add("emails", normalize_email(payload.get("email")), "linkedin:email", LINKEDIN_CONFIDENCE)

    for phone in payload.get("phoneNumbers") or []:
        candidate.add("phones", normalize_phone(phone, country, warnings, record.source_id), "linkedin:phoneNumbers", LINKEDIN_CONFIDENCE)
    candidate.add("skills", split_skills(payload.get("skills")), "linkedin:skills", LINKEDIN_CONFIDENCE)

    positions = []
    for item in payload.get("positions") or []:
        positions.append({
            "company": item.get("company") or None,
            "title": item.get("title") or None,
            "start": normalize_date(item.get("start"), warnings, record.source_id),
            "end": normalize_date(item.get("end"), warnings, record.source_id),
            "summary": item.get("summary") or "",
        })
    candidate.add("experience", positions, "linkedin:positions", LINKEDIN_CONFIDENCE)

    educations = []
    for item in payload.get("educations") or []:
        educations.append({
            "institution": item.get("institution") or "",
            "degree": item.get("degree") or "",
            "field": item.get("field") or "",
            "end_year": str(item.get("end_year") or ""),
        })
    candidate.add("education", educations, "linkedin:educations", LINKEDIN_CONFIDENCE)
    return candidate


def extract_records(records: list[SourceRecord], warnings: list[WarningEvent]) -> list[RawCandidate]:
    extracted: list[RawCandidate] = []
    for record in records:
        if record.source == "csv":
            extracted.append(extract_csv(record, warnings))
        elif record.source == "linkedin":
            extracted.append(extract_linkedin(record, warnings))
        else:
            warnings.append(WarningEvent("extract", f"Unknown source type: {record.source}", record.source_id))
    return extracted
