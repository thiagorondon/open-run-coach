#!/usr/bin/env python3
# Author: Thiago Rondon
"""Build only the static public site; never copy the checkout or athlete state."""

import argparse
import html
import os
from pathlib import Path
import re
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "site"


def build(destination, repository, base_url=None):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*/[A-Za-z0-9][A-Za-z0-9_.-]*", repository):
        raise ValueError("Repository must be OWNER/NAME, without a URL or traversal.")
    owner, name = repository.split("/")
    if name in (".", ".."):
        raise ValueError("Invalid repository name.")
    repo_url = "https://github.com/" + repository
    site_url = base_url or (
        "https://"
        + owner
        + ".github.io/"
        + ("" if name.lower() == owner.lower() + ".github.io" else name + "/")
    )
    parsed = urlsplit(site_url)
    if (
        parsed.scheme != "https"
        or not parsed.netloc
        or parsed.query
        or parsed.fragment
        or parsed.username
        or parsed.password
    ):
        raise ValueError("Published base URL must be a clean HTTPS URL.")
    site_url = site_url.rstrip("/") + "/"
    dest = Path(destination).resolve()
    if dest == ROOT or dest == SOURCE or SOURCE in dest.parents or dest in SOURCE.parents:
        raise ValueError("Output must be a separate build directory, not the repository/source.")
    paths = [p for p in sorted(SOURCE.rglob("*")) if p.is_file()]
    if any(
        p.is_symlink() or p.suffix not in (".html", ".css", ".js", ".svg", ".txt") for p in paths
    ):
        raise ValueError("Only regular static site assets may be published.")
    expected = {p.relative_to(SOURCE).as_posix() for p in paths} | {".nojekyll", "robots.txt"}
    if dest.exists():
        unknown = [
            p
            for p in dest.rglob("*")
            if p.is_file() and p.relative_to(dest).as_posix() not in expected
        ]
        if unknown:
            raise ValueError("Output contains unrelated files; choose a fresh directory.")
    replacements = {
        "{{REPOSITORY_URL}}": repo_url,
        "{{SOURCE_BASE}}": repo_url + "/blob/main/",
        "{{ISSUES_URL}}": repo_url + "/issues",
        "{{SITE_URL}}": site_url,
        "{{PRIVACY_URL}}": site_url + "privacy.html",
        "{{CALLBACK_URL}}": site_url + "callback.html",
    }
    dest.mkdir(parents=True, exist_ok=True)
    for path in paths:
        text = path.read_text(encoding="utf-8")
        for token, value in replacements.items():
            text = text.replace(token, html.escape(value, quote=True))
        if re.search(r"\{\{[A-Z_]+\}\}", text):
            raise ValueError("Unresolved site placeholder: " + str(path.relative_to(SOURCE)))
        output = dest / path.relative_to(SOURCE)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(text, encoding="utf-8")
    (dest / ".nojekyll").write_text("")
    (dest / "robots.txt").write_text(
        "User-agent: *\nDisallow: " + urlsplit(site_url).path + "callback.html\n"
    )
    return {
        "output": str(dest),
        "website": site_url,
        "privacy": site_url + "privacy.html",
        "callback": site_url + "callback.html",
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--repository",
        default=os.environ.get("GITHUB_REPOSITORY"),
        required=not bool(os.environ.get("GITHUB_REPOSITORY")),
    )
    parser.add_argument("--output", type=Path, default=ROOT / "_site")
    parser.add_argument("--base-url", help="Optional published custom HTTPS site URL")
    args = parser.parse_args()
    import json

    print(json.dumps(build(args.output, args.repository, args.base_url), indent=2))
