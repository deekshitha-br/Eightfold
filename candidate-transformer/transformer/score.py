from __future__ import annotations

from collections import defaultdict
from typing import Any


FIELD_WEIGHTS = {
    "skills": 1.5,
    "experience": 1.5,
}


def corroborated_confidence(values: list[tuple[Any, str, float]]) -> float:
    if not values:
        return 0.0
    base = max(confidence for _, _, confidence in values)
    sources = {source for _, source, _ in values}
    return min(0.98, base + 0.05 * max(0, len(sources) - 1))


def score_field_sources(field_sources: dict[str, list[tuple[Any, str, float]]]) -> dict[str, float]:
    return {field: corroborated_confidence(values) for field, values in field_sources.items()}


def overall_confidence(field_confidence: dict[str, float]) -> float:
    if not field_confidence:
        return 0.0
    total_weight = 0.0
    weighted = 0.0
    for field, confidence in field_confidence.items():
        weight = FIELD_WEIGHTS.get(field, 1.0)
        total_weight += weight
        weighted += confidence * weight
    return round(weighted / total_weight, 3)


def skill_confidences(skill_sources: dict[str, list[tuple[str, float]]]) -> dict[str, float]:
    result: dict[str, float] = {}
    for skill, sources in skill_sources.items():
        grouped = [(skill, source, confidence) for source, confidence in sources]
        result[skill] = round(corroborated_confidence(grouped), 3)
    return result
