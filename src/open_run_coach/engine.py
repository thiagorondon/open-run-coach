# Author: Thiago Rondon
"""Deterministic heuristics. Scientific evidence informs, but does not validate, these rules."""

from __future__ import annotations

from copy import deepcopy
from datetime import date, timedelta

from .data import CoachError, catalog, digest, validate
from .preferences import DAYS, validate_preferences


def day(value):
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError) as exc:
        raise CoachError("Use a valid ISO date YYYY-MM-DD.") from exc


def check_profile(profile, on):
    validate(profile, "athlete")
    baseline = day(profile["baseline_date"])
    age = (on - baseline).days
    if not 0 <= age <= 30:
        raise CoachError(
            "Update onboarding: volume/longest-run baseline must be within the last 30 days."
        )
    if profile["longest_run_m"] > profile["weekly_km"] * 1000:
        raise CoachError("Longest run cannot exceed the reported weekly distance.")
    if profile["pain"] != "none":
        raise CoachError(
            "Pain reported: pause automatic training and assess symptoms before resuming."
        )
    if profile["recent_5k"]:
        if day(profile["recent_5k"]["date"]) > on:
            raise CoachError("5 km performance date is in the future.")


def pace_zones(profile, on):
    perf = profile["recent_5k"]
    if not perf or not 0 <= (on - day(perf["date"])).days <= 90:
        return {}
    base = perf["time_s"] / 5
    # Deliberately transparent heuristics, never labelled measured physiological thresholds.
    offsets = {
        "easy": (60, 120),
        "recovery": (90, 150),
        "steady": (35, 65),
        "threshold": (15, 35),
        "interval": (-10, 10),
        "race": (-5, 5),
    }
    return {
        z: {"fast_s_km": round(base + lo, 2), "slow_s_km": round(base + hi, 2)}
        for z, (lo, hi) in offsets.items()
    }


def adaptation(feedback, on):
    recent = [f for f in feedback if 0 <= (on - day(f["date"])).days <= 7]
    # A pain report stays blocking until a later explicit no-pain check-in.
    past = sorted(
        [f for f in feedback if day(f["date"]) <= on], key=lambda f: (f["date"], f["activity_id"])
    )
    if past and any(f["pain"] != "none" for f in past if f["date"] == past[-1]["date"]):
        raise CoachError(
            "Latest debrief reports pain. Reassess and record a no-pain check-in before training."
        )
    tired = any(
        f["rpe"] >= 8
        or f["fatigue"] == "exhausted"
        or (f.get("sleep_hours") is not None and f["sleep_hours"] < 6)
        for f in recent
    )
    return (
        (0.8, ["Recent high effort/fatigue/short sleep: reduce volume 20%; use easy training."])
        if tired
        else (1.0, [])
    )


def expand_steps(steps):
    expanded = []
    for index, step in enumerate(steps):
        if step["kind"] == "repeat":
            start = step["start"]
            if not 0 <= start < index or any(s["kind"] == "repeat" for s in steps[start:index]):
                raise CoachError("Nested or invalid repeat block.")
            expanded.extend(deepcopy(steps[start:index]) * (step["count"] - 1))
        else:
            expanded.append(step)
    return expanded


def step_estimates(step):
    pace = step["pace"]
    mid = (pace["fast_s_km"] + pace["slow_s_km"]) / 2 if pace else 480
    # Open steps cannot promise a real distance limit. 3 m/s is only a budgeting assumption.
    fast_speed = 1000 / pace["fast_s_km"] if pace else 3.0
    if step["duration_type"] == "distance":
        return step["value"] * mid / 1000, step["value"], step["value"]
    return step["value"], step["value"] * 1000 / mid, step["value"] * fast_speed


def totals(steps):
    sums = [sum(row[i] for row in map(step_estimates, expand_steps(steps))) for i in range(3)]
    return dict(
        zip(
            ["estimated_seconds", "estimated_meters", "distance_upper_m"],
            [round(v, 2) for v in sums],
            strict=True,
        )
    )


