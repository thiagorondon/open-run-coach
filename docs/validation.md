# Local validation / Validação local

Recorded on **2026-12-07**, macOS/Apple Silicon, Python **3.14.6**.
This record describes local verification before the initial public push.
No watch was modified by these checks; automated fixtures use synthetic athletes.
Private user state is outside the repository and excluded from publication.
Author: Thiago Rondon.

## Automated source tests

`python -m pytest -q` → **89 passed**, including the missing-install diagnostic regression.
The test source is included in `tests/`:

- `test_fit.py`: all 16 workout modules decoded with Garmin SDK and independent
  fitdecode; time/distance scales, inverted pace/speed bounds and native repeats;
  corrupted CRC/truncated files and valid-CRC semantic mutations; Activity vs Workout
  types, per-lap matching and missing mapping; local-date offset handling.
- `test_engine.py`: six coaches, 1–12-week roadmaps with baseline-expiry review placeholders, 2–5-day schedules, reproducibility,
  recent performance/volume gates, beginner and pain restrictions, subjective adaptation,
  rolling volume reservations, completed-workout deduplication, module extension,
  truthful review metrics and same-day pain ordering.
- `test_cli.py`: real subprocess commands, complete FIT/debrief/replan cycle, duplicate
  import, private permissions, state outside the repository, cancellation and no partial
  persistence on a rejected plan.
- `test_resources.py`: scientific evidence references and portable skill identity.
- `test_availability.py`: exact weekdays, time limits and weekly preferences.
- `test_garmin.py`: mocked OAuth, sync preview/apply, readback, uncertain-write recovery,
  manual edit protection and completed activity pull. No live Garmin API calls.
- `test_pages.py`: static asset isolation, safe output paths and GitHub Pages URL generation.

`ruff check .` → **passed**. Source formatted with `ruff format`.
The skill frontmatter/reference validation also passed.

The demo was also verified in the project's own `.venv` after reproducing a macOS/
Python 3.14 import failure: the editable-install `.pth` file was flagged hidden and
Python skipped it. A normal wheel installation fixed that environment without relying
on the path file. Installation instructions now use normal installation, and the demo
shows recovery instructions when a required module is unavailable. Tests explicitly
load the checkout's `src/`, including subprocess CLI calls, so an installed copy cannot
hide source changes. No ZIP was regenerated for this correction.

## End-to-end demonstration

`python scripts/demo.py` → **passed**, using a fresh private temporary directory.
Observed outcomes:

- Native **4 × 400 m** workout, 5 FIT instructions and successful semantic round-trip.
- Synthetic Activity FIT imported and linked; 6 lap pace comparisons (warmup, four
  work laps and cooldown), with recovery open-target laps intentionally excluded.
- RPE 9/exhaustion produced decision **reduce**.
- Next recovery session was **960 seconds**, versus the 1,200-second module default.
- A subsequent three-session week exported **3 FITs**.
- Review contained one real import of the synthetic fixture, one matched due session
  and adherence **1.0**. This is software demonstration data, not an actual run.

## Packaging

`python -m build --no-isolation` → source distribution and universal Python wheel built.
The wheel was installed into a separate temporary target. Import was confirmed from that
installed copy; its 6 coaches, 16 workout resources and FIT round-trip passed there.
The source distribution includes test code, skill instructions, examples and docs.
An optional ZIP generator remains available, but no ZIP was regenerated; changes are
made directly in the local directory. Build output and private state are excluded from Git.

Versions used: `garmin-fit-sdk 21.223.0`, `PyYAML 6.0.4`, `jsonschema 4.26.0`,
`pytest 9.2.0`, `fitdecode 0.11.0`, `ruff 0.17.6`, `build 1.6.1`.
Runtime and direct development versions are pinned in `pyproject.toml`; transitive
package resolution may vary. Binary reproducibility is scoped to the same pinned SDK,
profile, state, modules and explicit dates, not to arbitrary future dependency versions.

## Pending / Pendente

- GitHub Actions is configured for Linux/Python 3.11–3.14 and Windows/macOS/Python 3.12;
  check the public repository Actions tab for remote results after publication.
- Only the local Python/macOS environment above was executed during this delivery.
- The author reports a successful Forerunner 255 import via Garmin Connect. These
  automated checks do not establish device alert, firmware or new live API behavior.
- Activity interoperability was exercised with synthetic SDK-generated fixtures, not
  a personal Garmin export. Testing a real original FIT is a useful next device check.
- No coach algorithm has been clinically or prospectively validated. See `science.md`.

## Static site

The Pages builder and five source tests passed. Desktop and mobile layouts, privacy
page and callback were inspected locally with synthetic callback values. The callback
removes query parameters from the address bar and requires an explicit copy action.
Garmin approval, private portal-contract verification and live end-to-end API/device
validation remain pending. No hosted business Activity webhook receiver is deployed.
