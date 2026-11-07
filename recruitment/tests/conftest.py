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
