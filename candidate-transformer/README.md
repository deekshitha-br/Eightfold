# Multi-Source Candidate Data Transformer

Production-oriented Python pipeline for normalizing candidate records from a recruiter CSV export and a LinkedIn JSON snapshot into canonical, explainable JSON profiles.

## Setup

```bash
pip install -r requirements.txt
```

## Run End-to-End

Default canonical output:

```bash
python cli.py \
  --csv samples/recruiter.csv \
  --linkedin samples/linkedin_snapshot.json \
  --config samples/config_default.json \
  --output output/profiles_default.json
```

Custom projected output:

```bash
python cli.py \
  --csv samples/recruiter.csv \
  --linkedin samples/linkedin_snapshot.json \
  --config samples/config_custom.json \
  --output output/profiles_custom.json
```

The CLI prints a summary in this format:

```text
5 candidates processed, 3 merged, 4 warnings
```

Warnings are logged as JSON lines and include malformed input, blocked LinkedIn profiles, date parse failures, phone normalization failures, and merge conflicts.

If the target drive is full, print JSON to stdout instead of writing a file:

```bash
python cli.py \
  --csv samples/recruiter.csv \
  --linkedin samples/linkedin_snapshot.json \
  --config samples/config_custom.json \
  --output -
```

## Run Tests

```bash
pytest tests/
```

## Example Default Output

```json
{
  "candidate_id": "sha256-match-key",
  "full_name": "Maya Patel",
  "emails": ["maya.patel@example.com"],
  "phones": ["+14155550198"],
  "location": {"city": "San Francisco", "region": "CA", "country": "US"},
  "links": {
    "linkedin": "https://linkedin.example.com/in/mayapatel",
    "github": null,
    "portfolio": null,
    "other": []
  },
  "headline": "ML engineer building ranking systems",
  "years_experience": null,
  "skills": [
    {"name": "Python", "confidence": 0.9, "sources": ["csv", "linkedin"]},
    {"name": "Machine Learning", "confidence": 0.9, "sources": ["csv", "linkedin"]}
  ],
  "experience": [
    {
      "company": "Acme AI",
      "title": "Machine Learning Engineer",
      "start": "2020-01",
      "end": null,
      "summary": ""
    },
    {
      "company": "Acme Research",
      "title": "Senior ML Engineer",
      "start": "2020-01",
      "end": null,
      "summary": "Built candidate matching models and feature pipelines."
    }
  ],
  "education": [
    {"institution": "Stanford University", "degree": "MS", "field": "Computer Science", "end_year": "2019"}
  ],
  "provenance": [
    {"field": "full_name", "source": "csv", "method": "csv_column:name"},
    {"field": "experience.company", "source": "system", "method": "conflict_alternatives=[...]"}
  ],
  "overall_confidence": 0.861
}
```

## Example Custom Output

```json
{
  "full_name": "Maya Patel",
  "primary_email": "maya.patel@example.com",
  "primary_phone_e164": "+14155550198",
  "skill_names": ["Python", "Machine Learning", "TensorFlow", "SQL", "Deep Learning"],
  "overall_confidence": 0.861
}
```

## Pipeline Stages

1. `ingest.py` loads CSV rows and LinkedIn JSON profiles independently, assigning source IDs and UTC ingestion timestamps.
2. `extract.py` maps source-specific columns and JSON fields into raw field bags with source tags and base confidence.
3. `normalize.py` canonicalizes phone numbers, dates, skills, countries, emails, names, and locations.
4. `merge.py` matches by email first, then fuzzy normalized name plus city, and applies deterministic conflict resolution.
5. `score.py` computes corroborated per-field confidence and weighted overall confidence.
6. `project.py` applies runtime JSON projection config, supports renames, missing-field behavior, and confidence/provenance toggles.
7. `pipeline.py` orchestrates the end-to-end run and keeps warnings non-fatal.

## Design Decisions and Assumptions

- CSV is treated as the structured source and wins scalar ties over LinkedIn.
- Skills, experience, education, emails, and phones are unioned and de-duplicated.
- Phone numbers without country codes are parsed using the candidate country first, then common fallback regions. If parsing fails, a warning is emitted and no invalid E.164 value is invented.
- LinkedIn blocked or missing profiles become warning-bearing source records; they do not crash the pipeline.
- Candidate IDs are deterministic SHA-256 hashes of the primary email, falling back to normalized name plus city.
- Validation is warning-first: invalid output fields are nulled where possible and processing continues.
- The implementation uses the requested libraries only: `phonenumbers`, `python-dateutil`, `rapidfuzz`, `jsonschema`, and `pytest`.
