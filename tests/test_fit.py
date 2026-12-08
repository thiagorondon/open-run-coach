# Author: Thiago Rondon
"""Verify binary semantics with Garmin SDK AND independently implemented fitdecode."""

import io

import fitdecode
from garmin_fit_sdk import Encoder
import pytest

from open_run_coach.data import CoachError, catalog
from open_run_coach.engine import create_workout, expand_steps
from open_run_coach.fit import (
    decode,
    encode_workout,
    import_activity,
    validate_workout_fit,
    workout_messages,
)
from open_run_coach.synthetic import synthetic_activity


@pytest.mark.parametrize("template", sorted(catalog("workouts")))
def test_every_module_round_trip(profile, template):
    profile["weekly_km"] = 90
    profile["longest_run_m"] = 30000
    w = create_workout(profile, template, "2026-12-07")
    data = encode_workout(w)
    assert validate_workout_fit(data, w)["round_trip"]
    assert encode_workout(w) == data
    with fitdecode.FitReader(io.BytesIO(data), check_crc=fitdecode.CrcCheck.RAISE) as reader:
        frames = [f for f in reader if isinstance(f, fitdecode.FitDataMessage)]
    assert next(f for f in frames if f.name == "file_id").get_value("type") == "workout"
    steps = [f for f in frames if f.name == "workout_step"]
    assert len(steps) == len(w["steps"])
    for frame, step in zip(steps, w["steps"], strict=True):
        if step["kind"] == "repeat":
            assert frame.get_value("duration_step") == step["start"]
            assert frame.get_value("repeat_steps") == step["count"]
        else:
            field = "duration_time" if step["duration_type"] == "time" else "duration_distance"
            assert frame.get_value(field) == pytest.approx(step["value"], abs=0.01)
            if step["pace"]:
                assert frame.get_value("custom_target_speed_low") == pytest.approx(
                    1000 / step["pace"]["slow_s_km"], abs=0.00051
                )
                assert frame.get_value("custom_target_speed_high") == pytest.approx(
                    1000 / step["pace"]["fast_s_km"], abs=0.00051
                )


def test_native_loop_and_pace_inversion(profile):
    w = create_workout(profile, "interval-400", "2026-12-07")
    decoded = decode(encode_workout(w))
    steps = decoded["workout_step_mesgs"]
    assert len(steps) == 5  # warmup, run, recovery, loop, cooldown (not unrolled)
    assert steps[3]["duration_step"] == 1
    assert steps[3]["repeat_steps"] == 4
    assert steps[1]["duration_distance"] == 400
    assert steps[0]["duration_time"] == 600
    assert steps[1]["custom_target_speed_low"] == pytest.approx(1000 / 310, abs=0.00051)
    assert steps[1]["custom_target_speed_high"] == pytest.approx(1000 / 290, abs=0.00051)
    assert len(expand_steps(w["steps"])) == 10


@pytest.mark.parametrize("mutation", ["crc", "truncated", "duration", "pace", "loop"])
def test_corrupt_or_semantically_wrong_fit_rejected(profile, mutation):
    w = create_workout(profile, "interval-400", "2026-12-07")
    data = encode_workout(w)
    if mutation == "crc":
        data = data[:-1] + bytes([data[-1] ^ 1])
    elif mutation == "truncated":
        data = data[:-10]
    else:
        messages = workout_messages(w)
        if mutation == "duration":
            messages[2]["duration_value"] = 600  # milliseconds mistaken for seconds
        elif mutation == "pace":
            messages[3]["custom_target_value_low"] = 100
        elif mutation == "loop":
            messages[5]["target_value"] = 3
        enc = Encoder()
        for m in messages:
            enc.write_mesg(m)
        data = bytes(enc.close())  # valid CRC, incorrect intended semantics
    with pytest.raises(CoachError):
        validate_workout_fit(data, w)


def test_import_activity_and_lap_matching(profile, tmp_path):
    w = create_workout(profile, "interval-400", "2026-12-07")
    path = tmp_path / "activity.fit"
    path.write_bytes(synthetic_activity(w))
    a = import_activity(path, w, utc_offset_minutes=-180)
    assert a["workout_id"] == w["id"]
    assert a["duration_ratio"] == pytest.approx(1, abs=0.001)
    assert a["distance_ratio"] == pytest.approx(1, abs=0.001)
    assert len([p for p in a["lap_comparison"] if p["step_index"] == 1]) == 4
    assert all(p["status"] == "in_range" for p in a["lap_comparison"])
    assert "position_lat" not in str(a)
    path.write_bytes(synthetic_activity(w, distance_factor=0.8))
    a = import_activity(path, w)
    assert any(p["status"] == "too_slow" for p in a["lap_comparison"])


def test_missing_lap_mapping_is_unknown(profile, tmp_path):
    w = create_workout(profile, "interval-400", "2026-12-07")
    path = tmp_path / "no-steps.fit"
    path.write_bytes(synthetic_activity(w, step_indices=False))
    a = import_activity(path, w)
    assert a["lap_comparison"] == []
    assert any("unavailable" in s for s in a["limitations"])


def test_wrong_file_types_and_sport(profile, tmp_path):
    w = create_workout(profile, "easy-run", "2026-12-07")
    path = tmp_path / "file.fit"
    path.write_bytes(encode_workout(w))
    with pytest.raises(CoachError, match="Activity"):
        import_activity(path)
    path.write_bytes(synthetic_activity(w, sport="cycling"))
    with pytest.raises(CoachError, match="running"):
        import_activity(path)
    with pytest.raises(CoachError, match="Workout"):
        validate_workout_fit(path.read_bytes())


def test_activity_date_offset(profile, tmp_path):
    w = create_workout(profile, "easy-run", "2026-12-07")
    path = tmp_path / "file.fit"
    path.write_bytes(synthetic_activity(w))  # noon UTC
    assert import_activity(path, utc_offset_minutes=-780)["date"] == "2026-12-06"
    with pytest.raises(CoachError, match="date"):
        import_activity(path, w, utc_offset_minutes=-780)
