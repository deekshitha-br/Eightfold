from __future__ import annotations

import csv
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .models import SourceRecord, WarningEvent


REQUIRED_CSV_COLUMNS = {
    "name",
    "email",
    "phone",
    "current_company",
    "title",
    "location",
    "skills",
    "linkedin_url",
}

MANDATORY_CSV_VALUES = REQUIRED_CSV_COLUMNS - {"phone"}


def _timestamp() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def load_recruiter_csv(path: str | Path, warnings: list[WarningEvent]) -> list[SourceRecord]:
    records: list[SourceRecord] = []
    with Path(path).open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        missing = REQUIRED_CSV_COLUMNS - set(reader.fieldnames or [])
        if missing:
            warnings.append(WarningEvent("ingest", f"CSV missing columns: {sorted(missing)}"))
            return records

        for index, row in enumerate(reader, start=2):
            if any(key is None for key in row) or any(row.get(column) in (None, "") for column in MANDATORY_CSV_VALUES):
                warnings.append(WarningEvent("ingest", "Malformed CSV row skipped", f"csv:{index}"))
                continue
            source_id = f"csv:{index}:{row.get('email', '').strip().lower()}"
            records.append(SourceRecord("csv", source_id, _timestamp(), dict(row)))
    return records


def load_linkedin_json(path: str | Path, warnings: list[WarningEvent]) -> list[SourceRecord]:
    try:
        data: Any = json.loads(Path(path).read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        warnings.append(WarningEvent("ingest", f"LinkedIn JSON could not be parsed: {exc}"))
        return []

    if not isinstance(data, list):
        warnings.append(WarningEvent("ingest", "LinkedIn snapshot must be a list"))
        return []

    records: list[SourceRecord] = []
    for index, item in enumerate(data, start=1):
        if not isinstance(item, dict):
            warnings.append(WarningEvent("ingest", "LinkedIn item skipped because it is not an object", f"linkedin:{index}"))
            continue
        key = item.get("email") or item.get("url") or f"profile-{index}"
        records.append(SourceRecord("linkedin", f"linkedin:{index}:{key}", _timestamp(), item))
    return records
