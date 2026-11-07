import pandas as pd
import pytest

from recruitment import config


@pytest.fixture
def players() -> pd.DataFrame:
    """The made-up 24-player dataset across three clubs."""
    return pd.read_csv(config.FIXTURE_CSV)


@pytest.fixture(autouse=True)
def use_market_value_as_prediction(monkeypatch):
    """Keep tests independent of whether Developer 2's model is trained."""
    monkeypatch.setattr("recruitment.valuation._predict", None)


@pytest.fixture(autouse=True)
def sample_clubs(monkeypatch):
    """Clubs for the sample players, all in the Premier League, instead of the real club table."""
    monkeypatch.setenv("RECRUITMENT_CLUBS_CSV", str(config.FIXTURE_CSV.parent / "sample_clubs.csv"))
