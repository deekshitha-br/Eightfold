from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .extract import extract_records
from .ingest import load_linkedin_json, load_recruiter_csv
from .merge import merge_candidates
from .models import WarningEvent
from .project import load_config, project_profiles


@dataclass
class PipelineResult:
    profiles: list[dict[str, Any]]
    warnings: list[WarningEvent]
    candidates_processed: int
    merged_groups: int

    def summary(self) -> str:
        return (
            f"{self.candidates_processed} candidates processed, "
            f"{self.merged_groups} merged, "
            f"{len(self.warnings)} warnings"
        )


def run_pipeline(csv_path: str | Path, linkedin_path: str | Path, config_path: str | Path) -> PipelineResult:
    warnings: list[WarningEvent] = []
    source_records = []
    source_records.extend(load_recruiter_csv(csv_path, warnings))
    source_records.extend(load_linkedin_json(linkedin_path, warnings))
    raw_candidates = extract_records(source_records, warnings)
    merged_profiles, merged_groups = merge_candidates(raw_candidates, warnings)
    config = load_config(config_path)
    projected = project_profiles(merged_profiles, config, warnings)
    return PipelineResult(projected, warnings, len(projected), merged_groups)


def write_profiles(profiles: list[dict[str, Any]], output_path: str | Path) -> None:
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    temp_output = output.with_name(f".{output.name}.tmp")
    try:
        temp_output.write_text(json.dumps(profiles, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        temp_output.replace(output)
    except OSError:
        try:
            temp_output.unlink(missing_ok=True)
        finally:
            raise
