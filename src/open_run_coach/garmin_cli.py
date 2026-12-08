# Author: Thiago Rondon
"""Explicit network actions; status/preview stay offline and never print secrets."""

from datetime import date
import getpass
import os
from pathlib import Path
import sys

from .data import CoachError, load_file
from . import garmin_auth as auth
from .garmin_personal import pull
from .garmin_sync import GarminSync, contract_check


def add_commands(subparsers):
    p = subparsers.add_parser("garmin", help="Official Garmin Connect integration")
    commands = p.add_subparsers(dest="garmin_command", required=True)
    commands.add_parser("status", help="Offline connection status and next action")
    setup = commands.add_parser(
        "setup", help="Configure approved app privately; prompts for client secret"
    )
    setup.add_argument("--client-id", required=True)
    setup.add_argument("--redirect-uri", required=True)
    setup.add_argument(
        "--contract",
        type=Path,
        required=True,
        help="Private portal-verified endpoint and payload contract",
    )
    commands.add_parser(
        "connect", help="Create a PKCE authorization URL; authorize directly at Garmin"
    )
    commands.add_parser(
        "finish", help="Paste callback URL at a private prompt; codes never go in shell arguments"
    )
    commands.add_parser(
        "disconnect", help="Revoke Garmin registration, clear local OAuth credentials, keep history"
    )
    sync = commands.add_parser("sync", help="Preview a rolling calendar window; --apply sends it")
    sync.add_argument("--start", default=date.today().isoformat())
    sync.add_argument("--window-days", type=int, default=14)
    sync.add_argument("--apply", action="store_true")
    reconcile = commands.add_parser(
        "reconcile", help="Recover an uncertain write with verified remote IDs"
    )
    reconcile.add_argument("workout_id")
    reconcile.add_argument("--remote-workout-id", required=True)
    reconcile.add_argument("--remote-schedule-id")
    activities = commands.add_parser(
        "pull", help="Import real completed running FITs through Personal API"
    )
    activities.add_argument("--start", required=True)
    activities.add_argument("--end", default=date.today().isoformat())
    activities.add_argument("--key-file", type=Path)
    activities.add_argument("--utc-offset-minutes", type=int, default=0)


def execute(store, args):
    action = args.garmin_command
    if action == "status":
        return auth.status(store)
    if action == "setup":
        contract = contract_check(load_file(args.contract))
        secret = os.environ.get("ORC_GARMIN_CLIENT_SECRET")
        if not secret:
            if not sys.stdin.isatty():
                raise CoachError(
                    "Provide ORC_GARMIN_CLIENT_SECRET or use the private interactive prompt."
                )
            secret = getpass.getpass("Garmin client secret (private, never printed): ")
        return auth.configure(store, args.client_id, secret, args.redirect_uri, contract)
    if action == "connect":
        return auth.begin(store)
    if action == "finish":
        if not sys.stdin.isatty():
            raise CoachError(
                "Finish authorization in your terminal; never paste callback codes into chat or command arguments."
            )
        callback = getpass.getpass("Full Garmin callback URL (private, never printed): ")
        return auth.finish(store, callback)
    if action == "disconnect":
        return auth.disconnect(store)
    if action == "pull":
        key = (
            args.key_file.read_text().strip()
            if args.key_file
            else os.environ.get("ORC_GARMIN_PERSONAL_API_KEY")
        )
        return pull(
            store, args.start, args.end, key=key, utc_offset_minutes=args.utc_offset_minutes
        )
    sync = GarminSync(store)
    if action == "sync":
        return (
            sync.apply(args.start, args.window_days)
            if args.apply
            else sync.preview(args.start, args.window_days)
        )
    if action == "reconcile":
        return sync.reconcile(args.workout_id, args.remote_workout_id, args.remote_schedule_id)
    raise CoachError("Unknown Garmin action.")
