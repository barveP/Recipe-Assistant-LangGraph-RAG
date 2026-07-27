from query_parser import parse_request


def test_parses_plan_constraints_from_natural_language():
    request = parse_request(
        "Create a 5-day vegan meal plan under $14 per day without dairy or peanuts"
    )

    assert request.intent == "meal_plan"
    assert request.days == 5
    assert request.meal_types == ["breakfast", "lunch", "dinner"]
    assert request.profile.dietary_preferences == ["vegan"]
    assert set(request.profile.allergies) == {"dairy", "peanuts"}
    assert request.profile.daily_budget == 14


def test_explicit_profile_overrides_inferred_defaults():
    request = parse_request(
        "Find a quick dinner with chickpeas",
        {
            "allergies": ["sesame"],
            "daily_budget": 9,
            "calorie_target": 2100,
            "protein_target_g": 120,
        },
    )

    assert request.intent == "discover"
    assert request.meal_types == ["dinner"]
    assert request.profile.allergies == ["sesame"]
    assert request.profile.daily_budget == 9
    assert request.profile.calorie_target == 2100
    assert request.profile.protein_target_g == 120
