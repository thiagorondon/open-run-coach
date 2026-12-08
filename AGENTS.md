# Open Run Coach repository guidance

- Keep athlete state and personal FIT files outside this public repository.
- Use only synthetic fixtures in examples and tests. Tests remain source code in tests/.
- Deterministic core: no network calls, random IDs, or implicit physiology estimates.
- Network access belongs only in explicit Garmin adapters. OAuth state randomness is isolated from the deterministic engine. Never use production credentials in tests.
- Do not guess Training API routes or publish restricted portal contracts; validate against a private portal-verified contract before live writes.
- Preserve FIT semantic round-trip validation before writing exports. Check with both
  Garmin SDK and independent fitdecode in tests, including duration scaling, inverted
  pace/speed bounds and native repeat counts.
- Evidence and numerical heuristics must be distinguished in docs/science.md.
- Adding a workout/coach should use validated YAML resources without engine edits.
- After behavior changes run `python -m pytest -q` and `ruff check .`; after packaging
  changes also run `python -m build` and a wheel installation smoke test.
- Do not publish, upload personal data or modify the watch as part of local development.
