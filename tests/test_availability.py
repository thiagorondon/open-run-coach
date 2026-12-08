# Author: Thiago Rondon
from datetime import date
import pytest
from open_run_coach.data import CoachError
from open_run_coach.engine import planning
from open_run_coach.preferences import validate_preferences

PREFS = {
    "preferred_running_days": ["wednesday", "friday", "sunday"],
    "preferred_session_types": {"wednesday": "intervals", "friday": "easy", "sunday": "long"},
    "max_duration_minutes": {"wednesday": 40, "friday": 60, "sunday": None},
}


def test_weekdays_time_limits_and_long_sunday(profile):
    plan = planning(profile, "2026-12-07", 3, preferences=PREFS)
    assert len(plan["workouts"]) == 9
    assert [date.fromisoformat(w["date"]).weekday() for w in plan["workouts"]] == [2, 4, 6] * 3
    assert all(w["estimated_seconds"] <= 2400 for w in plan["workouts"][::3])
    assert all(w["template"] == "long-run" for w in plan["workouts"][2::3])


def test_unavailable_reference_substitutes_easy_and_explains(profile):
    profile["recent_5k"] = None
    plan = planning(profile, "2026-12-07", 1, preferences=PREFS)
    assert plan["workouts"][0]["template"] == "easy-run"
    assert any("reference" in r for r in plan["workouts"][0]["reasons"])


def test_short_wednesday_does_not_shrink_quality_intensity(profile):
    prefs = {**PREFS, "max_duration_minutes": {"wednesday": 10, "friday": 60, "sunday": None}}
    plan = planning(profile, "2026-12-07", 1, preferences=prefs)
    assert plan["workouts"][0]["estimated_seconds"] <= 600
    assert plan["workouts"][0]["quality"] is False


def test_ten_week_roadmap_does_not_invent_future_baseline(profile):
    plan = planning(profile, "2026-12-07", 10, preferences=PREFS)
    assert len(plan["workouts"]) + len(plan["pending_sessions"]) == 30
    assert plan["pending_sessions"]
    assert all(
        (date.fromisoformat(w["date"]) - date(2026, 12, 7)).days <= 30 for w in plan["workouts"]
    )
    assert all(p["status"] == "baseline_review_required" for p in plan["pending_sessions"])


@pytest.mark.parametrize(
    "prefs",
    [
        {"preferred_running_days": ["sunday", "sunday"]},
        {"preferred_running_days": ["friday", "sunday"]},
        {"max_duration_minutes": {"wednesday": float("nan")}},
        {"preferred_session_types": {"wednesday": "sprint-max"}},
    ],
)
def test_invalid_availability_rejected(profile, prefs):
    with pytest.raises(CoachError):
        validate_preferences(prefs, profile)
