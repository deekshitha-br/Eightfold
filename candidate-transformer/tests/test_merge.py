from transformer.merge import group_candidates, merge_candidates
from transformer.models import RawCandidate


def make_candidate(source, email=None, name="Maya Patel", city="San Francisco"):
    candidate = RawCandidate(source, f"{source}:{email or name}", "2026-06-29T00:00:00+00:00")
    candidate.add("full_name", name, "test:name", 0.85 if source == "csv" else 0.75)
    candidate.add("location", {"city": city, "region": None, "country": "US"}, "test:location", 0.85)
    if email:
        candidate.add("emails", email, "test:email", 0.85)
    return candidate


def test_matches_by_primary_email():
    groups = group_candidates([
        make_candidate("csv", "maya@example.com"),
        make_candidate("linkedin", "maya@example.com"),
    ])
    assert len(groups) == 1
    assert len(groups[0]) == 2


def test_fuzzy_name_city_fallback_matches_without_email():
    groups = group_candidates([
        make_candidate("csv", None, "Maya Patel", "San Francisco"),
        make_candidate("linkedin", None, "Maya  Patel", "San Francisco"),
    ])
    assert len(groups) == 1


def test_csv_scalar_wins_over_linkedin():
    csv = make_candidate("csv", "maya@example.com")
    linkedin = make_candidate("linkedin", "maya@example.com")
    csv.add("headline", "CSV headline", "csv:headline", 0.85)
    linkedin.add("headline", "LinkedIn headline", "linkedin:headline", 0.75)
    profiles, merged = merge_candidates([linkedin, csv], [])
    assert merged == 1
    assert profiles[0]["headline"] == "CSV headline"
