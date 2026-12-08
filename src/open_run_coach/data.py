# Author: Thiago Rondon
"""Validated resources and private, atomic, portable persistence."""

from __future__ import annotations

import hashlib
import json
import math
import os
from pathlib import Path
import re
import tempfile

import jsonschema
import yaml

RESOURCES = Path(__file__).parent / "resources"
# Source checkout, when present. Installed wheels have no repository data root.
SOURCE_REPO = Path(__file__).resolve().parents[2]


class CoachError(ValueError):
    """An actionable input or safety error, displayed without a traceback."""


def finite_tree(value):
    if isinstance(value, float) and not math.isfinite(value):
        raise CoachError("NaN/Infinity are not allowed.")
    if isinstance(value, dict):
        for item in value.values():
            finite_tree(item)
    if isinstance(value, list):
        for item in value:
            finite_tree(item)


def canonical(value):
    finite_tree(value)
    return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False, indent=2) + "\n"


def digest(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()[:16]


def load_file(path):
    try:
        value = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
        finite_tree(value)
        return value
    except (OSError, yaml.YAMLError) as exc:
        raise CoachError(f"Cannot read {path}: {exc}") from exc


def validate(value, schema):
    finite_tree(value)
    try:
        jsonschema.Draft202012Validator(
            json.loads((RESOURCES / "schemas" / f"{schema}.json").read_text())
        ).validate(value)
    except jsonschema.ValidationError as exc:
        location = ".".join(str(p) for p in exc.absolute_path)
        raise CoachError(f"Invalid {schema} {location}: {exc.message}") from exc
    return value


def catalog(kind, extra=None):
    result = {}
    roots = [RESOURCES / kind]
    if extra:
        roots.append(Path(extra) / kind)
    for root in roots:
        for path in sorted(root.glob("*.yaml")):
            item = validate(load_file(path), "coach" if kind == "coaches" else "template")
            if item["id"] in result:
                raise CoachError(f"Duplicate module ID: {item['id']}")
            result[item["id"]] = item
    return result


def safe_id(value):
    if not re.fullmatch(r"[a-zA-Z0-9_-]{1,100}", value):
        raise CoachError("Invalid identifier.")
    return value


def atomic_write(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    fd, name = tempfile.mkstemp(dir=path.parent, prefix=".orc-")
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(name, path)
    finally:
        if os.path.exists(name):
            os.unlink(name)


class Store:
    def __init__(self, home=None):
        default = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share"))
        self.root = (
            Path(home or os.environ.get("ORC_HOME", default / "open-run-coach"))
            .expanduser()
            .resolve()
        )
        candidates = [SOURCE_REPO] if (SOURCE_REPO / "pyproject.toml").exists() else []
        for parent in (Path.cwd(), *Path.cwd().parents):
            if (parent / ".git").exists() or (parent / "pyproject.toml").exists():
                candidates.append(parent.resolve())
                break
        if any(self.root == p or p in self.root.parents for p in candidates):
            raise CoachError(
                "Private data must be outside the repository. Set ORC_HOME to another directory."
            )

    def path(self, group, key):
        return self.root / safe_id(group) / (safe_id(key) + ".json")

    def put(self, group, key, value):
        # All state is under one private parent, even on first use.
        self.root.mkdir(parents=True, exist_ok=True, mode=0o700)
        atomic_write(self.path(group, key), canonical(value).encode())

    def get(self, group, key):
        path = self.path(group, key)
        if not path.exists():
            raise CoachError(f"Missing {group}/{key}. Complete onboarding or import first.")
        return load_file(path)

    def all(self, group):
        return [load_file(p) for p in sorted((self.root / safe_id(group)).glob("*.json"))]

    def profile(self):
        return validate(self.get("athlete", "profile"), "athlete")
