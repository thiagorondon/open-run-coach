# Author: Thiago Rondon
"""Availability is a constraint, not a prescription to fill every available minute."""

from .data import CoachError

DAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")


def validate_preferences(value, profile=None):
    if not isinstance(value, dict):
        raise CoachError("Preferences must be a JSON/YAML object.")
    days = value.get("preferred_running_days", [])
    if (
        not isinstance(days, list)
        or days
        and (
            any(not isinstance(d, str) for d in days)
            or len(set(days)) != len(days)
            or not 2 <= len(days) <= 5
            or any(d not in DAYS for d in days)
        )
    ):
        raise CoachError("Choose 2–5 distinct running weekdays in English.")
    if profile and days and len(days) != profile["days_per_week"]:
        raise CoachError("Preferred weekdays must match profile days_per_week.")
    if not isinstance(value.get("max_duration_minutes", {}), dict) or not isinstance(
        value.get("preferred_session_types", {}), dict
    ):
        raise CoachError("Time limits and session types must be weekday-to-value objects.")
    for d, minutes in value.get("max_duration_minutes", {}).items():
        if d not in DAYS or (
            minutes is not None
            and (
                isinstance(minutes, bool)
                or not isinstance(minutes, (int, float))
                or not 5 <= minutes <= 240
            )
        ):
            raise CoachError("Available minutes must be null (unrestricted) or 5–240.")
    for d, kind in value.get("preferred_session_types", {}).items():
        if d not in DAYS or kind not in ("easy", "recovery", "intervals", "long", "run-walk"):
            raise CoachError("Unknown preferred weekday/session type.")
    return value


def get_preferences(store):
    path = store.path("athlete", "preferences")
    return (
        validate_preferences(store.get("athlete", "preferences"), store.profile())
        if path.exists()
        else {}
    )
