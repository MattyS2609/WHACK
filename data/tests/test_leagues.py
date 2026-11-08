"""The project's leagues are defined once and every consumer agrees."""

from data import data_pipeline
from data.contracts import DOMESTIC_LEAGUES

EXPECTED = {"GB1", "ES1", "IT1", "L1", "FR1", "NL1"}


def test_the_six_leagues_are_the_top_five_plus_the_eredivisie():
    assert set(DOMESTIC_LEAGUES) == EXPECTED
    assert DOMESTIC_LEAGUES["IT1"] == "Serie A"
    assert "PO1" not in DOMESTIC_LEAGUES


def test_the_pipeline_keeps_the_six_leagues_and_continental_context_only():
    assert data_pipeline.ALLOWED_COMPETITIONS == EXPECTED | {"CL", "EL", "USC", "FIWC", "EURO"}


def test_valuation_and_recruitment_use_the_same_leagues():
    from recruitment import config
    from valuation.features import DOMESTIC_COMPETITIONS

    assert set(DOMESTIC_COMPETITIONS) == EXPECTED
    assert set(config.LEAGUES) == EXPECTED
