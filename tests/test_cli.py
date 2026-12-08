# Author: Thiago Rondon
"""Real command-line calls, real binary FIT files and private on-disk history."""

import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

from open_run_coach.data import CoachError, Store, canonical
from open_run_coach.synthetic import synthetic_activity

ROOT = Path(__file__).parents[1]


def cli(home, *args, success=True):
    env = os.environ.copy()
    env["PYTHONPATH"] = os.pathsep.join(filter(None, [str(ROOT / "src"), env.get("PYTHONPATH")]))
    result = subprocess.run(
        [sys.executable, "-m", "open_run_coach", "--home", str(home), *args],
        capture_output=True,
        text=True,
        env=env,
    )
    if success:
        assert result.returncode == 0, result.stderr
        return json.loads(result.stdout)
    assert result.returncode == 2, result.stdout + result.stderr
    assert "Traceback" not in result.stderr
    return json.loads(result.stderr)


def setup_profile(home):
    return cli(
        home,
        "onboarding",
        "--profile",
        str(ROOT / "examples/synthetic-profile.yaml"),
        "--as-of",
        "2026-12-07",
    )


def test_public_cli_complete_cycle_and_duplicate_import(tmp_path):
    home = tmp_path / "private"
    setup_profile(home)
    w = cli(home, "workout", "interval-400", "--date", "2026-12-07")
    assert Path(w["fit"]).is_file()
    assert cli(home, "validate-fit", w["fit"], "--expected", w["json"])["round_trip"]
    file = tmp_path / "activity.fit"
    file.write_bytes(synthetic_activity(w["workout"]))
    imported = cli(
        home,
        "import-activity",
        str(file),
        "--workout",
        w["workout"]["id"],
        "--utc-offset-minutes",
        "-180",
    )
    assert imported["duplicate"] is False
    assert cli(home, "import-activity", str(file), "--workout", w["workout"]["id"])["duplicate"]
    aid = imported["activity"]["id"]
    feedback = cli(home, "debrief", aid, "--rpe", "9", "--pain", "none", "--fatigue", "exhausted")
    assert feedback["decision"] == "reduce"
    next_w = cli(home, "workout", "recovery-run", "--date", "2026-12-09")
    assert next_w["workout"]["estimated_seconds"] == 960
    assert next_w["workout"]["reasons"]
    report = cli(home, "review", "--as-of", "2026-12-07")
    assert report["activities"] == 1 and report["adherence"] == 1
    plan = cli(home, "planning", "--start", "2026-12-16", "--weeks", "2")
    assert len(plan["fits"]) == 6
    assert all(Path(path).exists() for path in plan["fits"])
    assert cli(home, "ask", "Por que corro devagar?")["topic"] == "pace"
    assert len(list((home / "decisions").glob("*.json"))) == 1
    if os.name != "nt":
        assert home.stat().st_mode & 0o077 == 0
        assert Path(w["json"]).stat().st_mode & 0o077 == 0
        assert Path(w["fit"]).stat().st_mode & 0o077 == 0


def test_errors_are_actionable_and_do_not_mutate(tmp_path):
    home = tmp_path / "private"
    assert "Missing" in cli(home, "workout", "easy-run", success=False)["error"]
    assert not home.exists()
    setup_profile(home)
    assert (
        "exists"
        in cli(
            home,
            "onboarding",
            "--profile",
            str(ROOT / "examples/synthetic-profile.yaml"),
            success=False,
        )["error"]
    )
    cli(
        home,
        "workout",
        "interval-400",
        "--date",
        "2026-12-07",
        "--param",
        "repetitions=NaN",
        success=False,
    )
    cli(home, "workout", "easy-run", "--date", "2026-02-30", success=False)
    assert not (home / "planned-workouts").exists()
    w = cli(home, "workout", "easy-run", "--date", "2026-12-07")
    cli(home, "cancel-workout", w["workout"]["id"])
    assert not Path(w["json"]).exists()
    assert (home / "cancelled-workouts" / f"{w['workout']['id']}.json").exists()


def test_private_home_must_not_be_inside_checkout():
    with pytest.raises(CoachError, match="outside"):
        Store(ROOT / "athlete-data")
    with pytest.raises(CoachError):
        Store("/tmp/orc-unused").get("activities", "../../etc/passwd")
    with pytest.raises(CoachError):
        canonical({"value": float("inf")})


def test_no_private_raw_activity_or_gps_saved(tmp_path):
    home = tmp_path / "private"
    setup_profile(home)
    w = cli(home, "workout", "easy-run", "--date", "2026-12-07")
    file = tmp_path / "activity.fit"
    file.write_bytes(synthetic_activity(w["workout"]))
    cli(home, "import-activity", str(file))
    assert not any((home / "activities").glob("*.fit"))
    assert len(list((home / "activities").glob("*.json"))) == 1


def test_failed_plan_does_not_persist_partial_sessions(tmp_path):
    home = tmp_path / "private"
    setup_profile(home)
    cli(home, "planning", "--start", "2027-01-07", "--weeks", "4", success=False)
    assert not (home / "planned-workouts").exists()


def test_demo_missing_install_reports_recovery_without_traceback():
    # -S reproduces an interpreter unable to load the installed package/path file.
    env = {key: value for key, value in os.environ.items() if key != "PYTHONPATH"}
    result = subprocess.run(
        [sys.executable, "-S", str(ROOT / "scripts/demo.py")],
        capture_output=True,
        text=True,
        env=env,
    )
    assert result.returncode == 2
    assert "open_run_coach" in result.stderr
    assert "-m pip install" in result.stderr
    assert ".pth" in result.stderr
    assert "Traceback" not in result.stderr


def test_weekly_preferences_roadmap_refresh_and_offline_status(tmp_path):
    home = tmp_path / "private"
    setup_profile(home)
    prefs = tmp_path / "preferences.json"
    prefs.write_text(
        json.dumps(
            {
                "preferred_running_days": ["wednesday", "friday", "sunday"],
                "max_duration_minutes": {"wednesday": 40, "friday": 60, "sunday": None},
                "preferred_session_types": {
                    "wednesday": "intervals",
                    "friday": "easy",
                    "sunday": "long",
                },
            }
        )
    )
    cli(home, "preferences", "--file", str(prefs))
    assert cli(home, "doctor")["preferences"]["max_duration_minutes"]["wednesday"] == 40
    assert cli(home, "garmin", "status")["access_required"]
    first = cli(home, "planning", "--start", "2026-12-07", "--weeks", "10")
    assert first["plan"]["pending_sessions"]
    assert len(first["plan"]["workouts"]) + len(first["plan"]["pending_sessions"]) == 30
    second = cli(home, "planning", "--start", "2026-12-07", "--weeks", "10", "--refresh")
    assert first["plan"]["id"] == second["plan"]["id"]
    assert not (home / "integrations").exists()


def test_single_workout_honors_saved_weekday_time_limit(tmp_path):
    home = tmp_path / "private"
    setup_profile(home)
    prefs = tmp_path / "preferences.json"
    prefs.write_text(json.dumps({"max_duration_minutes": {"wednesday": 40}}))
    cli(home, "preferences", "--file", str(prefs))
    result = cli(home, "workout", "easy-run", "--date", "2026-12-09", "--param", "duration_s=3000")
    assert result["workout"]["estimated_seconds"] <= 2400
    assert any("available time" in reason for reason in result["workout"]["reasons"])
