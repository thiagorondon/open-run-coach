# Author: Thiago Rondon
from pathlib import Path

from open_run_coach.data import RESOURCES, catalog, load_file


def test_evidence_ids_are_resolvable_and_have_explicit_limits():
    bibliography = load_file(RESOURCES / "science/bibliography.yaml")
    entries = {r["id"]: r for r in bibliography["references"]}
    for group in ["coaches", "workouts"]:
        for item in catalog(group).values():
            assert set(item["evidence"]) <= set(entries)
    for entry in entries.values():
        assert entry["population"] and entry["design"] and entry["limitations"]
        assert entry["pmid"] and entry["url"].startswith("https://")


def test_skill_has_valid_identity_and_local_reference():
    root = Path(__file__).parents[1]
    skill = root / "skills/open-run-coach/SKILL.md"
    content = skill.read_text()
    frontmatter = content.split("---", 2)[1]
    import yaml

    metadata = yaml.safe_load(frontmatter)
    assert metadata["name"] == skill.parent.name
    assert len(metadata["description"]) <= 1024
    assert (skill.parent / "references/workflows.md").exists()
