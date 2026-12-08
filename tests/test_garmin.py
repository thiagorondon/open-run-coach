# Author: Thiago Rondon
"""Provider contract tests: synthetic accounts only; never contact Garmin."""

from copy import deepcopy
from datetime import date
import json
import time
from urllib.parse import parse_qs, urlsplit

import pytest

from open_run_coach.data import CoachError, Store
from open_run_coach.engine import create_workout
from open_run_coach.garmin_auth import (
    PERMISSIONS,
    USER_ID,
    access_token,
    begin,
    configure,
    finish,
    save_tokens,
    status,
)
from open_run_coach.garmin_http import Http, RemoteError
from open_run_coach.garmin_sync import GarminSync, contract_check, workout_payload
from open_run_coach.garmin_personal import pull, extract_fit
from open_run_coach.synthetic import synthetic_activity


def mock_contract():
    # These are FAKE test paths. Never use this fixture as a real Garmin portal contract.
    operations = {}
    for kind in ("workout", "schedule"):
        for verb, method in [("create", "POST"), ("get", "GET"), ("delete", "DELETE")]:
            op = {"method": method, "path": "/test/" + kind + ("" if verb == "create" else "/{id}")}
            if verb == "create":
                op["response_id"] = "id"
            operations[verb + "_" + kind] = op
    return {
        "base_url": "https://apis.garmin.com",
        "portal_verified": True,
        "version": "FAKE-TEST-ONLY",
        "operations": operations,
        "workout_schema": {
            "type": "object",
            "required": ["workoutName", "sport", "steps", "description"],
        },
        "schedule_schema": {"type": "object", "required": ["workoutId", "date"]},
        "schedule_body": {"workoutId": "${workout_id}", "date": "${date}"},
        "remote_date_field": "date",
    }


class FakeGarmin:
    def __init__(self):
        self.workouts = {}
        self.schedules = {}
        self.calls = []
        self.fail = None
        self.user_id = "synthetic-user"
        self.permission = ["WORKOUT_IMPORT"]
        self.after_create_schedule_error = False

    def request(self, method, url, **kwargs):
        self.calls.append((method, url, deepcopy(kwargs)))
        path = urlsplit(url).path
        if url == PERMISSIONS:
            return self.permission
        if url == USER_ID:
            return {"userId": self.user_id}
        if path.endswith("/oauth/token"):
            return {
                "access_token": "synthetic-token-rotated",
                "refresh_token": "synthetic-refresh-rotated",
                "expires_in": 86400,
            }
        parts = path.split("/")
        collection = self.workouts if parts[2] == "workout" else self.schedules
        if method == "POST":
            if self.fail == "schedule-400" and parts[2] == "schedule":
                raise RemoteError("HTTP 400", status=400)
            identifier = str(1000 + len(collection))
            collection[identifier] = deepcopy(kwargs["payload"])
            if self.fail == parts[2]:
                raise RemoteError("Lost response", uncertain=True)
            return {"id": identifier}
        identifier = parts[-1]
        if identifier not in collection:
            raise RemoteError("HTTP 404", status=404)
        if method == "GET":
            if parts[2] == "schedule" and self.after_create_schedule_error:
                self.after_create_schedule_error = False
                raise RemoteError("Temporary read failure", status=503)
            return deepcopy(collection[identifier])
        if method == "DELETE":
            del collection[identifier]
            return {}
        raise AssertionError((method, url))


@pytest.fixture
def prepared(tmp_path, profile):
    store = Store(tmp_path / "private")
    store.put("athlete", "profile", profile)
    configure(
        store,
        "synthetic-client",
        "synthetic-secret",
        "https://example.org/callback",
        mock_contract(),
    )
    save_tokens(
        store,
        {
            "access_token": "synthetic-token",
            "refresh_token": "synthetic-refresh",
            "expires_in": 86400,
        },
    )
    store.put(
        "integrations",
        "garmin-account",
        {"user_id": "synthetic-user", "permissions": ["WORKOUT_IMPORT"]},
    )
    w = create_workout(profile, "interval-400", "2026-12-09")
    store.put("planned-workouts", w["id"], w)
    return store, w, FakeGarmin()


def test_oauth_state_pkce_refresh_and_secret_redaction(prepared):
    store, _, fake = prepared
    started = begin(store)
    query = parse_qs(urlsplit(started["authorization_url"]).query)
    assert query["code_challenge_method"] == ["S256"]
    assert "synthetic-secret" not in json.dumps(started)
    with pytest.raises(CoachError, match="state"):
        finish(store, "https://example.org/callback?code=bad&state=wrong", fake)
    assert not fake.calls
    callback = "https://example.org/callback?code=synthetic-code&state=" + query["state"][0]
    assert finish(store, callback, fake)["connected"]
    assert not store.path("integrations", "garmin-pending-auth").exists()
    tokens = store.get("integrations", "garmin-tokens")
    tokens["expires_at"] = 0
    store.put("integrations", "garmin-tokens", tokens)
    assert access_token(store, fake) == "synthetic-token-rotated"
    assert (
        store.get("integrations", "garmin-tokens")["refresh_token"] == "synthetic-refresh-rotated"
    )
    assert "synthetic-secret" not in json.dumps(status(store))


