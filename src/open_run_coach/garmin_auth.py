# Author: Thiago Rondon
"""Official OAuth2 PKCE from Garmin's public specification; credentials stay private."""

import base64
import hashlib
import hmac
import os
import secrets
import time
from urllib.parse import parse_qs, urlencode, urlsplit

from .data import CoachError
from .garmin_http import Http

AUTHORIZE = "https://connect.garmin.com/oauth2Confirm"
TOKEN = "https://connectapi.garmin.com/di-oauth2-service/oauth/token"
USER_ID = "https://apis.garmin.com/wellness-api/rest/user/id"
PERMISSIONS = "https://apis.garmin.com/wellness-api/rest/user/permissions"
REGISTRATION = "https://apis.garmin.com/wellness-api/rest/user/registration"


def config(store):
    if not store.path("integrations", "garmin-config").exists():
        raise CoachError(
            "Garmin setup is pending. Request Starter access, then run orc garmin setup. No Garmin password is required."
        )
    return store.get("integrations", "garmin-config")


def configure(store, client_id, client_secret, redirect_uri, contract=None):
    uri = urlsplit(redirect_uri)
    if (
        not client_id
        or not client_secret
        or uri.fragment
        or uri.username
        or uri.password
        or uri.query
    ):
        raise CoachError("Client ID/secret and a clean registered redirect URI are required.")
    if not (
        uri.scheme == "https"
        and uri.hostname
        or uri.scheme == "http"
        and uri.hostname in ("127.0.0.1", "localhost")
    ):
        raise CoachError(
            "Redirect must use HTTPS, or localhost HTTP if Garmin explicitly registered it."
        )
    value = {
        "client_id": client_id,
        "client_secret": client_secret,
        "redirect_uri": redirect_uri,
        "contract": contract,
    }
    if store.path("integrations", "garmin-config").exists():
        raise CoachError("Garmin is already configured. Disconnect before changing applications.")
    store.put("integrations", "garmin-config", value)
    return {"configured": True, "credentials_printed": False, "next": "orc garmin connect"}


def begin(store):
    cfg = config(store)
    verifier = secrets.token_urlsafe(48)
    challenge = (
        base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    )
    state = secrets.token_urlsafe(32)
    store.put(
        "integrations",
        "garmin-pending-auth",
        {"verifier": verifier, "state": state, "created_at": time.time()},
    )
    query = {
        "response_type": "code",
        "client_id": cfg["client_id"],
        "redirect_uri": cfg["redirect_uri"],
        "state": state,
        "code_challenge": challenge,
        "code_challenge_method": "S256",
    }
    return {
        "authorization_url": AUTHORIZE + "?" + urlencode(query),
        "next": "Authorize in Garmin; then run orc garmin finish and paste the full callback URL at the private prompt.",
        "expires_in_seconds": 600,
    }


def secret(cfg):
    return os.environ.get("ORC_GARMIN_CLIENT_SECRET") or cfg["client_secret"]


def save_tokens(store, response):
    if (
        not isinstance(response, dict)
        or not response.get("access_token")
        or not response.get("refresh_token")
    ):
        raise CoachError(
            "OAuth response did not contain the required tokens. Reconnect; no token was printed."
        )
    lifetime = response.get("expires_in")
    if isinstance(lifetime, bool) or not isinstance(lifetime, (int, float)) or lifetime <= 0:
        raise CoachError("OAuth response has no valid expires_in.")
    saved = {k: response[k] for k in ("access_token", "refresh_token")}
    saved.update(expires_at=time.time() + lifetime, scope=response.get("scope", ""))
    store.put("integrations", "garmin-tokens", saved)
    return saved


def finish(store, callback_url, http=None):
    http = http or Http()
    cfg = config(store)
    pending = store.get("integrations", "garmin-pending-auth")
    if not 0 <= time.time() - pending["created_at"] <= 600:
        raise CoachError("Authorization expired. Run orc garmin connect again.")
    uri, expected = urlsplit(callback_url), urlsplit(cfg["redirect_uri"])
    if (uri.scheme, uri.netloc, uri.path) != (
        expected.scheme,
        expected.netloc,
        expected.path,
    ) or uri.fragment:
        raise CoachError("Callback URL does not match the registered redirect URI.")
    query = parse_qs(uri.query)
    if query.get("error"):
        raise CoachError("Garmin authorization was declined. No account connected.")
    if len(query.get("state", [])) != 1 or not hmac.compare_digest(
        query["state"][0], pending["state"]
    ):
        raise CoachError("Authorization state mismatch. Start a new connection.")
    if len(query.get("code", [])) != 1:
        raise CoachError("Callback is missing its authorization code.")
    response = http.request(
        "POST",
        TOKEN,
        form={
            "grant_type": "authorization_code",
            "client_id": cfg["client_id"],
            "client_secret": secret(cfg),
            "redirect_uri": cfg["redirect_uri"],
            "code": query["code"][0],
            "code_verifier": pending["verifier"],
        },
    )
    tokens = save_tokens(store, response)
    identity = http.request("GET", USER_ID, token=tokens["access_token"])
    permissions = http.request("GET", PERMISSIONS, token=tokens["access_token"])
    if not isinstance(identity, dict) or not identity.get("userId"):
        raise CoachError("Garmin identity could not be verified.")
    store.put(
        "integrations",
        "garmin-account",
        {"user_id": identity["userId"], "permissions": permissions},
    )
    store.path("integrations", "garmin-pending-auth").unlink(missing_ok=True)
    return {"connected": True, "permissions": permissions, "tokens_printed": False}


def access_token(store, http=None):
    http = http or Http()
    cfg = config(store)
    if not store.path("integrations", "garmin-tokens").exists():
        raise CoachError("Garmin account is not authorized. Run orc garmin connect.")
    tokens = store.get("integrations", "garmin-tokens")
    if tokens["expires_at"] - time.time() > 600:
        return tokens["access_token"]
    response = http.request(
        "POST",
        TOKEN,
        form={
            "grant_type": "refresh_token",
            "client_id": cfg["client_id"],
            "client_secret": secret(cfg),
            "refresh_token": tokens["refresh_token"],
        },
    )
    return save_tokens(store, response)["access_token"]


def status(store):
    configured = store.path("integrations", "garmin-config").exists()
    authorized = store.path("integrations", "garmin-tokens").exists()
    account = store.path("integrations", "garmin-account").exists()
    return {
        "configured": configured,
        "authorized": authorized and account,
        "contract_configured": bool(config(store).get("contract")) if configured else False,
        "access_required": not configured,
        "provider": "Garmin Connect Training API (official OAuth2)",
        "watch_delivery": "Garmin Connect app sync; never inferred from API acceptance",
        "next": "orc garmin setup"
        if not configured
        else "orc garmin connect"
        if not account
        else "orc garmin sync --start YYYY-MM-DD",
    }


def disconnect(store, http=None):
    if store.path("integrations", "garmin-tokens").exists():
        http = http or Http()
        http.request("DELETE", REGISTRATION, token=access_token(store, http))
    for key in ("garmin-config", "garmin-tokens", "garmin-account", "garmin-pending-auth"):
        store.path("integrations", key).unlink(missing_ok=True)
    return {"disconnected": True, "remote_workouts_deleted": False, "history_preserved": True}