def create_workout(
    profile, template_id, on, *, feedback=(), parameters=None, modules=None, budget_m=None
):
    on = day(on) if isinstance(on, str) else on
    check_profile(profile, on)
    coaches, templates = catalog("coaches", modules), catalog("workouts", modules)
    if profile["coach"] not in coaches or template_id not in templates:
        raise CoachError("Unknown coach or workout module. Run catalog.")
    coach, template = coaches[profile["coach"]], templates[template_id]
    factor, reasons = adaptation(feedback, on)
    zones = pace_zones(profile, on)
    if template["quality"]:
        if profile["experience"] == "beginner" or coach["beginner_only_easy"]:
            raise CoachError(
                "Foundation/beginner profile: use easy-run or run-walk before quality sessions."
            )
        if not zones:
            raise CoachError("Quality sessions require a 5 km performance from the last 90 days.")
        if factor < 1:
            raise CoachError("Recovery check suggests easy training. Request recovery-run instead.")
    if not zones:
        reasons.append(
            "No recent 5k: easy steps use open target and conversational effort (RPE 2-4)."
        )
    supplied = parameters or {}
    if set(supplied) - set(template["parameters"]):
        raise CoachError("Unknown parameter for this workout module.")
    params = {}
    for key, spec in template["parameters"].items():
        value = supplied.get(key, spec["default"])
        if (
            isinstance(value, bool)
            or not isinstance(value, (float, int))
            or not spec["min"] <= value <= spec["max"]
        ):
            raise CoachError(f"{key} must be between {spec['min']} and {spec['max']}.")
        if key == "repetitions" and int(value) != value:
            raise CoachError("Repetitions must be an integer.")
        params[key] = value
    if template_id == "long-run" and "distance_m" not in supplied:
        params["distance_m"] = min(
            profile["longest_run_m"], profile["weekly_km"] * 1000 * coach["long_fraction"]
        )

    def resolve(v):
        if isinstance(v, str):
            if v[1:] not in params:
                raise CoachError(f"Undefined module parameter: {v}")
            return params[v[1:]]
        return v

    steps = []

    def append(raw):
        item = {
            **deepcopy(raw),
            "kind": "step",
            "value": resolve(raw["value"]),
            "pace": zones.get(raw["zone"]),
        }
        steps.append(item)

    for raw in template["steps"]:
        if "repeat" in raw:
            start = len(steps)
            count = resolve(raw["repeat"])
            if int(count) != count or not 1 <= count <= 30:
                raise CoachError("Repeat count must be an integer from 1 to 30.")
            for sub in raw["steps"]:
                append(sub)
            steps.append({"kind": "repeat", "start": start, "count": int(count)})
        else:
            append(raw)
    cap = min(profile["longest_run_m"] * 1.1, profile["weekly_km"] * 1000 * coach["volume_factor"])
    if budget_m is not None:
        cap = min(cap, budget_m)
    cap *= factor
    upper = totals(steps)["distance_upper_m"]
    if upper > cap or factor < 1:
        if template["quality"]:
            raise CoachError(
                "Session exceeds recent distance/budget. Choose fewer repetitions or an easy workout."
            )
        scale = min(factor, cap / upper)
        # Reduce both time and distance, preserving run/walk proportions and all loop semantics.
        for s in steps:
            if s["kind"] == "step":
                s["value"] = max(1, int(s["value"] * scale))
        reasons.append(
            "Easy duration/distance capped by recent longest run and available volume budget."
        )
    if totals(steps)["estimated_seconds"] < 300:
        raise CoachError(
            "Available budget is too small for a 5 minute session. Use fewer days or update baseline."
        )
    workout = {
        "schema_version": 1,
        "date": on.isoformat(),
        "name": template["name"],
        "template": template_id,
        "coach": coach["id"],
        "quality": template["quality"],
        "steps": steps,
        **totals(steps),
        "reasons": reasons,
        "parameters": params,
        "provenance": {
            "engine": "0.2.0",
            "decision_factor": factor,
            "profile_hash": digest(profile),
            "coach_hash": digest(coach),
            "template_hash": digest(template),
            "rule_type": "coach_heuristic",
            "evidence": template["evidence"],
        },
    }
    workout["id"] = "w-" + digest(workout)
    return validate(workout, "workout")


