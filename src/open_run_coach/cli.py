# Author: Thiago Rondon
"""JSON-first CLI: stable output for people, tests and any agent runtime."""

from __future__ import annotations

import argparse
from datetime import date
import json
from pathlib import Path
import sys

from .data import CoachError, Store, atomic_write, canonical, catalog, load_file, validate
from .engine import (
    check_profile,
    check_schedule,
    commitments,
    create_workout,
    day,
    planning,
    limit_duration,
)
from .fit import encode_workout, import_activity, validate_workout_fit
from .reports import ask, debrief, review
from .preferences import get_preferences, validate_preferences
from .garmin_cli import add_commands, execute as garmin_execute


def parser():
    p = argparse.ArgumentParser(
        prog="orc", description="Open Run Coach — local/private Garmin FIT coaching"
    )
    p.add_argument("--home", help="Private directory OUTSIDE the repository (or ORC_HOME)")
    p.add_argument("--modules", help="Additional module directory with coaches/ and workouts/")
    s = p.add_subparsers(dest="command", required=True)
    s.add_parser("catalog", help="List coaches and workout modules")
    o = s.add_parser("onboarding", help="Interactive interview or validated profile YAML")
    o.add_argument("--profile", type=Path)
    o.add_argument(
        "--preferences", type=Path, help="Private weekday/time/session preferences YAML or JSON"
    )
    o.add_argument("--replace", action="store_true", help="Explicitly replace existing profile")
    o.add_argument("--as-of", default=date.today().isoformat())
    a = s.add_parser("ask", help="Bounded local knowledge base; bilingual output")
    a.add_argument("question", nargs="+")
    w = s.add_parser("workout", help="Generate, validate and persist one FIT workout")
    w.add_argument("template")
    w.add_argument("--date", default=date.today().isoformat())
    w.add_argument("--param", action="append", default=[], metavar="KEY=NUMBER")
    w.add_argument(
        "--output", type=Path, help="Optional extra export path (contains private paces)"
    )
    pl = s.add_parser(
        "planning", help="Plan 1–12 weeks; export only dates with a valid current baseline"
    )
    pl.add_argument("--start", required=True)
    pl.add_argument("--weeks", type=int, default=1)
    pl.add_argument(
        "--refresh",
        action="store_true",
        help="Replace only uncompleted reservations in this plan window; keep cancellation records for sync",
    )
    i = s.add_parser("import-activity", help="Import completed single-session running FIT")
    i.add_argument("file", type=Path)
    i.add_argument("--workout", help="Planned workout ID for manual matching")
    i.add_argument(
        "--utc-offset-minutes",
        type=int,
        default=0,
        help="Offset at the activity's location/date, e.g. -180 for Sao Paulo; default UTC",
    )
    d = s.add_parser("debrief", help="Record subjective feedback and a deterministic decision")
    d.add_argument("activity")
    d.add_argument("--rpe", type=int, required=True)
    d.add_argument("--pain", choices=["none", "mild", "moderate", "severe"], required=True)
    d.add_argument("--fatigue", choices=["fresh", "tired", "exhausted"], required=True)
    d.add_argument("--sleep-hours", type=float)
    d.add_argument("--notes", default="")
    rv = s.add_parser("review", help="Review actual imports and manually matched adherence")
    rv.add_argument("--days", type=int, default=30)
    rv.add_argument("--as-of", default=date.today().isoformat())
    v = s.add_parser(
        "validate-fit", help="Check CRC, workout semantics and optional exact round-trip"
    )
    v.add_argument("file", type=Path)
    v.add_argument("--expected", type=Path, help="Planned-workout JSON/YAML")
    cancel = s.add_parser(
        "cancel-workout", help="Cancel a future/uncompleted reservation; keep audit entry"
    )
    cancel.add_argument("id")
    pref = s.add_parser("preferences", help="Show or save private weekly availability")
    pref.add_argument("--file", type=Path)
    s.add_parser(
        "doctor", help="Check local profile, weekly availability and Garmin setup without network"
    )
    add_commands(s)
    return p


