"""Behaviour tests for analyse_club(). Remove the skip marks as step 5 is built."""

import pytest

from recruitment.club_analysis import analyse_club


@pytest.mark.skip(reason="step 5: club analysis not built yet")
def test_thin_ageing_position_is_flagged_as_a_need(players):
    # Northbridge FC has one 33-year-old defensive midfielder playing limited minutes.
    result = analyse_club("Northbridge FC", players=players)

    assert "Defensive Midfield" in result["needs"]