def commitments(planned, activities):
    """Replace completed reservations by actual distances, without double counting."""
    matched = {a.get("workout_id") for a in activities}
    result = [
        {"id": w["id"], "date": w["date"], "meters": w["distance_upper_m"], "quality": w["quality"]}
        for w in planned
        if w["id"] not in matched
    ]
    result.extend(
        {
            "id": a.get("workout_id") or a["id"],
            "date": a["date"],
            "meters": a["distance_m"],
            "quality": a.get("quality", False),
        }
        for a in activities
    )
    return result


def check_schedule(workout, profile, reserved):
    target = day(workout["date"])
    others = [r for r in reserved if r["id"] != workout["id"]]
    if any(day(r["date"]) == target for r in others):
        raise CoachError("A session already exists on this date. Cancel it before replacing.")
    if workout["quality"] and any(
        r["quality"] and abs((target - day(r["date"])).days) < 2 for r in others
    ):
        raise CoachError("Keep at least 48 hours between quality sessions (date-level check).")
    all_rows = others + [
        {
            "date": workout["date"],
            "meters": workout["distance_upper_m"],
            "quality": workout["quality"],
        }
    ]
    # Check every 7-day window containing the new session, including future reservations.
    for offset in range(7):
        start = target - timedelta(days=offset)
        window = [r for r in all_rows if 0 <= (day(r["date"]) - start).days < 7]
        if sum(r["meters"] for r in window) > profile["weekly_km"] * 1000 * 1.05:
            raise CoachError(
                "Rolling 7-day distance budget exceeded. Cancel/reduce a reserved session."
            )
        if sum(bool(r["quality"]) for r in window) > 1:
            raise CoachError("MVP allows at most one quality session per rolling 7 days.")