def interview(as_of):
    if not sys.stdin.isatty():
        raise CoachError("Interactive onboarding needs a terminal; otherwise pass --profile FILE.")

    def prompt(label, default=None):
        reply = input(f"{label}" + (f" [{default}]" if default is not None else "") + ": ").strip()
        return reply or default

    name = prompt("Nome / Name")
    age = int(prompt("Idade adulta / Adult age"))
    coach = prompt("Treinador: helena, alex, gabriel, victor, sofia, daniel", "helena")
    experience = prompt("Experiência / Experience: beginner|trained", "beginner")
    goal = prompt("Objetivo / Goal: 5k|10k|half-marathon|fitness", "fitness")
    days = int(prompt("Dias por semana / Days per week (2-5)", "3"))
    weekly = float(prompt("Km semanais médios nas últimas 4 semanas / Average weekly km"))
    longest = float(prompt("Maior corrida nos últimos 30 dias (metros) / Longest recent run (m)"))
    pain = prompt("Dor atual / Current pain: none|mild|moderate|severe", "none")
    perf = None
    if prompt("Tem 5 km recente? / Recent 5 km result? (yes/no)", "no").lower() in ("yes", "sim"):
        perf = {
            "distance_m": 5000,
            "time_s": float(prompt("Tempo em segundos / Time in seconds")),
            "date": prompt("Data do 5 km / 5 km date YYYY-MM-DD"),
        }
    profile = dict(
        schema_version=1,
        name=name,
        age=age,
        coach=coach,
        goal=goal,
        experience=experience,
        days_per_week=days,
        weekly_km=weekly,
        longest_run_m=longest,
        pain=pain,
        baseline_date=as_of,
        recent_5k=perf,
    )
    from .preferences import DAYS

    preferences = {}
    raw_days = prompt(
        "Dias da semana / Weekdays: 1=segunda/Monday ... 7=domingo/Sunday (comma-separated, optional)",
        "",
    )
    if raw_days:
        numbers = [int(n.strip()) for n in raw_days.split(",")]
        if any(not 1 <= n <= 7 for n in numbers):
            raise CoachError("Weekday numbers must be 1–7.")
        preferences = {
            "preferred_running_days": [DAYS[n - 1] for n in numbers],
            "max_duration_minutes": {},
            "preferred_session_types": {},
        }
        for weekday in preferences["preferred_running_days"]:
            minutes = prompt(
                f"{weekday}: minutos disponíveis / available minutes (Enter = unrestricted)", ""
            )
            preferences["max_duration_minutes"][weekday] = float(minutes) if minutes else None
            kind = prompt(f"{weekday}: easy|intervals|long|recovery|run-walk", "easy")
            preferences["preferred_session_types"][weekday] = kind
        validate_preferences(preferences, profile)
    return profile, preferences


def save_workout(store, workout, data):
    dest = store.root / "exports" / (workout["id"] + ".fit")
    atomic_write(dest, data)
    store.put("planned-workouts", workout["id"], workout)
    return {
        "workout": workout,
        "fit": str(dest),
        "json": str(store.path("planned-workouts", workout["id"])),
    }


