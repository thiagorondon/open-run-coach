# Author: Thiago Rondon
"""Read completed runs through Garmin's official read-only Personal API."""

import base64
from datetime import datetime, timezone
import hashlib
import io
import json
from pathlib import Path
import tempfile
import time
from urllib.parse import urlencode
import zipfile

from .data import CoachError, atomic_write
from .fit import import_activity
from .garmin_http import Http
from .engine import day

BASE = "https://personal.connectapi.garmin.com"
TOKEN_PATH = "/personalapitoken-service/personal-api/personal-api-key/token"
LIST_PATH = "/activitylist-service/activities/search/activities"


def personal_token(store, key, http):
    fingerprint = hashlib.sha256(key.encode()).hexdigest()
    path = store.path("integrations", "garmin-personal-token")
    if path.exists():
        old = store.get("integrations", "garmin-personal-token")
        if old.get("fingerprint") == fingerprint and old.get("expires_at", 0) - time.time() > 3600:
            return old["access_token"]
    raw = http.request(
        "POST", BASE + TOKEN_PATH, headers={"Authorization": "ApiKey " + key}, binary=True
    )
    token = raw.decode().strip()
    try:
        payload = token.split(".")[1]
        expires = float(
            json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))["exp"]
        )
        if expires <= time.time():
            raise ValueError("expired")
    except (ValueError, IndexError, KeyError, UnicodeError) as exc:
        raise CoachError("Personal API did not return a valid unexpired bearer token.") from exc
    store.put(
        "integrations",
        "garmin-personal-token",
        {"fingerprint": fingerprint, "access_token": token, "expires_at": expires},
    )
    return token


def _extract_fit(data):
    if data[:2] != b"PK":
        return data
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        candidates = [
            x for x in archive.infolist() if x.filename.lower().endswith(".fit") and not x.is_dir()
        ]
        if len(candidates) != 1 or candidates[0].file_size > 50_000_000:
            raise CoachError("Activity archive must contain exactly one FIT of at most 50 MB.")
        return archive.read(candidates[0])


def extract_fit(data):
    try:
        return _extract_fit(data)
    except (zipfile.BadZipFile, RuntimeError, OSError) as exc:
        raise CoachError("Garmin activity ZIP is invalid or unreadable.") from exc


def pull(store, start, end, *, key, http=None, utc_offset_minutes=0):
    if not key:
        raise CoachError(
            "Set ORC_GARMIN_PERSONAL_API_KEY or provide --key-file outside the repo. The Personal API is read-only."
        )
    if not -840 <= utc_offset_minutes <= 840 or not 0 <= (day(end) - day(start)).days <= 31:
        raise CoachError("Pull at most 32 days with a valid UTC offset (-840..840).")
    http = http or Http()
    token = personal_token(store, key, http)
    outcomes = []
    deliveries = {
        str(d["remote_workout_id"]): d["workout_id"]
        for d in store.all("garmin-deliveries")
        if d.get("remote_workout_id")
    }
    for page in range(10):
        query = urlencode(
            {
                "start": page * 100,
                "limit": 100,
                "startDate": start,
                "endDate": end,
                "activityType": "running",
            }
        )
        rows = http.request("GET", BASE + LIST_PATH + "?" + query, token=token)
        if not isinstance(rows, list):
            raise CoachError("Activity API returned an unexpected list format.")
        for row in rows:
            identifier = row.get("activityId")
            if isinstance(identifier, bool) or not isinstance(identifier, int) or identifier <= 0:
                outcomes.append({"state": "skipped", "reason": "missing_activity_id"})
                continue
            key_id = "g-" + str(identifier)
            if store.path("garmin-imports", key_id).exists():
                outcomes.append({"garmin_activity_id": identifier, "state": "unchanged"})
                continue
            data = http.request(
                "GET",
                BASE + f"/download-service/files/activity/{identifier}",
                token=token,
                binary=True,
            )
            references = http.request(
                "GET", BASE + f"/activity-service/activity/{identifier}/workouts", token=token
            )
            refs = references if isinstance(references, list) else []
            ids = {str(w.get("workoutId")) for w in refs if isinstance(w, dict)}
            matches = {deliveries[x] for x in ids if x in deliveries}
            workout = (
                store.get("planned-workouts", next(iter(matches))) if len(matches) == 1 else None
            )
            with tempfile.TemporaryDirectory(prefix="orc-activity-") as temp:
                path = Path(temp) / "activity.fit"
                atomic_write(path, extract_fit(data))
                activity = import_activity(path, workout, utc_offset_minutes=utc_offset_minutes)
            # Source timestamps, FIT semantics and explicit remote workout IDs establish association.
            if not day(start) <= day(activity["date"]) <= day(end):
                continue
            duplicate = next(
                (
                    a
                    for a in store.all("activities")
                    if a["id"] == activity["id"] or a["start_utc"] == activity["start_utc"]
                ),
                None,
            )
            if duplicate:
                activity = duplicate
            else:
                activity["garmin_activity_id"] = identifier
                activity["source"] = "garmin_personal_api"
                store.put("activities", activity["id"], activity)
            store.put(
                "garmin-imports",
                key_id,
                {
                    "activity_id": activity["id"],
                    "garmin_activity_id": identifier,
                    "imported_at": datetime.now(timezone.utc).isoformat(),
                },
            )
            outcomes.append(
                {
                    "garmin_activity_id": identifier,
                    "activity_id": activity["id"],
                    "state": "unchanged" if duplicate else "imported",
                    "workout_id": activity.get("workout_id"),
                    "feedback_pending": not store.path("feedback", activity["id"]).exists(),
                }
            )
        if len(rows) < 100:
            return {
                "activities": outcomes,
                "completed_scan": True,
                "automatic_subjective_feedback": False,
            }
    return {
        "activities": outcomes,
        "completed_scan": False,
        "reason": "1000-activity limit; narrow the date range",
    }
