from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

from .models import WarningEvent


CANONICAL_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": ["candidate_id", "full_name", "emails", "phones", "location", "links", "skills", "experience", "education", "provenance", "overall_confidence"],
    "properties": {
        "candidate_id": {"type": "string"},
        "full_name": {"type": ["string", "null"]},
        "emails": {"type": "array", "items": {"type": "string"}},
        "phones": {"type": "array", "items": {"type": "string"}},
        "location": {"type": "object"},
        "links": {"type": "object"},
        "headline": {"type": ["string", "null"]},
        "years_experience": {"type": ["number", "null"]},
        "skills": {"type": "array"},
        "experience": {"type": "array"},
        "education": {"type": "array"},
        "provenance": {"type": "array"},
        "overall_confidence": {"type": "number"},
    },
}


def load_config(path: str | Path) -> dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def validate_profile(profile: dict[str, Any], warnings: list[WarningEvent]) -> dict[str, Any]:
    validated = deepcopy(profile)
    validator = Draft202012Validator(CANONICAL_SCHEMA)
    errors = sorted(validator.iter_errors(validated), key=lambda error: list(error.path))
    for error in errors:
        path = list(error.path)
        field = str(path[0]) if path else "profile"
        warnings.append(WarningEvent("validate", f"{field} failed schema validation: {error.message}", validated.get("candidate_id")))
        if field in validated:
            validated[field] = None
    return validated


def project_profiles(profiles: list[dict[str, Any]], config: dict[str, Any], warnings: list[WarningEvent]) -> list[dict[str, Any]]:
    return [project_profile(validate_profile(profile, warnings), config, warnings) for profile in profiles]


def project_profile(profile: dict[str, Any], config: dict[str, Any], warnings: list[WarningEvent]) -> dict[str, Any]:
    output: dict[str, Any] = {}
    on_missing = config.get("on_missing", "null")
    for field_config in config.get("fields", []):
        path = field_config["path"]
        output_name = field_config.get("as", path)
        found, value = _resolve_path(profile, path)
        if found:
            output[output_name] = value
        elif on_missing == "null":
            output[output_name] = None
        elif on_missing == "error":
            warnings.append(WarningEvent("project", f"Missing required projection path: {path}", profile.get("candidate_id")))
            output[output_name] = None

    if not config.get("include_provenance", True):
        output.pop("provenance", None)
    if not config.get("include_confidence", True):
        output.pop("overall_confidence", None)
        for skill in output.get("skills", []) if isinstance(output.get("skills"), list) else []:
            if isinstance(skill, dict):
                skill.pop("confidence", None)
    return output


def _resolve_path(data: Any, path: str) -> tuple[bool, Any]:
    parts = path.split(".")
    current = data
    for part in parts:
        if part.endswith("[]"):
            key = part[:-2]
            if not isinstance(current, dict) or key not in current or not isinstance(current[key], list):
                return False, None
            rest = ".".join(parts[parts.index(part) + 1:])
            values = []
            for item in current[key]:
                if rest:
                    found, value = _resolve_path(item, rest)
                    if found:
                        values.append(value)
                else:
                    values.append(item)
            return True, values
        if "[" in part and part.endswith("]"):
            key, index_text = part[:-1].split("[", 1)
            if not isinstance(current, dict) or key not in current:
                return False, None
            try:
                current = current[key][int(index_text)]
            except (IndexError, ValueError, TypeError):
                return False, None
        else:
            if not isinstance(current, dict) or part not in current:
                return False, None
            current = current[part]
    return True, current
