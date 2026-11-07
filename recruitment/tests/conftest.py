import pandas as pd
import pytest

from recruitment import config


@pytest.fixture
def players() -> pd.DataFrame:
    """The made-up 24-player dataset across three clubs."""
    return pd.read_csv(config.FIXTURE_CSV)
