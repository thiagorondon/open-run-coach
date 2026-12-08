# Author: Thiago Rondon
from html.parser import HTMLParser
from pathlib import Path
import subprocess
import sys
from urllib.parse import urlsplit

import pytest

ROOT = Path(__file__).parents[1]


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []

    def handle_starttag(self, tag, attrs):
        for name, value in attrs:
            if name in ("href", "src"):
                self.links.append(value)


def build(tmp_path, repository="example/open-run-coach"):
    output = tmp_path / "site"
    result = subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts/build_pages.py"),
            "--repository",
            repository,
            "--output",
            str(output),
        ],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
    return output


def test_pages_only_publish_whitelisted_assets_and_resolve_subpath_links(tmp_path):
    output = build(tmp_path)
    assert (output / "index.html").exists() and (output / "privacy.html").exists()
    assert not list(output.rglob("*.fit")) and not list(output.rglob("*.json"))
    assert not (output / "src").exists() and not (output / "athlete").exists()
    for page in output.glob("*.html"):
        content = page.read_text()
        assert "{{" not in content
        parser = Links()
        parser.feed(content)
        for link in parser.links:
            if not urlsplit(link).scheme and not link.startswith("#"):
                assert (page.parent / link.split("#")[0]).exists(), (page, link)
    content = (output / "garmin.html").read_text()
    assert "https://example.github.io/open-run-coach/callback.html" in content
    assert "https://github.com/example/open-run-coach" in content


def test_pages_root_repository_and_no_unrelated_output(tmp_path):
    output = build(tmp_path, "example/example.github.io")
    assert "https://example.github.io/privacy.html" in (output / "garmin.html").read_text()
    (output / "private.json").write_text('{"not":"public"}')
    result = subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts/build_pages.py"),
            "--repository",
            "example/example.github.io",
            "--output",
            str(output),
        ],
        capture_output=True,
        text=True,
    )
    assert result.returncode != 0
    assert "unrelated files" in result.stderr


@pytest.mark.parametrize("repository", ["https://github.com/x/y", "../x", "x/../y"])
def test_pages_reject_bad_repository_names(tmp_path, repository):
    result = subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts/build_pages.py"),
            "--repository",
            repository,
            "--output",
            str(tmp_path / "out"),
        ],
        capture_output=True,
        text=True,
    )
    assert result.returncode != 0
