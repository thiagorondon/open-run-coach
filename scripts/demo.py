#!/usr/bin/env python3
# Author: Thiago Rondon
"""Execute the public CLI end to end with synthetic data in a fresh private directory."""

import argparse
from datetime import date
import json
from pathlib import Path
import subprocess
import sys
import tempfile

try:
    from open_run_coach.synthetic import synthetic_activity
    import yaml
except ModuleNotFoundError as exc:
    project = Path(__file__).resolve().parents[1]
    print(
        f"Módulo indisponível / Missing module: {exc.name}\n"
        f"Instale neste Python / Install in this Python:\n"
        f'  "{sys.executable}" -m pip install "{project}[dev]"\n'
        "macOS/Python 3.14: se já estiver instalado, confira se o arquivo "
        "__editable__.open_run_coach-*.pth em site-packages está marcado como oculto. "
        "O Python ignora arquivos .pth ocultos; reinstale sem -e, conforme o README.\n",
        file=sys.stderr,
    )
    raise SystemExit(2) from None


def run(home):
    def cli(*args):
        result = subprocess.run(
            [sys.executable, "-m", "open_run_coach", "--home", str(home), *args],
            check=True,
            capture_output=True,
            text=True,
        )
        return json.loads(result.stdout)

    today = date.today()
    profile = {
        "schema_version": 1,
        "name": "Synthetic Demo Runner",
        "age": 35,
        "coach": "helena",
        "goal": "10k",
        "days_per_week": 3,
        "weekly_km": 24,
        "longest_run_m": 10000,
        "baseline_date": today.isoformat(),
        "experience": "trained",
        "pain": "none",
        "recent_5k": {"distance_m": 5000, "time_s": 1500, "date": today.isoformat()},
    }
    home.mkdir(parents=True, exist_ok=True, mode=0o700)
    profile_path = home / "synthetic-profile.yaml"
    profile_path.write_text(yaml.safe_dump(profile))
    cli("onboarding", "--profile", str(profile_path))
    first = cli("workout", "interval-400", "--date", today.isoformat())
    validation = cli("validate-fit", first["fit"], "--expected", first["json"])
    activity_file = home / "synthetic-activity.fit"
    activity_file.write_bytes(synthetic_activity(first["workout"]))
    imported = cli("import-activity", str(activity_file), "--workout", first["workout"]["id"])
    aid = imported["activity"]["id"]
    feedback = cli(
        "debrief",
        aid,
        "--rpe",
        "9",
        "--pain",
        "none",
        "--fatigue",
        "exhausted",
        "--sleep-hours",
        "5.5",
        "--notes",
        "Synthetic fatigue demonstration",
    )
    from datetime import timedelta

    next_day = (today + timedelta(days=2)).isoformat()
    adjusted = cli("workout", "recovery-run", "--date", next_day)
    plan = cli("planning", "--start", (today + timedelta(days=9)).isoformat())
    report = cli("review", "--as-of", today.isoformat())
    return {
        "synthetic_only": True,
        "private_home": str(home),
        "first_fit": first["fit"],
        "round_trip": validation,
        "imported_activity": aid,
        "lap_comparisons": imported["activity"]["lap_comparison"],
        "decision": feedback["decision"],
        "adjusted_workout": adjusted["workout"],
        "plan_fits": plan["fits"],
        "review": report,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--home",
        type=Path,
        help="New EMPTY private directory outside the repo; default: temporary directory",
    )
    args = parser.parse_args()
    dest = (
        args.home.expanduser().resolve()
        if args.home
        else Path(tempfile.mkdtemp(prefix="open-run-coach-demo-"))
    )
    if args.home and dest.exists() and any(dest.iterdir()):
        parser.error(
            "Demo requires a new or empty directory; it never replaces an athlete's history."
        )
    print(json.dumps(run(dest), ensure_ascii=False, indent=2))