def planning(
    profile,
    start,
    weeks=1,
    *,
    feedback=(),
    planned=(),
    activities=(),
    modules=None,
    preferences=None,
):
    if not 1 <= weeks <= 12:
        raise CoachError("Plan 1 to 12 weeks; future weeks need a renewed baseline before export.")
    start = day(start)
    preferences = validate_preferences(preferences or {}, profile)
    check_profile(profile, start)
    coach = catalog("coaches", modules).get(profile["coach"])
    if coach is None:
        raise CoachError("Unknown coach.")
    factor, _ = adaptation(feedback, start)
    offsets = {2: [0, 4], 3: [0, 2, 5], 4: [0, 2, 4, 6], 5: [0, 1, 3, 4, 6]}[
        profile["days_per_week"]
    ]
    selected_days = preferences.get("preferred_running_days")
    if selected_days:
        offsets = sorted((DAYS.index(d) - start.weekday()) % 7 for d in selected_days)
    reserved = commitments(planned, activities)
    result = []
    pending = []
    for week in range(weeks):
        # No automatic weekly progression from uncompleted plans; week 4 is a lighter week.
        week_factor = 0.8 if week % 4 == 3 else 1
        budget = profile["weekly_km"] * 1000 * coach["volume_factor"] * week_factor
        long_budget = budget * coach["long_fraction"]
        regular_budget = (budget - long_budget) / (len(offsets) - 1)
        for index, offset in enumerate(offsets):
            on = start + timedelta(days=week * 7 + offset)
            completed_activity = next((a for a in activities if a["date"] == on.isoformat()), None)
            if completed_activity:
                original = next(
                    (p for p in planned if p["id"] == completed_activity.get("workout_id")), None
                )
                if original:
                    result.append(original)
                else:
                    pending.append(
                        {
                            "date": on.isoformat(),
                            "weekday": DAYS[on.weekday()],
                            "requested_session": "recorded activity",
                            "status": "already_completed",
                        }
                    )
                continue
            weekday = DAYS[on.weekday()]
            requested_kind = preferences.get("preferred_session_types", {}).get(weekday)
            if (on - day(profile["baseline_date"])).days > 30:
                pending.append(
                    {
                        "date": on.isoformat(),
                        "weekday": weekday,
                        "requested_session": requested_kind or "easy",
                        "status": "baseline_review_required",
                    }
                )
                continue
            quality_ok = (
                len(offsets) >= 3
                and (requested_kind == "intervals" if requested_kind else index == 0)
                and factor == 1
                and profile["experience"] == "trained"
                and not coach["beginner_only_easy"]
                and bool(pace_zones(profile, on))
            )
            template_id = coach["quality_template"] if quality_ok else "easy-run"
            if coach["beginner_only_easy"] or profile["experience"] == "beginner":
                template_id = "run-walk"
            if requested_kind in ("easy", "recovery", "run-walk"):
                template_id = {
                    "easy": "easy-run",
                    "recovery": "recovery-run",
                    "run-walk": "run-walk",
                }[requested_kind]
            is_long = requested_kind == "long" if requested_kind else index == len(offsets) - 1
            if is_long and profile["experience"] == "trained" and not coach["beginner_only_easy"]:
                template_id = "long-run"
            allocation = long_budget if is_long else regular_budget
            try:
                w = create_workout(
                    profile,
                    template_id,
                    on,
                    feedback=feedback,
                    modules=modules,
                    budget_m=allocation,
                )
            except CoachError as exc:
                if not quality_ok or "exceeds" not in str(exc):
                    raise
                # Quality must fit existing volume. Substitute easy rather than forcing more load.
                w = create_workout(
                    profile, "easy-run", on, feedback=feedback, modules=modules, budget_m=allocation
                )
                w["reasons"].append(
                    "Quality session did not fit the volume budget; substituted easy."
                )
                w["id"] = "w-" + digest({k: v for k, v in w.items() if k != "id"})
            limit = preferences.get("max_duration_minutes", {}).get(weekday)
            if limit is not None:
                try:
                    w = limit_duration(w, limit * 60)
                except CoachError:
                    if not w["quality"]:
                        raise
                    w = create_workout(
                        profile,
                        "easy-run",
                        on,
                        feedback=feedback,
                        modules=modules,
                        budget_m=allocation,
                        parameters={"duration_s": min(1800, limit * 60)},
                    )
                    w = limit_duration(w, limit * 60)
                    w["reasons"].append(
                        "Quality session did not fit the time budget; substituted easy."
                    )
                    w["id"] = "w-" + digest({k: v for k, v in w.items() if k != "id"})
            if requested_kind == "intervals" and not w["quality"]:
                w["reasons"].append(
                    "Interval preference replaced by easy training: reference, recovery or volume eligibility is not met."
                )
                w["id"] = "w-" + digest({k: v for k, v in w.items() if k != "id"})
            check_schedule(w, profile, reserved)
            reserved.append(
                {
                    "id": w["id"],
                    "date": w["date"],
                    "meters": w["distance_upper_m"],
                    "quality": w["quality"],
                }
            )
            result.append(w)
    return validate(
        {
            "id": "p-" + digest({"workouts": [w["id"] for w in result], "pending": pending}),
            "start": start.isoformat(),
            "weeks": weeks,
            "workouts": result,
            "pending_sessions": pending,
            "limitations": [
                "Future sessions after baseline expiry are placeholders, not exported workouts.",
                "Conservative microcycles; no race-date periodization or guaranteed intensity percentages.",
                "Dates represent sessions; 48-hour spacing needs actual time-of-day confirmation.",
            ],
        },
        "plan",
    )


def limit_duration(workout, seconds):
    """For distance steps, bound duration using the slow pace end. Open distance has no bound."""
    w = deepcopy(workout)

    def bound(step):
        if step["duration_type"] == "time":
            return step["value"]
        if not step["pace"]:
            return None
        return step["value"] * step["pace"]["slow_s_km"] / 1000

    values = [bound(s) for s in expand_steps(w["steps"])]
    if any(v is None for v in values):
        raise CoachError(
            "A time-limited session cannot use open-target distance steps; choose a time-based workout."
        )
    upper_seconds = sum(values)
    if upper_seconds > seconds:
        if w["quality"]:
            raise CoachError("Quality session exceeds available time; choose a shorter session.")
        for step in w["steps"]:
            if step["kind"] == "step":
                step["value"] = max(1, int(step["value"] * seconds / upper_seconds))
        w.update(totals(w["steps"]))
        if w["estimated_seconds"] < 300:
            raise CoachError("Time budget leaves less than 5 minutes.")
        w["reasons"].append(
            "Session shortened to fit available time, including warm-up and cool-down."
        )
        w["id"] = "w-" + digest({k: v for k, v in w.items() if k != "id"})
    return validate(w, "workout")
