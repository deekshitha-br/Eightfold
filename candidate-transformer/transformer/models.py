from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class SourceRecord:
    source: str
    source_id: str
    ingested_at: str
    payload: dict[str, Any]


@dataclass
class FieldValue:
    value: Any
    source: str
    method: str
    confidence: float


@dataclass
class RawCandidate:
    source: str
    source_id: str
    ingested_at: str
    fields: dict[str, list[FieldValue]] = field(default_factory=dict)
    source_error: str | None = None

    def add(self, field_name: str, value: Any, method: str, confidence: float) -> None:
        if value is None or value == "" or value == [] or value == {}:
            return
        self.fields.setdefault(field_name, []).append(
            FieldValue(value=value, source=self.source, method=method, confidence=confidence)
        )


@dataclass
class WarningEvent:
    stage: str
    message: str
    source_id: str | None = None

    def as_dict(self) -> dict[str, str | None]:
        return {"stage": self.stage, "message": self.message, "source_id": self.source_id}
