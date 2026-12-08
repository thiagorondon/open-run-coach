# Author: Thiago Rondon
"""Official Garmin SDK encoding + integrity AND semantic round-trip validation."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import hashlib
import math

from garmin_fit_sdk import Decoder, Encoder, Stream

from .data import CoachError, atomic_write, validate
from .engine import day, expand_steps

FIT_EPOCH = datetime(1989, 12, 31, tzinfo=timezone.utc)


def decode(data, *, raw=False):
    if not isinstance(data, (bytes, bytearray)) or len(data) > 50_000_000:
        raise CoachError("FIT input must be bytes and at most 50 MB.")
    try:
        # Integrity checks consume the stream. Decode from a NEW stream afterwards.
        if not Decoder(Stream.from_byte_array(data)).check_integrity():
            raise CoachError("FIT integrity/CRC/length check failed.")
        messages, errors = Decoder(Stream.from_byte_array(data)).read(
            expand_sub_fields=not raw, convert_datetimes_to_dates=not raw
        )
        if errors:
            raise CoachError("FIT decode failed: " + "; ".join(map(str, errors)))
        return messages
    except (ValueError, IndexError, TypeError, OverflowError) as exc:
        if isinstance(exc, CoachError):
            raise
        raise CoachError(f"Invalid FIT: {exc}") from exc


def workout_messages(workout):
    validate(workout, "workout")
    expand_steps(workout["steps"])
    stamp = int(
        (
            datetime.combine(day(workout["date"]), datetime.min.time(), timezone.utc) - FIT_EPOCH
        ).total_seconds()
    )
    serial = int(workout["id"][-8:], 16) or 1
    name = (workout["name"].encode("ascii", "ignore").decode()[:24] + " " + workout["id"][-6:])[:31]
    messages = [
        {
            "mesg_num": 0,
            "type": "workout",
            "manufacturer": "development",
            "product": 0,
            "serial_number": serial,
            "time_created": stamp,
            "product_name": "Open Run Coach",
        },
        {
            "mesg_num": 26,
            "sport": "running",
            "num_valid_steps": len(workout["steps"]),
            "wkt_name": name,
        },
    ]
    for index, s in enumerate(workout["steps"]):
        msg = {"mesg_num": 27, "message_index": index}
        if s["kind"] == "repeat":
            msg.update(
                duration_type="repeat_until_steps_cmplt",
                duration_value=s["start"],
                target_type="open",
                target_value=s["count"],
                intensity="active",
            )
        else:
            scale = 1000 if s["duration_type"] == "time" else 100
            msg.update(
                wkt_step_name=s["name"][:31],
                duration_type=s["duration_type"],
                duration_value=round(s["value"] * scale),
                intensity=s["intensity"],
                target_type="open",
                target_value=0,
            )
            if s["pace"]:
                pace = s["pace"]
                if not 0 < pace["fast_s_km"] <= pace["slow_s_km"]:
                    raise CoachError("Pace bounds must be positive, fast <= slow in seconds/km.")
                # Generic SDK encoder fields contain RAW FIT units for these subfields.
                msg.update(
                    target_type="speed",
                    custom_target_value_low=round(1_000_000 / pace["slow_s_km"]),
                    custom_target_value_high=round(1_000_000 / pace["fast_s_km"]),
                )
        messages.append(msg)
    return messages


def validate_workout_fit(data, expected=None):
    messages = decode(data, raw=True)
    ids, headers, steps = (
        messages.get(k, []) for k in ("file_id_mesgs", "workout_mesgs", "workout_step_mesgs")
    )
    if len(ids) != 1 or ids[0].get("type") != "workout" or len(headers) != 1:
        raise CoachError("Expected one FIT Workout file (type 5), not an activity/course.")
    if headers[0].get("sport") != "running" or headers[0].get("num_valid_steps") != len(steps):
        raise CoachError("Workout sport/step count mismatch.")
    if not 1 <= len(steps) <= 50:
        raise CoachError("Workout must contain 1 to 50 steps.")
    for index, s in enumerate(steps):
        if s.get("message_index") != index:
            raise CoachError("Workout indices must be contiguous and zero-based.")
        if s.get("duration_type") == "repeat_until_steps_cmplt":
            start, count = s.get("duration_value", -1), s.get("target_value", 0)
            if not 0 <= start < index or not 1 <= count <= 30:
                raise CoachError("Invalid repeat start/count.")
            if any(t["duration_type"] == "repeat_until_steps_cmplt" for t in steps[start:index]):
                raise CoachError("Nested repeats are unsupported.")
        elif s.get("duration_type") not in ("time", "distance") or s.get("duration_value", 0) <= 0:
            raise CoachError("Invalid time/distance step.")
        if s.get("target_type") == "speed":
            lo, hi = s.get("custom_target_value_low", 0), s.get("custom_target_value_high", 0)
            if s.get("target_value") != 0 or not 0 < lo <= hi:
                raise CoachError("Invalid custom speed target bounds/zone.")
        elif s.get("target_type") != "open":
            raise CoachError("Only open/custom speed targets are supported by this MVP.")
    if expected is not None:
        actual = [ids[0], headers[0], *steps]
        wanted = workout_messages(expected)
        if len(actual) != len(wanted):
            raise CoachError("Round-trip message count mismatch.")
        for want, got in zip(wanted, actual, strict=True):
            for key, value in want.items():
                if key != "mesg_num" and got.get(key) != value:
                    raise CoachError(
                        f"Round-trip mismatch for {key}: {got.get(key)!r} != {value!r}"
                    )
    return {
        "valid": True,
        "file_type": "workout",
        "steps": len(steps),
        "round_trip": expected is not None,
        "sha256": hashlib.sha256(data).hexdigest(),
    }


def encode_workout(workout):
    encoder = Encoder()
    for message in workout_messages(workout):
        encoder.write_mesg(message)
    data = bytes(encoder.close())
    validate_workout_fit(data, expected=workout)
    return data


def export_workout(workout, path):
    data = encode_workout(workout)
    atomic_write(path, data)
    return str(Path(path).resolve())


def positive(value, label, *, maximum=1e8):
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not math.isfinite(value)
        or not 0 < value <= maximum
    ):
        raise CoachError(f"Missing or invalid {label} in activity FIT.")
    return value


def import_activity(path, workout=None, *, utc_offset_minutes=0):
    data = Path(path).read_bytes()
    messages = decode(data)
    ids, sessions = messages.get("file_id_mesgs", []), messages.get("session_mesgs", [])
    if len(ids) != 1 or ids[0].get("type") != "activity":
        raise CoachError("Import requires a completed FIT Activity (type 4), not a Workout.")
    if len(sessions) != 1 or sessions[0].get("sport") != "running":
        raise CoachError(
            "MVP imports single-session running activities; multisport is unsupported."
        )
    session = sessions[0]
    distance = positive(session.get("total_distance"), "total_distance", maximum=500000)
    duration = positive(session.get("total_timer_time"), "total_timer_time", maximum=604800)
    started = session.get("start_time")
    if not isinstance(started, datetime):
        raise CoachError("Activity needs a valid start_time.")
    from datetime import timedelta

    local = started + timedelta(minutes=utc_offset_minutes)
    activity = {
        "id": "a-" + hashlib.sha256(data).hexdigest()[:16],
        "date": local.date().isoformat(),
        "start_utc": started.isoformat(),
        "utc_offset_minutes": utc_offset_minutes,
        "distance_m": round(distance, 2),
        "duration_s": round(duration, 3),
        "pace_s_km": round(duration / distance * 1000, 2),
        "avg_hr": session.get("avg_heart_rate"),
        "workout_id": None,
        "quality": False,
        "lap_comparison": [],
        "limitations": [
            "Lap averages do not measure time spent in pace range; no GPS coordinates retained."
        ],
    }
    laps = messages.get("lap_mesgs", [])
    activity["laps"] = [
        {
            k: lap[k]
            for k in ("wkt_step_index", "total_distance", "total_timer_time", "avg_heart_rate")
            if k in lap
        }
        for lap in laps
    ]
    if workout:
        if activity["date"] != workout["date"]:
            raise CoachError(
                "Activity local date differs from planned date. Check UTC offset and selected workout."
            )
        activity["workout_id"] = workout["id"]
        activity["quality"] = workout["quality"]
        activity["distance_ratio"] = round(distance / workout["estimated_meters"], 3)
        activity["duration_ratio"] = round(duration / workout["estimated_seconds"], 3)
        for lap in activity["laps"]:
            index = lap.get("wkt_step_index")
            if not isinstance(index, int) or not 0 <= index < len(workout["steps"]):
                continue
            step = workout["steps"][index]
            if step["kind"] != "step" or not step["pace"]:
                continue
            meters, seconds = lap.get("total_distance", 0), lap.get("total_timer_time", 0)
            if meters <= 0 or seconds <= 0:
                continue
            pace = seconds / meters * 1000
            target = step["pace"]
            status = (
                "too_fast"
                if pace < target["fast_s_km"]
                else "too_slow"
                if pace > target["slow_s_km"]
                else "in_range"
            )
            activity["lap_comparison"].append(
                {"step_index": index, "pace_s_km": round(pace, 2), "status": status}
            )
        if not activity["lap_comparison"]:
            activity["limitations"].append(
                "No usable wkt_step_index laps: per-interval adherence unavailable."
            )
        planned_indices = [i for i, step in enumerate(workout["steps"]) if step["kind"] == "step"]
        activity["observed_step_indices"] = sorted(
            {
                lap["wkt_step_index"]
                for lap in activity["laps"]
                if lap.get("wkt_step_index") in planned_indices
            }
        )
    return activity