def test_payload_preserves_native_repeat_and_speed_units(prepared):
    _, w, _ = prepared
    payload = workout_payload(w)
    assert len(payload["steps"]) == 3
    loop = payload["steps"][1]
    assert loop["repeatValue"] == 4
    assert loop["steps"][0]["durationValue"] == 400
    assert loop["steps"][0]["targetValueLow"] == pytest.approx(1000 / 310)
    assert loop["steps"][0]["targetValueHigh"] == pytest.approx(1000 / 290)
    assert loop["steps"][1]["durationValue"] == 120


def test_sync_preview_is_offline_and_retries_are_idempotent(prepared):
    store, w, fake = prepared
    sync = GarminSync(store, fake, today=lambda: date(2026, 12, 7))
    preview = sync.preview("2026-12-07")
    assert len(preview["items"]) == 1
    assert not fake.calls
    assert sync.apply("2026-12-07")["results"][0]["state"] == "published"
    assert sync.apply("2026-12-07")["results"][0]["state"] == "unchanged"
    assert len(fake.workouts) == len(fake.schedules) == 1
    assert len([c for c in fake.calls if c[0] == "POST"]) == 2
    ledger = store.get("garmin-deliveries", w["id"])
    assert ledger["date"] == "2026-12-09"
    assert ledger["state"] == "published"


@pytest.mark.parametrize("resource", ["workout", "schedule"])
def test_lost_write_response_requires_reconciliation_without_duplicates(prepared, resource):
    store, w, fake = prepared
    sync = GarminSync(store, fake, today=lambda: date(2026, 12, 7))
    fake.fail = resource
    with pytest.raises(RemoteError):
        sync.apply("2026-12-07")
    number = len(fake.calls)
    with pytest.raises(CoachError, match="uncertain"):
        sync.apply("2026-12-07")
    assert not any(c[0] == "POST" for c in fake.calls[number:])
    fake.fail = None
    sync.reconcile(w["id"], "1000", "1000" if resource == "schedule" else None)
    sync.apply("2026-12-07")
    assert len(fake.workouts) == len(fake.schedules) == 1


def test_known_schedule_id_readback_failure_does_not_repeat_post(prepared):
    store, _, fake = prepared
    fake.after_create_schedule_error = True
    sync = GarminSync(store, fake, today=lambda: date(2026, 12, 7))
    with pytest.raises(RemoteError):
        sync.apply("2026-12-07")
    sync.apply("2026-12-07")
    assert len(fake.schedules) == 1
    assert len([c for c in fake.calls if c[0] == "POST"]) == 2


def test_schedule_rejected_can_resume_after_workout_creation(prepared):
    store, _, fake = prepared
    sync = GarminSync(store, fake, today=lambda: date(2026, 12, 7))
    fake.fail = "schedule-400"
    with pytest.raises(RemoteError):
        sync.apply("2026-12-07")
    assert len(fake.workouts) == 1 and not fake.schedules
    fake.fail = None
    sync.apply("2026-12-07")
    assert len(fake.workouts) == len(fake.schedules) == 1


def test_remote_edits_permission_account_and_ownership_are_protected(prepared):
    store, _, fake = prepared
    sync = GarminSync(store, fake, today=lambda: date(2026, 12, 7))
    fake.permission = []
    with pytest.raises(CoachError, match="WORKOUT_IMPORT"):
        sync.apply("2026-12-07")
    assert not fake.workouts
    fake.permission = ["WORKOUT_IMPORT"]
    fake.user_id = "another-account"
    with pytest.raises(CoachError, match="identity"):
        sync.apply("2026-12-07")
    fake.user_id = "synthetic-user"
    sync.apply("2026-12-07")
    fake.workouts["1000"]["description"] = "Edited manually"
    with pytest.raises(CoachError, match="ownership"):
        sync.apply("2026-12-07")
    assert len(fake.workouts) == 1


def test_cancel_only_owned_future_calendar_entry(prepared):
    store, w, fake = prepared
    sync = GarminSync(store, fake, today=lambda: date(2026, 12, 7))
    sync.apply("2026-12-07")
    store.put("cancelled-workouts", w["id"], w)
    store.path("planned-workouts", w["id"]).unlink()
    sync.apply("2026-12-07")
    assert not fake.schedules
    assert len(fake.workouts) == 1
    assert store.get("garmin-deliveries", w["id"])["state"] == "withdrawn"
    sync.apply("2026-12-07")


