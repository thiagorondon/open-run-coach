#!/usr/bin/env python3
# Author: Thiago Rondon
"""Archive the public project only, excluding environments, caches and generated state."""

import argparse
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[1]
ROOT_FILES = {
    "README.md",
    "README.pt-BR.md",
    "LICENSE",
    "THIRD_PARTY.md",
    "CONTRIBUTING.md",
    "AGENTS.md",
    "SECURITY.md",
    "CHANGELOG.md",
    "MANIFEST.in",
    "pyproject.toml",
    ".gitignore",
}
PUBLIC_DIRS = {"src", "tests", "scripts", "docs", "skills", "examples", ".github", "site"}
SKIP_PARTS = {"__pycache__", ".pytest_cache", ".ruff_cache", ".git", ".venv"}


def archive(destination):
    destination = Path(destination).resolve()
    if destination == ROOT or ROOT in destination.parents:
        raise ValueError("Put the ZIP outside the project directory.")
    paths = []
    for path in sorted(ROOT.rglob("*")):
        rel = path.relative_to(ROOT)
        if not path.is_file() or path.is_symlink() or set(rel.parts) & SKIP_PARTS:
            continue
        if any(part.endswith(".egg-info") for part in rel.parts):
            continue
        if rel.parts[0] not in PUBLIC_DIRS and str(rel) not in ROOT_FILES:
            continue
        if path.suffix in {".pyc", ".pyo", ".zip"}:
            continue
        if path.suffix == ".fit" and not (
            rel.parts[0] == "examples" and path.name.startswith("synthetic-")
        ):
            continue
        paths.append((path, rel))
    with zipfile.ZipFile(destination, "w", compression=zipfile.ZIP_DEFLATED) as output:
        for path, rel in paths:
            info = zipfile.ZipInfo(
                "open-run-coach/" + rel.as_posix(), date_time=(2026, 12, 7, 0, 0, 0)
            )
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            output.writestr(info, path.read_bytes())
    return destination, len(paths)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output", type=Path, default=ROOT.parent / "open-run-coach.zip")
    dest, count = archive(p.parse_args().output)
    print(f"{dest}: {count} public project files")
