# Author: Thiago Rondon
from copy import deepcopy

import pytest
import yaml

from open_run_coach.data import CoachError, catalog, validate
from open_run_coach.engine import (
    adaptation,
    check_schedule,
    commitments,
    create_workout,
    day,
    pace_zones,
    planning,
)
from open_run_coach.reports import debrief, review


def test_six_coaches_and_sixteen_templates():
    coaches, templates = catalog("coaches"), catalog("workouts")
    assert len(coaches) == 6
    assert len(templates) == 16
    for c in coaches.values():
        assert sum(c["distribution"].values()) == pytest.approx(1)
        assert c["quality_template"] in templates
        assert set(c["preferred_workouts"]) <= set(templates)


@pytest.mark.parametrize("coach", sorted(catalog("coaches")))
def test_coaches_plan_with_load_limits(profile, coach):
    profile["coach"] = coach
    plan = planning(profile, "2026-12-07", 4)
    assert len(plan["workouts"]) == 12
    assert all(w["distance_upper_m"] <= profile["longest_run_m"] * 1.1 for w in plan["workouts"])
    for week in range(4):
        ws = plan["workouts"][week * 3 : week * 3 + 3]
        assert sum(w["distance_upper_m"] for w in ws) <= profile["weekly_km"] * 1000
        assert sum(w["quality"] for w in ws) <= 1
    if coach == "daniel":
        assert all(w["template"] == "run-walk" for w in plan["workouts"])
    assert planning(profile, "2026-12-07", 4) == plan


@pytest.mark.parametrize("days", [2, 3, 4, 5])
def test_available_frequency_and_determinism(profile, days):
    profile["days_per_week"] = days
    assert len(planning(profile, "2026-12-07")["workouts"]) == days
    w = create_workout(profile, "interval-400", "2026-12-07")
    assert create_workout(profile, "interval-400", "2026-12-07") == w


def test_missing_or_stale_reference_has_no_invented_pace(profile):
    profile["recent_5k"] = None
    w = create_workout(profile, "easy-run", "2026-12-07")
    assert all(s.get("pace") is None for s in w["steps"])
    with pytest.raises(CoachError, match="5 km"):
        create_workout(profile, "interval-400", "2026-12-07")
    profile["recent_5k"] = dict(distance_m=5000, time_s=1500, date="2026-01-01")
    assert pace_zones(profile, day("2026-12-07")) == {}


@pytest.mark.parametrize(
    "change",
    [
        dict(pain="mild"),
        dict(experience="beginner"),
        dict(coach="daniel"),
        dict(baseline_date="2026-10-01"),
    ],
)
def test_quality_safety_gates(profile, change):
    profile.update(change)
    with pytest.raises(CoachError):
        create_workout(profile, "interval-400", "2026-12-07")


def test_feedback_changes_next_session_and_pain_stays_blocking(profile):
    activity = dict(id="a-test", date="2026-12-07", duration_s=1800)
    feedback = debrief(activity, rpe=9, pain="none", fatigue="exhausted", sleep_hours=5)
    regular = create_workout(profile, "recovery-run", "2026-12-09")
    adjusted = create_workout(profile, "recovery-run", "2026-12-09", feedback=[feedback])
    assert adjusted["estimated_seconds"] == regular["estimated_seconds"] * 0.8
    assert feedback["session_rpe_load"] == 270
    assert adjusted["reasons"]
    with pytest.raises(CoachError, match="Recovery"):
        create_workout(profile, "interval-400", "2026-12-09", feedback=[feedback])
    feedback["pain"] = "moderate"
    with pytest.raises(CoachError, match="pain"):
        adaptation([feedback], day("2026-12-20"))
    feedback["pain"] = "none"
    assert adaptation([feedback], day("2026-12-20"))[0] == 1


def test_load_repetition_and_schema_boundaries(profile):
    with pytest.raises(CoachError):
        create_workout(profile, "interval-400", "2026-12-07", parameters={"repetitions": 3.5})
    with pytest.raises(CoachError):
        create_workout(profile, "easy-run", "2026-12-07", parameters={"duration_s": float("nan")})
    with pytest.raises(CoachError):
        validate({**profile, "age": 12}, "athlete")
    with pytest.raises(CoachError):
        planning(profile, "2026-12-07", 13)
    profile["longest_run_m"] = 1000
    with pytest.raises(CoachError, match="exceeds"):
        create_workout(profile, "interval-400", "2026-12-07")
    easy = create_workout(profile, "easy-run", "2026-12-07")
    assert easy["distance_upper_m"] <= 1100


def test_rolling_budget_spacing_and_completed_dedup(profile):
    w = create_workout(profile, "interval-400", "2026-12-07")
    reserved = commitments([w], [])
    near = create_workout(profile, "interval-400", "2026-12-08")
    with pytest.raises(CoachError, match="48 hours"):
        check_schedule(near, profile, reserved)
    later = create_workout(profile, "interval-400", "2026-12-10")
    with pytest.raises(CoachError, match="one quality"):
        check_schedule(later, profile, reserved)
    act = dict(id="a-test", workout_id=w["id"], date=w["date"], distance_m=5000, quality=True)
    committed = commitments([w], [act])
    assert len(committed) == 1 and committed[0]["meters"] == 5000
    too_much = [{"id": "other", "date": "2026-12-08", "meters": 24000, "quality": False}]
    with pytest.raises(CoachError, match="budget"):
        check_schedule(w, profile, too_much)


def test_modules_extend_without_engine_edits(profile, tmp_path):
    root = tmp_path / "modules"
    (root / "workouts").mkdir(parents=True)
    custom = deepcopy(catalog("workouts")["easy-run"])
    custom["id"] = "community-easy"
    (root / "workouts/community.yaml").write_text(yaml.safe_dump(custom))
    assert (
        create_workout(profile, custom["id"], "2026-12-07", modules=root)["template"]
        == custom["id"]
    )
    custom["id"] = "easy-run"
    (root / "workouts/community.yaml").write_text(yaml.safe_dump(custom))
    with pytest.raises(CoachError, match="Duplicate"):
        catalog("workouts", root)


def test_review_unknown_and_linked_adherence(profile):
    report = review([], [], [], as_of="2026-12-07")
    assert report["adherence"] is None
    w = create_workout(profile, "easy-run", "2026-12-07")
    activity = dict(
        id="a-test", date=w["date"], distance_m=5000, duration_s=1800, workout_id=w["id"]
    )
    report = review([w], [activity], [], as_of="2026-12-07")
    assert report["adherence"] == 1
    assert report["distance_km"] == 5


def test_pain_on_latest_day_cannot_be_hidden_by_activity_id_order():
    pain = dict(date="2026-12-07", activity_id="a-001", pain="moderate", rpe=5, fatigue="tired")
    no_pain = dict(date="2026-12-07", activity_id="a-999", pain="none", rpe=5, fatigue="tired")
    with pytest.raises(CoachError, match="pain"):
        adaptation([pain, no_pain], day("2026-12-08"))
    no_pain["date"] = "2026-12-08"
    assert adaptation([pain, no_pain], day("2026-12-09"))[0] == 1