def test_completed_sessions_not_republished_or_deleted(prepared):
    store, w, fake = prepared
    store.put(
        "activities",
        "a-synthetic",
        {"id": "a-synthetic", "date": w["date"], "workout_id": w["id"], "distance_m": 5000},
    )
    assert not GarminSync(store, fake, today=lambda: date(2026, 12, 7)).preview("2026-12-07")[
        "items"
    ]
    assert not fake.calls


def test_live_contract_and_transport_fail_closed():
    value = mock_contract()
    value["portal_verified"] = False
    with pytest.raises(CoachError):
        contract_check(value)
    for url in [
        "http://apis.garmin.com/test",
        "https://attacker.example/test",
        "https://apis.garmin.com@attacker.example/test",
    ]:
        with pytest.raises(CoachError):
            Http().request("POST", url, token="must-not-leak")


def test_private_sync_lock(prepared):
    store, _, fake = prepared
    lock = store.root / "garmin-sync.lock"
    lock.write_text("active")
    with pytest.raises(CoachError, match="sync is active"):
        GarminSync(store, fake, today=lambda: date(2026, 12, 7)).apply("2026-12-07")
    assert not fake.calls


def test_personal_pull_fit_import_dedup_and_subjective_feedback(prepared):
    import base64

    store, w, _ = prepared
    data = synthetic_activity(w)
    jwt_payload = (
        base64.urlsafe_b64encode(json.dumps({"exp": time.time() + 86400}).encode())
        .rstrip(b"=")
        .decode()
    )

    class PersonalFake:
        def __init__(self):
            self.calls = []

        def request(self, method, url, **kwargs):
            self.calls.append((method, url))
            if method == "POST":
                return ("header." + jwt_payload + ".signature").encode()
            if "/activities/search/activities" in url:
                return [{"activityId": 123}]
            if "/download-service/" in url:
                return data
            if url.endswith("/workouts"):
                return []
            raise AssertionError(url)

    fake = PersonalFake()
    first = pull(
        store,
        "2026-12-07",
        "2026-12-10",
        key="synthetic-api-key",
        http=fake,
        utc_offset_minutes=-180,
    )
    assert first["activities"][0]["state"] == "imported"
    assert first["activities"][0]["feedback_pending"] is True
    assert first["activities"][0]["workout_id"] is None
    assert len(store.all("activities")) == 1
    second = pull(store, "2026-12-07", "2026-12-10", key="synthetic-api-key", http=fake)
    assert second["activities"][0]["state"] == "unchanged"
    assert len([c for c in fake.calls if c[0] == "POST"]) == 1
    assert not any(store.root.rglob("*.fit"))


def test_zip_activity_extracts_only_bounded_single_fit():
    import io
    import zipfile

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("somewhere/run.fit", b"example")
    assert extract_fit(buffer.getvalue()) == b"example"
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("a.fit", b"a")
        archive.writestr("b.fit", b"b")
    with pytest.raises(CoachError):
        extract_fit(buffer.getvalue())


def test_new_recovery_feedback_requires_replanning_before_network(prepared):
    store, w, fake = prepared
    store.put(
        "feedback",
        "a-example",
        {
            "date": "2026-12-07",
            "activity_id": "a-example",
            "pain": "none",
            "rpe": 9,
            "fatigue": "exhausted",
        },
    )
    with pytest.raises(CoachError, match="Recovery feedback"):
        GarminSync(store, fake, today=lambda: date(2026, 12, 7)).preview("2026-12-07")
    assert not fake.calls


def test_past_workouts_and_calendar_entries_are_preserved(prepared):
    store, w, fake = prepared
    sync = GarminSync(store, fake, today=lambda: date(2026, 12, 10))
    assert not sync.preview("2026-12-07")["items"]
    store.put("cancelled-workouts", w["id"], w)
    assert sync.remove_cancelled("2026-12-07") == []
    assert not fake.calls


def test_changed_profile_blocks_stale_workout_before_network(prepared):
    store, _, fake = prepared
    profile = store.profile()
    profile["weekly_km"] = 20
    store.put("athlete", "profile", profile)
    with pytest.raises(CoachError, match="Profile changed"):
        GarminSync(store, fake, today=lambda: date(2026, 12, 7)).preview("2026-12-07")
    assert not fake.calls


def test_invalid_portal_schemas_and_collection_deletes_rejected():
    value = mock_contract()
    value["operations"]["delete_schedule"]["path"] = "/test/schedule"
    with pytest.raises(CoachError):
        contract_check(value)
    value = mock_contract()
    value["workout_schema"] = {"type": "invalid-json-schema-type"}
    with pytest.raises(CoachError):
        contract_check(value)
    value = mock_contract()
    value["schedule_body"].pop("date")
    with pytest.raises(CoachError):
        contract_check(value)
    with pytest.raises(CoachError):
        extract_fit(b"PK-invalid-archive")
