# Author: Thiago Rondon
"""Durable official-provider outbox. Portal contracts are private, not guessed endpoints."""

from contextlib import contextmanager
from datetime import date, timedelta
import json
import os
from urllib.parse import quote

import jsonschema

from .data import CoachError, digest, validate
from .engine import adaptation, check_profile, day
from .garmin_auth import PERMISSIONS, USER_ID, access_token, config
from .garmin_http import HOSTS, Http, RemoteError
from urllib.parse import urlsplit


def contract_check(value):
    required = (
        "base_url",
        "portal_verified",
        "version",
        "operations",
        "workout_schema",
        "schedule_schema",
        "schedule_body",
    )
    if (
        not isinstance(value, dict)
        or any(k not in value for k in required)
        or value["portal_verified"] is not True
    ):
        raise CoachError(
            "A contract verified against your approved Garmin Developer Portal is required. Public mock fixtures are not production contracts."
        )
    url = urlsplit(value["base_url"])
    if (
        url.scheme != "https"
        or url.hostname not in HOSTS
        or url.query
        or url.fragment
        or url.username
        or url.password
    ):
        raise CoachError("Training contract base URL must use an official Garmin HTTPS host.")
    ops = value["operations"]
    if not isinstance(ops, dict) or not isinstance(value["schedule_body"], dict):
        raise CoachError("Contract operations and schedule_body must be objects.")
    expected = {
        "create_workout": "POST",
        "get_workout": "GET",
        "delete_workout": "DELETE",
        "create_schedule": "POST",
        "get_schedule": "GET",
        "delete_schedule": "DELETE",
    }
    for name, method in expected.items():
        operation = ops.get(name, {})
        if not isinstance(operation, dict):
            raise CoachError(f"Invalid contract operation: {name}.")
        path = operation.get("path", "")
        if (
            operation.get("method") != method
            or not path.startswith("/")
            or "://" in path
            or ".." in path
            or "?" in path
            or "#" in path
        ):
            raise CoachError(f"Missing/invalid approved contract operation: {name}.")
        if not name.startswith("create_") and path.count("{id}") != 1:
            raise CoachError(
                f"Contract read/delete operation must identify exactly one resource: {name}."
            )
        if name.startswith("create_") and not operation.get("response_id"):
            raise CoachError(f"Contract must declare the response ID field for {name}.")
    for key in ("workout_schema", "schedule_schema"):
        # Keep schema resolution entirely offline; never fetch a remote $ref with credentials.
        if "$ref" in json.dumps(value[key]):
            raise CoachError("Supply self-contained schemas without $ref in the private contract.")
        try:
            jsonschema.Draft202012Validator.check_schema(value[key])
        except jsonschema.SchemaError as exc:
            raise CoachError(f"Invalid approved payload schema: {key}.") from exc
    if not value.get("remote_date_field"):
        raise CoachError("Contract must declare remote_date_field for schedule verification.")
    if value["schedule_body"].get(
        value["remote_date_field"]
    ) != "${date}" or "${workout_id}" not in json.dumps(value["schedule_body"]):
        raise CoachError("Schedule contract must bind the actual date and remote workout ID.")
    return value


def marker(workout):
    return "[OpenRunCoach:" + workout["id"] + "]"


