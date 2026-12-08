# Author: Thiago Rondon
"""Bounded official Garmin HTTP transport; no secrets or response bodies in errors."""

import json
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from .data import CoachError

HOSTS = {"apis.garmin.com", "connectapi.garmin.com", "personal.connectapi.garmin.com"}


class RemoteError(CoachError):
    def __init__(self, message, *, status=None, uncertain=False):
        super().__init__(message)
        self.status = status
        self.uncertain = uncertain


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class Http:
    def request(
        self, method, url, *, token=None, payload=None, form=None, headers=None, binary=False
    ):
        parts = urlsplit(url)
        if (
            parts.scheme != "https"
            or parts.hostname not in HOSTS
            or parts.username
            or parts.password
            or parts.port not in (None, 443)
        ):
            raise CoachError(
                "Credentials may only be sent to supported official Garmin HTTPS hosts."
            )
        data = None
        h = {"Accept": "*/*", "User-Agent": "OpenRunCoach/0.2.0"}
        if headers:
            h.update(headers)
        if token:
            h["Authorization"] = "Bearer " + token
        if form is not None:
            data = urlencode(form).encode()
            h["Content-Type"] = "application/x-www-form-urlencoded"
        elif payload is not None:
            data = json.dumps(payload, allow_nan=False).encode()
            h["Content-Type"] = "application/json"
        try:
            with build_opener(NoRedirect()).open(
                Request(url, data=data, headers=h, method=method), timeout=25
            ) as response:
                body = response.read(50_000_001)
                if len(body) > 50_000_000:
                    raise RemoteError(
                        "Garmin response exceeds 50 MB.", uncertain=method not in ("GET", "DELETE")
                    )
                if binary:
                    return body
                if not body:
                    return {}
                try:
                    return json.loads(body)
                except (ValueError, UnicodeError) as exc:
                    raise RemoteError(
                        "Garmin returned an unexpected response format.",
                        uncertain=method not in ("GET", "DELETE"),
                    ) from exc
        except HTTPError as exc:
            guidance = {
                401: "Reconnect your Garmin account.",
                403: "Check application entitlement and user permissions.",
                429: "Garmin rate limit: wait and retry; no automatic write retry.",
            }.get(exc.code, "Check Garmin service status and the approved API contract.")
            raise RemoteError(
                f"Garmin HTTP {exc.code}. {guidance}",
                status=exc.code,
                uncertain=exc.code >= 500 and method not in ("GET", "DELETE"),
            ) from None
        except (URLError, TimeoutError, OSError) as exc:
            raise RemoteError(
                "Garmin network request did not complete. No automatic write retry.",
                uncertain=method not in ("GET", "DELETE"),
            ) from exc
