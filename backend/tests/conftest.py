import pytest

from recruitment import config


@pytest.fixture(autouse=True)
def sample_clubs(monkeypatch):
    """Route tests use the sample players, so pair them with the sample clubs."""
    monkeypatch.setenv("RECRUITMENT_CLUBS_CSV", str(config.FIXTURE_CSV.parent / "sample_clubs.csv"))
