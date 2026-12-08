# Author: Thiago Rondon
"""Synthetic activity fixture generator. Never used as evidence of a real completed run."""

from datetime import datetime, timedelta, timezone

from garmin_fit_sdk import Encoder

from .engine import day, expand_steps, step_estimates


def synthetic_activity(workout, *, step_indices=True, sport="running", distance_factor=1.0):
    encoder = Encoder()
    started = datetime.combine(day(workout["date"]), datetime.min.time(), timezone.utc) + timedelta(
        hours=12
    )
    encoder.write_mesg(
        {
            "mesg_num": 0,
            "type": "activity",
            "manufacturer": "development",
            "product": 0,
            "serial_number": 123,
            "time_created": started,
        }
    )
    elapsed, distance = 0, 0
    # Preserve original workout indices in repetitions, as real workout laps may do.
    original = []
    for index, step in enumerate(workout["steps"]):
        if step["kind"] == "repeat":
            original.extend(list(range(step["start"], index)) * (step["count"] - 1))
        else:
            original.append(index)
    for lap_index, (index, step) in enumerate(
        zip(original, expand_steps(workout["steps"]), strict=True)
    ):
        seconds, meters, _ = step_estimates(step)
        meters *= distance_factor
        lap_start = started + timedelta(seconds=elapsed)
        elapsed += seconds
        distance += meters
        lap = {
            "mesg_num": 19,
            "message_index": lap_index,
            "timestamp": started + timedelta(seconds=elapsed),
            "start_time": lap_start,
            "total_elapsed_time": seconds,
            "total_timer_time": seconds,
            "total_distance": meters,
            "avg_heart_rate": 145,
            "sport": sport,
            "lap_trigger": "session_end",
        }
        if step_indices:
            lap["wkt_step_index"] = index
        encoder.write_mesg(lap)
        encoder.write_mesg(
            {
                "mesg_num": 20,
                "timestamp": started + timedelta(seconds=elapsed),
                "distance": distance,
                "speed": meters / seconds,
                "heart_rate": 145,
            }
        )
    end = started + timedelta(seconds=elapsed)
    encoder.write_mesg(
        {
            "mesg_num": 18,
            "message_index": 0,
            "timestamp": end,
            "start_time": started,
            "sport": sport,
            "sub_sport": "generic",
            "total_elapsed_time": elapsed,
            "total_timer_time": elapsed,
            "total_distance": distance,
            "avg_heart_rate": 145,
            "first_lap_index": 0,
            "num_laps": len(original),
            "trigger": "activity_end",
        }
    )
    encoder.write_mesg(
        {
            "mesg_num": 34,
            "timestamp": end,
            "num_sessions": 1,
            "type": "manual",
            "event": "activity",
            "event_type": "stop",
            "total_timer_time": elapsed,
        }
    )
    return bytes(encoder.close())
