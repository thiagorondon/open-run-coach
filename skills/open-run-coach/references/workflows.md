# Command reference

Install the engine from the repository root:

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install '.[dev]'
```

Use `orc --home /absolute/private/path COMMAND` or set `ORC_HOME` outside the checkout.
Global flags precede the subcommand. Commands emit JSON; errors emit JSON on stderr and
exit 2. Explicit dates make generation reproducible. Same profile/modules/date/parameters
and recent state give the same IDs and FIT bytes with the pinned SDK version.

```sh
orc catalog
orc onboarding --profile /private/runner.yaml --as-of 2026-12-07
orc ask 'Por que os treinos leves são devagar?'
orc workout interval-400 --date 2026-12-07 --param repetitions=4
orc validate-fit /private/exports/w-ID.fit --expected /private/planned-workouts/w-ID.json
orc import-activity /private/run.fit --workout w-ID --utc-offset-minutes -180
orc debrief a-ID --rpe 6 --pain none --fatigue tired --sleep-hours 7
orc review --days 7 --as-of 2026-12-07
orc planning --start 2026-12-14 --weeks 1
orc cancel-workout w-ID
```

IDs and paths are returned by the preceding command; replace the illustrative IDs.
The dates here are examples, not new facts about the athlete. A real profile uses the
actual baseline date and actual recent performance. A current interactive onboarding
runs simply as `orc onboarding` in a terminal. Review the full profile before `--replace`.

Profile fields (schema version 1): alias/name; adult age; coach ID; goal
`5k|10k|half-marathon|fitness`; experience `beginner|trained`; running days 2–5;
weekly km; longest recent run in meters; `baseline_date`; pain
`none|mild|moderate|severe`; `recent_5k: null` or distance_m=5000, time_s and date.
Sleep is optional; unknown is null, not zero. Never copy the sample's health/performance
values into a real athlete profile without their confirmation.

Training starts with a bounded microcycle. No automatic race prediction, HR-based zones,
HRV ingestion, medication adjustment or yearly periodization is implemented.
Module extension uses `--modules /path` with `coaches/` and `workouts/` YAML files; IDs
must be unique. Invalid modules fail before generating a workout. Module steps are data
with simple `$parameter` substitution, never code/eval or Jinja execution.


Weekly availability and official Garmin integration (0.2.0):

```sh
orc doctor
orc preferences --file /private/preferences.yaml
orc planning --start 2026-12-09 --weeks 10 --refresh
orc garmin status
orc garmin setup --client-id CLIENT_ID --redirect-uri https://REGISTERED_HOST/callback --contract /private/approved-contract.json
orc garmin connect
orc garmin finish
orc garmin sync --start 2026-12-09
orc garmin sync --start 2026-12-09 --apply
orc garmin pull --start 2026-12-01 --end 2026-12-07 --key-file /private/personal-key --utc-offset-minutes -180
```

Setup requires approval and exact contract verification in Garmin's portal. Credentials
are entered privately, never pasted into chat. `finish` prompts for the callback URL
without echoing it. No live setup has been performed by this repository. Read
`docs/garmin-connect.md` in the repository for state recovery and authorization boundaries.
