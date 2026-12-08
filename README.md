# Open Run Coach

Autor / Author: **Thiago Rondon**.

**Your coach. Your data. Your run.**

Local, MIT licensed running coaching with six fictional coaches, 16 modular workouts,
an interoperable Agent Skill and deterministic Garmin FIT export. No account, AI API,
Garmin credentials or server required for the offline core. **Version 0.2.0.** Optional Garmin Connect integration requires an approved app; live API validation is pending.

[Português](README.pt-BR.md) · [Garmin USB/MTP guide](docs/garmin-fr255.md) ·
[Science and limits](docs/science.md) · [Contributing](CONTRIBUTING.md)

## Install and run end to end

Target: Python **3.11–3.14**. From this directory:

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install '.[dev]'
python scripts/demo.py
```

Windows PowerShell: create with `py -m venv .venv`, activate with
`.venv\Scripts\Activate.ps1`, then use the same pip/demo commands.
Internet is needed for first installation. Core coaching commands run offline; explicit Garmin commands use the network.
The demo uses a fresh temporary private directory, a **synthetic** runner and Activity
FIT. It runs **onboarding → workout → round-trip → import → debrief → adjusted session
→ planning → review**, and prints retained paths and decisions. It never replaces an
existing athlete profile. Choose a new empty private folder with
`python scripts/demo.py --home /absolute/new/private-directory`, outside the repository.
Do not use synthetic example paces as a personal prescription.

## Use your own data

```sh
export ORC_HOME="$HOME/.local/share/open-run-coach"
orc catalog
orc onboarding
orc ask 'Why are easy runs slow?'
orc workout interval-400 --date 2026-12-07 --param repetitions=4
```

Dates are examples; select actual session dates. Interactive onboarding asks adult age,
alias, experience, goal, running days/week, recent average weekly km, longest run in the
preceding 30 days, pain and optional recent 5 km time/date. Automated input:
`orc onboarding --profile /private/profile.yaml --as-of YYYY-MM-DD`. Consult
[the synthetic profile](examples/synthetic-profile.yaml) for fields, replace all values
with truthful data and keep your copy outside the checkout. Unknown performance is
`recent_5k: null`. Updates require `--replace`. No personal profile is prefilled.

`workout` returns `fit`, `json` and a stable workout ID. Use those returned values below
(replace illustrative paths/IDs):

```sh
orc validate-fit /private/exports/w-ID.fit --expected /private/planned-workouts/w-ID.json
orc import-activity /private/run.fit --workout w-ID --utc-offset-minutes -180
orc debrief a-ID --rpe 6 --pain none --fatigue tired --sleep-hours 7 --notes 'Warm weather'
orc review --days 7 --as-of 2026-12-07
orc planning --start 2026-12-14 --weeks 1
```

Global `--home`/`--modules` flags go **before** the subcommand. `orc --help` lists options.
Commands emit JSON; input/safety errors emit JSON on stderr and exit 2. An identical
profile, state, module, date and parameters generate identical IDs/FIT bytes with the
pinned SDK. `cancel-workout ID` removes an uncompleted reservation and preserves an
audit copy. Completed sessions cannot be cancelled. Cancelled exports remain on disk;
remove obsolete copies from your watch separately.

## Six modes

| Mode | Implementation |
|---|---|
| `onboarding` | Terminal interview or schema-validated profile YAML/JSON |
| `ask` | Bounded offline bilingual answers: pace, recovery, intervals, Garmin, privacy |
| `workout` | Module/profile/state → validated JSON + Workout FIT |
| `planning` | 1–12-week roadmaps, exact weekdays/time limits; valid-baseline sessions exported as FIT |
| `debrief` | Subjective feedback, session RPE load and a recorded adaptation decision |
| `review` | Period distance, weekly totals and manually matched session adherence |

Import a completed Activity FIT with `import-activity`; matching to a plan is explicit.
The importer uses session timer time, rejects multisport and compares lap averages only
with usable `wkt_step_index`. Missing correspondence remains unknown; total distance or
average pace never proves all intervals were completed. Original GPS coordinates and
original Activity FIT files are not copied into state. UTC offset defaults to 0; specify
the offset at the run's location/date when matching its local date. Duplicate imports
are not counted twice. Actual completed distance replaces the matching reservation.

## Fictional coaches and modules

| Coach | Style | Actual planning behavior |
|---|---|---|
| Helena | Balanced, polarized-inspired | 400 m intervals, easy runs, long run |
| Alex | Controlled speed | 400 m intervals, smaller long-run share |
| Gabriel | Endurance, pyramidal-inspired | Progressive quality session, larger long-run share |
| Victor | Sustained effort | Threshold 3 × 8 min when the volume budget fits |
| Sofia | Recovery-informed | 85% volume factor, eligible fartlek |
| Daniel | Foundation | 75% volume factor, run-walk, no quality sessions |

A quality session that does not fit the existing volume is replaced by easy running
in planning, with a recorded reason. Beginners get easy/run-walk sessions regardless
of coach. Coach percentage distributions are **illustrative metadata**, not enforced
physiological zone ratios. No fictional coach is a certified professional or a
scientifically validated treatment protocol.

All **16 YAML modules** ship: `easy-run`, `recovery-run`, `interval-200`, `interval-400`,
`interval-800`, `interval-1000`, `vo2max-4x4`, `tempo-run`, `threshold-3x8`, `long-run`,
`progressive-run`, `fartlek`, `hill-repeats`, `run-walk`, `race-pace`, `taper-run`.
Warmup/cooldown are explicit where appropriate. Recovery occurs after the final repeat
too. Hills use effort with open pace; race-pace uses a recent measured 5 km reference.
Taper-run is a short easy module, not a complete taper program.

Resources and schemas are in `src/open_run_coach/resources/`. Add YAML there or supply
`orc --modules /community/modules catalog` with separate `coaches/` and `workouts/`
folders. Duplicate IDs fail. No engine edits or arbitrary expression evaluation needed.

## Private portable state and AI use

Default: `$XDG_DATA_HOME/open-run-coach` or `~/.local/share/open-run-coach` on all OSes.
Override with `ORC_HOME` or `--home`. State inside the source repository is refused.

```text
PRIVATE DIRECTORY (outside Git)
├── athlete/profile.json
├── planned-workouts/w-….json
├── plans/p-….json
├── activities/a-….json
├── feedback/a-….json
├── decisions/f-….json
├── reviews/YYYY-MM-DD.json
├── cancelled-workouts/          # only when used
└── exports/w-….fit
```

Writes are atomic, and newly created directories/files use private Unix permissions;
Windows uses filesystem ACLs. JSON state is **not encrypted**. Protect backups and use
one writer at a time: concurrent processes are not transactionally coordinated, and a
disk failure during a multi-file save can leave partial state. Only code, knowledge,
tests and synthetic examples belong in the public checkout.

Load/copy [`skills/open-run-coach/`](skills/open-run-coach/SKILL.md) with the host's Agent
Skills mechanism, and install the CLI separately. Claude, ChatGPT, Codex or another AI
must provide local execution and file access; reading SKILL.md in a plain chat cannot
itself run Python or access a watch. Switch AI environments by securely copying the
private directory or sharing access to it. Garmin synchronization is explicit and optional; there is no automatic cross-AI state synchronization. Sending
state to an AI is a separate choice governed by that service's terms.

## Troubleshooting the demo import

If `python scripts/demo.py` cannot find `open_run_coach`, install it in the activated
environment with `python -m pip install '.[dev]'`.
On macOS/Python 3.14, Python skips `.pth` files marked hidden. An editable install
can therefore appear in `pip show` but fail to import. Replace it with a normal install:

```sh
python -m pip install --force-reinstall --no-deps .
python scripts/demo.py
```

A normal install does not depend on an editable `.pth` file. After changing the Python
engine, reinstall with `python -m pip install --no-deps .` to update the installed CLI.

The demo now reports installation recovery instructions instead of an import traceback.

## FIT, science and limits

The official Garmin SDK encodes Workout type 5 with time/distance steps, custom pace
bounds and native repeat loops. Seconds become milliseconds, meters centimeters, and
pace becomes speed bounds with low/high order inverted. Before writing, every export
passes CRC/length checks, semantic checks and comparison of all intended fields after
decoding. Tests read every shipped module with independent `fitdecode` too. These checks
establish binary semantics. The author reported successful Forerunner 255 use through
Garmin Connect; the newly implemented OAuth connector has not been validated live.
See the [USB/MTP guide](docs/garmin-fr255.md) for local copying and
[Garmin Connect activation](docs/garmin-connect.md) for calendar synchronization.

- Adults and road running; no rehabilitation or diagnosis, multisport, HR/HRV targets.
- Pace uses explicit heuristics from a 5 km within 90 days, without invented physiology.
  No recent result means easy open targets; quality sessions are refused.
- Volume baseline expires after 30 days. Estimated session distance is capped at 110%
  of the recent longest run; this does **not** guarantee safety. Open-target distances
  use a budgeting assumption, not a physical upper bound.
- At most one quality session per rolling 7 days and two calendar days between quality
  sessions; confirm actual 48-hour spacing using time of day.
- RPE >=8, exhaustion or sleep <6h reduces easy volume 20% and removes quality for 7 days.
  Pain pauses generation. No automatic pace recalibration or volume progression.
- Plans repeat conservative microcycles with a lighter fourth week. No race-date
  macrocycle or guaranteed half-marathon readiness, automatic sleep/HRV ingestion,
  hosted business Activity webhooks or year-long periodization. Long-horizon dates after baseline expiry remain review-required placeholders.

[Science documentation](docs/science.md) and the bibliography identify evidence,
populations, limitations and numerical heuristics. The interval paper PMID 30356547 is
from **2017**, correcting the 2019 label in the initial proposal.


## Weekly calendar and Garmin Connect

```sh
orc doctor
orc preferences --file /private/preferences.yaml
orc planning --start 2026-12-09 --weeks 10
orc planning --start 2026-12-09 --weeks 10 --refresh
orc garmin status
```

Dates are examples. [Synthetic preferences](examples/synthetic-preferences.yaml) show
exact weekdays, preferred session types and minute limits. A 10-week roadmap does not
invent future fitness: dates beyond the current baseline become `pending_sessions`,
without FIT export. Refresh replaces only unfinished reservations and records cancellation.

The official OAuth2 integration includes private credentials, a rolling 14-day publish
preview/apply, durable remote IDs, readback, retry recovery and protection of manual
calendar edits/completed sessions. It requires Starter approval and a private contract
verified against your Garmin Developer Portal specification. No live Training routes
are guessed. **Local mock tests are not a live account or device validation.** Optional
completed-activity pull uses the separate official read-only Personal API. No hosted
webhook server or recurring background job is deployed.

Read [activation instructions](docs/garmin-connect.md), the
[application dossier](docs/garmin-application.md), and the
[privacy draft](docs/privacy-draft.md) before applying. No registration was submitted,
and no athlete data was sent during development. The project site is published separately from the local coaching program.

## Tests, CI and publication

**Tests are Python source in `tests/`, included in the repository.**

```sh
python -m pytest -q
ruff check .
python -m build
```

Coverage includes all modules, independent FIT decoding, scaling, inverted pace bounds,
native repeats, corrupt CRC and valid-CRC semantic corruption, activity import/laps,
offsets, safety/load, extension, privacy, deduplication and a real CLI cycle.
[GitHub Actions](.github/workflows/ci.yml) targets Linux/Python 3.11–3.14 and
Windows/macOS/Python 3.12. Check the repository Actions tab for current results. See
[local validation](docs/validation.md). The CI workflow does not publish packages. The separate Pages workflow publishes only the static project site after you enable GitHub Pages.

The [public site](site/index.html), [privacy page](site/privacy.html) and GitHub Pages
workflow are included. Visit [the project site](https://thiagorondon.github.io/open-run-coach/)
and [public privacy page](https://thiagorondon.github.io/open-run-coach/privacy.html).
Follow [publishing instructions](docs/publishing.md) for deployment and the URLs to use
in a Garmin application. Review staged files for private data before every public push. [MIT](LICENSE) · [Third-party notices](THIRD_PARTY.md).
