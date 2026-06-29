from transformer.normalize import canonical_skill, normalize_country, normalize_date, normalize_email, normalize_phone, parse_location


def test_phone_normalizes_with_inferred_country():
    warnings = []
    assert normalize_phone("(415) 555-0198", "US", warnings, "row") == "+14155550198"
    assert warnings == []


def test_phone_returns_none_and_warns_when_unparseable():
    warnings = []
    assert normalize_phone("not-a-phone", None, warnings, "row") is None
    assert len(warnings) == 1


def test_dates_skills_country_and_email_are_normalized():
    warnings = []
    assert normalize_date("Jan 2020", warnings, "row") == "2020-01"
    assert normalize_date("not-a-date", warnings, "row") is None
    assert canonical_skill("ML") == "Machine Learning"
    assert canonical_skill("JS") == "JavaScript"
    assert normalize_country("United States") == "US"
    assert normalize_email("USER@Example.COM") == "user@example.com"
    assert parse_location("Bengaluru, Karnataka, IN") == {"city": "Bengaluru", "region": "Karnataka", "country": "IN"}