def execute(args):
    if args.command == "catalog":
        return {
            "coaches": catalog("coaches", args.modules),
            "workouts": catalog("workouts", args.modules),
        }
    if args.command == "ask":
        return ask(" ".join(args.question))
    if args.command == "validate-fit":
        return validate_workout_fit(
            args.file.read_bytes(), load_file(args.expected) if args.expected else None
        )
    store = Store(args.home)
    if args.command == "doctor":
        from .garmin_auth import status

        exists = store.path("athlete", "profile").exists()
        return {
            "profile_ready": exists,
            "preferences": get_preferences(store) if exists else {},
            "pace_reference_available": bool(store.profile()["recent_5k"]) if exists else False,
            "garmin": status(store),
            "core_network_calls": False,
        }
    if args.command == "garmin":
        return garmin_execute(store, args)
    if args.command == "preferences":
        if args.file:
            value = validate_preferences(load_file(args.file), store.profile())
            store.put("athlete", "preferences", value)
        return {"preferences": get_preferences(store)}
    if args.command == "onboarding":
        if store.path("athlete", "profile").exists() and not args.replace:
            raise CoachError("Profile exists. Use --replace after reviewing updated baseline/pain.")
        if args.profile:
            raw_profile, interview_preferences = load_file(args.profile), None
        else:
            raw_profile, interview_preferences = interview(args.as_of)
        profile = validate(raw_profile, "athlete")
        # Retain truthful pain reports during onboarding; prescribing checks pain later.
        profile_check = {**profile, "pain": "none"}
        check_profile(profile_check, day(args.as_of))
        if profile["coach"] not in catalog("coaches", args.modules):
            raise CoachError("Unknown coach. Run catalog.")
        preferences = (
            validate_preferences(load_file(args.preferences), profile) if args.preferences else None
        )
        store.put("athlete", "profile", profile)
        if preferences is not None:
            store.put("athlete", "preferences", preferences)
        return {
            "profile": profile,
            "private_home": str(store.root),
            "next": "Ask about pace, generate a workout, or plan a week.",
        }
    if args.command == "workout":
        params = {}
        for pair in args.param:
            key, sep, value = pair.partition("=")
            if not sep or key in params:
                raise CoachError("Parameters need unique KEY=NUMBER pairs.")
            params[key] = float(value)
        profile = store.profile()
        w = create_workout(
            profile,
            args.template,
            args.date,
            feedback=store.all("feedback"),
            parameters=params,
            modules=args.modules,
        )
        from .preferences import DAYS

        limit = (
            get_preferences(store)
            .get("max_duration_minutes", {})
            .get(DAYS[day(args.date).weekday()])
        )
        if limit is not None:
            w = limit_duration(w, limit * 60)
        check_schedule(
            w, profile, commitments(store.all("planned-workouts"), store.all("activities"))
        )
        data = encode_workout(w)
        # Validate everything before any session is persisted.
        if args.output:
            atomic_write(args.output, data)
        return save_workout(store, w, data)
    if args.command == "planning":
        from datetime import timedelta

        start = day(args.start)
        end = start + timedelta(weeks=args.weeks)
        current = store.all("planned-workouts")
        activities = store.all("activities")
        completed = {a.get("workout_id") for a in activities}
        candidates = (
            [w for w in current if start <= day(w["date"]) < end and w["id"] not in completed]
            if args.refresh
            else []
        )
        remaining = [w for w in current if w not in candidates]
        plan = planning(
            store.profile(),
            args.start,
            args.weeks,
            feedback=store.all("feedback"),
            planned=remaining,
            activities=activities,
            modules=args.modules,
            preferences=get_preferences(store),
        )
        encoded = [encode_workout(w) for w in plan["workouts"]]
        generated = {w["id"] for w in plan["workouts"]}
        for old in candidates:
            if old["id"] not in generated:
                store.put("cancelled-workouts", old["id"], old)
                store.path("planned-workouts", old["id"]).unlink()
        paths = [
            save_workout(store, w, data)["fit"]
            for w, data in zip(plan["workouts"], encoded, strict=True)
        ]
        store.put("plans", plan["id"], plan)
        return {"plan": plan, "fits": paths}
    if args.command == "import-activity":
        if not -840 <= args.utc_offset_minutes <= 840:
            raise CoachError("UTC offset must be between -840 and 840 minutes.")
        w = store.get("planned-workouts", args.workout) if args.workout else None
        activity = import_activity(args.file, w, utc_offset_minutes=args.utc_offset_minutes)
        for a in store.all("activities"):
            same_session = a["id"] == activity["id"] or a["start_utc"] == activity["start_utc"]
            same_link = w and a.get("workout_id") == w["id"]
            if same_session:
                if a.get("workout_id") != activity.get("workout_id"):
                    raise CoachError(
                        "Already imported with a different/no workout link. Keep the original association."
                    )
                return {"activity": a, "duplicate": True}
            if same_link:
                raise CoachError("Workout is already linked to another activity.")
        store.put("activities", activity["id"], activity)
        return {"activity": activity, "duplicate": False}
    if args.command == "debrief":
        f = debrief(
            store.get("activities", args.activity),
            rpe=args.rpe,
            pain=args.pain,
            fatigue=args.fatigue,
            sleep_hours=args.sleep_hours,
            notes=args.notes,
        )
        store.put("feedback", args.activity, f)
        store.put(
            "decisions",
            f["id"],
            {
                "date": f["date"],
                "activity_id": f["activity_id"],
                "decision": f["decision"],
                "reason": f["reason"],
                "rule_type": "coach_heuristic",
            },
        )
        return f
    if args.command == "cancel-workout":
        w = store.get("planned-workouts", args.id)
        if any(a.get("workout_id") == args.id for a in store.all("activities")):
            raise CoachError("Completed workouts cannot be cancelled.")
        store.put("cancelled-workouts", args.id, w)
        store.path("planned-workouts", args.id).unlink()
        return {"cancelled": args.id}
    if args.command == "review":
        report = review(
            store.all("planned-workouts"),
            store.all("activities"),
            store.all("feedback"),
            as_of=args.as_of,
            days=args.days,
        )
        store.put("reviews", args.as_of, report)
        return report
    raise CoachError("Unknown command.")


def main(argv=None):
    try:
        args = parser().parse_args(argv)
        print(canonical(execute(args)), end="")
        return 0
    except (CoachError, OSError, ValueError, KeyError) as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2
    except (KeyboardInterrupt, EOFError):
        print('{"error": "Interview cancelled; profile not saved."}', file=sys.stderr)
        return 130