def workout_payload(workout):
    validate(workout, "workout")

    def single(s, order):
        step = {
            "type": "WorkoutStep",
            "stepOrder": order,
            "intensity": s["intensity"].upper(),
            "description": s["name"],
            "durationType": s["duration_type"].upper(),
            "durationValue": s["value"],
            "targetType": "OPEN",
        }
        if s["pace"]:
            step.update(
                targetType="SPEED",
                targetValueLow=1000 / s["pace"]["slow_s_km"],
                targetValueHigh=1000 / s["pace"]["fast_s_km"],
            )
        return step

    items = []
    index = 0
    while index < len(workout["steps"]):
        s = workout["steps"][index]
        loop = next(
            (
                j
                for j in range(index + 1, len(workout["steps"]))
                if workout["steps"][j].get("kind") == "repeat"
                and workout["steps"][j]["start"] == index
            ),
            None,
        )
        if loop is not None:
            body = workout["steps"][index:loop]
            if any(t["kind"] != "step" for t in body):
                raise CoachError("Nested repeat is unsupported.")
            items.append(
                {
                    "type": "WorkoutRepeatStep",
                    "stepOrder": len(items),
                    "repeatType": "REPEAT_UNTIL_STEPS_CMPLT",
                    "repeatValue": workout["steps"][loop]["count"],
                    "steps": [single(t, n) for n, t in enumerate(body)],
                }
            )
            index = loop + 1
        else:
            if s["kind"] != "step":
                raise CoachError("Invalid standalone repeat instruction.")
            items.append(single(s, len(items)))
            index += 1
    return {
        "workoutName": workout["name"][:100],
        "description": marker(workout)
        + " Generated by Open Run Coach. "
        + " ".join(workout["reasons"]),
        "sport": "RUNNING",
        "steps": items,
    }


def check_payload(payload, schema):
    try:
        jsonschema.Draft202012Validator(schema).validate(payload)
    except jsonschema.ValidationError as exc:
        raise CoachError(
            "Payload does not match the approved Garmin contract: " + exc.message[:200]
        ) from None
    return payload


def render(value, *, workout_id, date):
    if isinstance(value, dict):
        return {k: render(v, workout_id=workout_id, date=date) for k, v in value.items()}
    if isinstance(value, list):
        return [render(v, workout_id=workout_id, date=date) for v in value]
    return workout_id if value == "${workout_id}" else date if value == "${date}" else value


def response_id(result, path):
    value = result
    try:
        for key in path.split("."):
            value = value[key]
    except (KeyError, TypeError) as exc:
        raise RemoteError(
            "Garmin response did not contain the configured ID field.", uncertain=True
        ) from exc
    if (
        isinstance(value, bool)
        or not isinstance(value, (str, int))
        or not str(value)
        or len(str(value)) > 100
    ):
        raise RemoteError("Garmin returned an invalid resource identifier.", uncertain=True)
    return value


def contains(actual, expected):
    if isinstance(expected, dict):
        return isinstance(actual, dict) and all(
            k in actual and contains(actual[k], v) for k, v in expected.items()
        )
    if isinstance(expected, list):
        return (
            isinstance(actual, list)
            and len(actual) == len(expected)
            and all(contains(a, e) for a, e in zip(actual, expected, strict=True))
        )
    return actual == expected


