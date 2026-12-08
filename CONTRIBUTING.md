# Contributing / Como contribuir

Autor / Author: **Thiago Rondon**.

Use Python 3.11+, install `python -m pip install '.[dev]'`, then run
`python -m pytest -q`, `ruff check .` and `python scripts/demo.py`.
Tests are committed Python source under `tests/`. They execute real CLI commands
and encode/decode binary FIT files. They do not require credentials or a watch.

Add modules under `src/open_run_coach/resources/coaches/` or `workouts/`.
Alternatively load a private/community module tree through `orc --modules PATH`.
Schema files are under `resources/schemas/`; steps accept time (seconds), distance
(meters), a zone and intensity, plus one-level native repetition blocks. `$name`
references a bounded parameter; no expression evaluation or arbitrary code is allowed.
Use unique lowercase-hyphen IDs and a bibliography evidence ID. Explain limitations;
do not invent citations. Unknown heart-rate/threshold/performance values stay unknown.

For a new workout, add an appropriate independent semantic expectation if it introduces
a new FIT behavior; the parameterized round-trip test covers every shipped module.
For a new coach, ensure distribution metadata sums to 1, preferred modules exist and
its actual planning choices/limits work. Style percentages are illustrative and not
physiological prescriptions. Do not commit real runner profiles, GPS data or device FITs.

Garmin SDK and fitdecode are separate third-party dependencies with their own licenses;
this project is MIT and does not relicense those packages. See THIRD_PARTY.md.
