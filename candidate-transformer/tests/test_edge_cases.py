from pathlib import Path

from transformer.pipeline import run_pipeline


ROOT = Path(__file__).resolve().parents[1]


def test_pipeline_handles_samples_and_edge_cases():
    result = run_pipeline(
        ROOT / "samples" / "recruiter.csv",
        ROOT / "samples" / "linkedin_snapshot.json",
        ROOT / "samples" / "config_default.json",
    )
    assert len(result.profiles) == 5
    assert result.merged_groups == 3
    messages = [warning.message for warning in result.warnings]
    assert any("Malformed CSV row skipped" in message for message in messages)
    assert any("Date could not be parsed" in message for message in messages)
    assert any("LinkedIn source error" in message for message in messages)
    assert any("Conflicting current employer" in message for message in messages)


def test_custom_projection_renames_and_omits_provenance():
    result = run_pipeline(
        ROOT / "samples" / "recruiter.csv",
        ROOT / "samples" / "linkedin_snapshot.json",
        ROOT / "samples" / "config_custom.json",
    )
    first = result.profiles[0]
    assert "primary_email" in first
    assert "primary_phone_e164" in first
    assert "skill_names" in first
    assert "provenance" not in first