@contextmanager
def sync_lock(store):
    store.root.mkdir(parents=True, exist_ok=True, mode=0o700)
    lock = store.root / "garmin-sync.lock"
    try:
        fd = os.open(lock, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError as exc:
        raise CoachError(
            "Another Garmin sync is active. If a process crashed, check it has stopped before removing garmin-sync.lock."
        ) from exc
    try:
        os.close(fd)
        yield
    finally:
        lock.unlink(missing_ok=True)


class GarminSync:
    def __init__(self, store, http=None, today=None):
        self.today = today or date.today
        self.store = store
        self.http = http or Http()
        self.cfg = config(store)
        self.contract = contract_check(self.cfg.get("contract"))
        self.token = None
        self.account_id = None

    def request(self, operation, *, identifier=None, payload=None):
        op = self.contract["operations"][operation]
        path = op["path"].replace("{id}", quote(str(identifier), safe=""))
        return self.http.request(
            op["method"],
            self.contract["base_url"].rstrip("/") + path,
            token=self.token,
            payload=payload,
        )

    def preview(self, start, window_days=14):
        if not 1 <= window_days <= 14:
            raise CoachError(
                "Garmin publishing window must be 1–14 days. Longer plans remain local."
            )
        start = day(start)
        completed = {a.get("workout_id") for a in self.store.all("activities")}
        profile = self.store.profile()
        feedback = self.store.all("feedback")
        items = []
        for w in self.store.all("planned-workouts"):
            if (
                0 <= (day(w["date"]) - start).days < window_days
                and w["id"] not in completed
                and day(w["date"]) >= self.today()
            ):
                check_profile(profile, day(w["date"]))
                if w["provenance"]["profile_hash"] != digest(profile):
                    raise CoachError(
                        "Profile changed after planning. Regenerate with planning --refresh before publishing."
                    )
                factor, _ = adaptation(feedback, day(w["date"]))
                if factor != w["provenance"].get("decision_factor", 1):
                    raise CoachError(
                        "Recovery feedback changed the prescription. Regenerate with planning --refresh before publishing."
                    )
                payload = check_payload(workout_payload(w), self.contract["workout_schema"])
                items.append(
                    {
                        "workout_id": w["id"],
                        "date": w["date"],
                        "name": w["name"],
                        "payload_hash": digest(payload),
                        "payload": payload,
                    }
                )
        return {
            "window_start": start.isoformat(),
            "window_end": (start + timedelta(days=window_days - 1)).isoformat(),
            "items": sorted(items, key=lambda i: (i["date"], i["workout_id"])),
            "side_effects": False,
            "watch_receipt_verified": False,
        }

    def apply(self, start, window_days=14):
        preview = self.preview(start, window_days)
        with sync_lock(self.store):
            self.token = access_token(self.store, self.http)
            account = self.store.get("integrations", "garmin-account")
            remote_account = self.http.request("GET", USER_ID, token=self.token)
            if remote_account.get("userId") != account["user_id"]:
                raise CoachError("Garmin account identity changed. Reconnect before syncing.")
            self.account_id = account["user_id"]
            permissions = self.http.request("GET", PERMISSIONS, token=self.token)
            if "WORKOUT_IMPORT" not in json.dumps(permissions):
                raise CoachError(
                    "Garmin account has not granted WORKOUT_IMPORT. Reconnect with that permission."
                )
            outcomes = self.remove_cancelled(start)
            for item in preview["items"]:
                outcomes.append(self.deliver(item))
        return {
            "results": outcomes,
            "window_start": preview["window_start"],
            "published_to": "Garmin Connect",
            "watch_receipt_verified": False,
            "next": "Sync the Garmin Connect app with the watch; review visible dates and workout steps.",
        }

    def verify_workout(self, record):
        remote = self.request("get_workout", identifier=record["remote_workout_id"])
        if not contains(remote, record["payload"]):
            raise CoachError(
                "Remote workout changed or ownership marker is missing; refusing to overwrite/delete it."
            )

    def deliver(self, item):
        key = item["workout_id"]
        path = self.store.path("garmin-deliveries", key)
        record = (
            self.store.get("garmin-deliveries", key)
            if path.exists()
            else {**item, "state": "new", "account_id": self.account_id}
        )
        if record.get("account_id") != self.account_id:
            raise CoachError(
                "Delivery belongs to another Garmin account; no remote resource was touched."
            )
        if record["state"] in ("creating_workout", "creating_schedule", "uncertain"):
            raise CoachError(
                "A previous write has an uncertain outcome. Reconcile its remote ID before retrying; no duplicate was sent."
            )
        if record.get("payload_hash") != item["payload_hash"]:
            raise CoachError(
                "Workout content changed under a stable ID; generate a new workout and cancel its previous reservation."
            )
        if record["state"] == "published":
            self.verify_workout(record)
            remote = self.request("get_schedule", identifier=record["remote_schedule_id"])
            if not contains(remote, record["schedule_payload"]):
                raise CoachError(
                    "Remote calendar entry differs from the saved schedule. Review it before syncing."
                )
            return {"workout_id": key, "state": "unchanged", "date": record["date"]}
        try:
            if record["state"] == "new":
                record["state"] = "creating_workout"
                self.store.put("garmin-deliveries", key, record)
                result = self.request("create_workout", payload=item["payload"])
                record["remote_workout_id"] = response_id(
                    result, self.contract["operations"]["create_workout"]["response_id"]
                )
                record["state"] = "workout_created"
                self.store.put("garmin-deliveries", key, record)
            self.verify_workout(record)
            schedule = render(
                self.contract["schedule_body"],
                workout_id=record["remote_workout_id"],
                date=item["date"],
            )
            check_payload(schedule, self.contract["schedule_schema"])
            record["schedule_payload"] = schedule
            if not record.get("remote_schedule_id"):
                record["state"] = "creating_schedule"
                self.store.put("garmin-deliveries", key, record)
                result = self.request("create_schedule", payload=schedule)
                record["remote_schedule_id"] = response_id(
                    result, self.contract["operations"]["create_schedule"]["response_id"]
                )
                self.store.put("garmin-deliveries", key, record)
            remote = self.request("get_schedule", identifier=record["remote_schedule_id"])
            if not contains(remote, schedule):
                raise RemoteError("Published schedule could not be verified.", uncertain=True)
            record["state"] = "published"
            self.store.put("garmin-deliveries", key, record)
        except RemoteError as exc:
            record["state"] = (
                "uncertain"
                if exc.uncertain
                else "workout_created"
                if record.get("remote_workout_id")
                else "new"
            )
            self.store.put("garmin-deliveries", key, record)
            raise
        return {"workout_id": key, "state": "published", "date": record["date"]}

    def remove_cancelled(self, start):
        completed = {a.get("workout_id") for a in self.store.all("activities")}
        result = []
        for w in self.store.all("cancelled-workouts"):
            if day(w["date"]) < max(day(start), self.today()) or w["id"] in completed:
                continue
            path = self.store.path("garmin-deliveries", w["id"])
            if not path.exists():
                continue
            record = self.store.get("garmin-deliveries", w["id"])
            if record["state"] == "withdrawn":
                continue
            if record["state"] != "published":
                raise CoachError(
                    "Cancelled workout has an unfinished delivery; reconcile it before removal."
                )
            if record.get("account_id") != self.account_id:
                raise CoachError("Cancelled delivery belongs to another Garmin account.")
            self.verify_workout(record)
            try:
                remote = self.request("get_schedule", identifier=record["remote_schedule_id"])
                if not contains(remote, record["schedule_payload"]):
                    raise CoachError(
                        "Cancelled remote schedule changed; refusing automatic removal."
                    )
                self.request("delete_schedule", identifier=record["remote_schedule_id"])
            except RemoteError as exc:
                if exc.status != 404:
                    raise
            # Preserve shared remote workout content. Only remove this owned calendar entry.
            record["state"] = "withdrawn"
            self.store.put("garmin-deliveries", w["id"], record)
            result.append({"workout_id": w["id"], "state": "withdrawn"})
        return result

    def reconcile(self, workout_id, remote_workout_id, remote_schedule_id=None):
        with sync_lock(self.store):
            self.token = access_token(self.store, self.http)
            record = self.store.get("garmin-deliveries", workout_id)
            account = self.store.get("integrations", "garmin-account")
            if record.get("account_id") != account["user_id"]:
                raise CoachError("Delivery belongs to another Garmin account.")
            record["remote_workout_id"] = remote_workout_id
            self.verify_workout(record)
            if remote_schedule_id:
                remote = self.request("get_schedule", identifier=remote_schedule_id)
                schedule = render(
                    self.contract["schedule_body"],
                    workout_id=remote_workout_id,
                    date=record["date"],
                )
                if not contains(remote, schedule):
                    raise CoachError("Remote schedule does not match this workout/date.")
                record.update(
                    remote_schedule_id=remote_schedule_id,
                    schedule_payload=schedule,
                    state="published",
                )
            else:
                if record.get("schedule_payload") or record.get("state") == "creating_schedule":
                    raise CoachError(
                        "A schedule write may have succeeded; provide its remote schedule ID before retrying."
                    )
                record["state"] = "workout_created"
            self.store.put("garmin-deliveries", workout_id, record)
            return {"workout_id": workout_id, "state": record["state"]}
