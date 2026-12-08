# Author: Thiago Rondon
from pathlib import Path
import pytest

from open_run_coach.data import load_file


@pytest.fixture
def profile():
    return load_file(Path(__file__).parents[1] / "examples/synthetic-profile.yaml")
