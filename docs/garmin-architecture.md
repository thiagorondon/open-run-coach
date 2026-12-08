# Garmin Connect integration — design and evidence

Author: Thiago Rondon.

The deterministic training engine remains offline. `garmin_http`, `garmin_auth`,
`garmin_sync` and `garmin_personal` are explicit network boundaries called only by
Garmin CLI actions. No service, publication or recurring automation is created.

```mermaid
flowchart LR
  A[Conversation or CLI] --> B[Private profile and availability]
  B --> C[Deterministic plan and FIT]
  C --> D[Preview of next 14 days]
  D --> E[Durable delivery ledger]
  E --> F[Official Garmin Training API]
  F --> G[Garmin Connect]
  G --> H[Forerunner 255]
  G --> I[Official Personal API: completed runs]
  I --> J[Private summaries and debrief]
  J --> C
```

OAuth2 PKCE uses the publicly documented Garmin endpoints, state verification,
10-minute authorization expiry and rotating refresh tokens. Tokens/client secrets
are private files with atomic writes, never command output. Redirect URIs must be
registered with Garmin; loopback support must be confirmed by the portal rather
than assumed. No Garmin password, unofficial login scraping or OAuth bypass is used.

Training routes and payload schemas require a **private portal-verified contract**.
This repository deliberately does not invent a live Training API version or publish
restricted portal documents. The serializer exposes only supported running steps,
seconds, meters, absolute speed in m/s, and native nested repeat blocks. Its request
must validate against the supplied self-contained approved schemas before a write.
Mock contracts in tests establish software behavior, not live Garmin compatibility.

The ledger persists write intent before POST and IDs after responses. Retries reuse
known remote workout/schedule IDs. Ambiguous timeout/crash outcomes stop until IDs
are reconciled; they never blindly repeat a POST. A sync lock serializes network
writers. Remote readback checks content/ownership and exact schedule payload.
Cancelled future owned calendar entries can be withdrawn, while completed/past
sessions and unrelated remote workouts are preserved. API acceptance and device
receipt are separate states; watch receipt is never inferred.

Availability stores exact weekdays, desired session type and maximum minutes.
Three-, six- or ten-week roadmaps may be created, up to 12 weeks. Only dates covered
by the current 30-day baseline become executable FITs; later sessions are explicit
review-required placeholders. No future fitness or progression is invented. Only
up to 14 days are eligible for publication in one sync window. Updates require a
new generation and cancellation of obsolete reservations; they are not silently
written into already copied FIT files.

Completed activities may be pulled via Garmin's official **read-only** Personal API.
This is a separate credential from the Training app and is not required to create
workouts. A callback-based business Activity API receiver is not deployed in this
local version. The pull path downloads bounded FIT/ZIP data, validates FIT semantics,
associates only explicit known remote workout IDs and deduplicates imports. Subjective
RPE/pain/fatigue must still be supplied by the runner. No GPS or raw activity FIT is
retained after processing.

Revisit after entitlement: validate the partner schema, use its exact routes, perform
one create/schedule/readback/cancel/retry test on a real account, then check the app
and watch. Revisit for multiple users: database transactions, managed secret storage,
webhook hosting, per-user authorization boundaries and documented data retention.

Primary sources checked 2026-12-07:

- https://developer.garmin.com/gc-developer-program/enterprise/training-api/
- https://developer.garmin.com/gc-developer-program/enterprise/program-faq/
- https://developerportal.garmin.com/sites/default/files/OAuth2PKCE.pdf
- https://github.com/garmin/connect-personal-api-python
- https://developer.garmin.com/gc-developer-program/personal/swagger-docs/
