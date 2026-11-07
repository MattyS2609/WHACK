"""Synthetic upstream tables; all generated data and models live under pytest tmp_path."""
import gzip
import io
import json
from zipfile import ZipFile
from unittest.mock import patch

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from data.contracts import VALUATION_FEATURES, VALUATION_TARGET
from data.data_pipeline import build_dataset, download_tables, _filter_appearances, _aggregate_appearances
from valuation.data import load_data
from valuation.train_model import train_model
from valuation import predict_player_value
from recruitment.valuation import model_input
from recruitment.recruitment_engine import recommend_players
from backend.main import app
from backend.routes.recruitment import get_players


def source_tables(root):
    raw = root / 'raw'; raw.mkdir()
    players = pd.DataFrame([{
        'player_id': p, 'name': f'TEST ONLY {p}', 'position': 'Midfield',
        'sub_position': 'Defensive Midfield', 'current_club_name': 'TEST A' if p == 1 else 'TEST B',
        'date_of_birth': '2000-12-01', 'market_value_in_eur': 1000000 * p,
    } for p in range(1, 7)])
    players.to_csv(raw/'players.csv', index=False)
    appearances, games, values = [], [], []
    for year in range(2020, 2025):
        for match in range(1, 21):
            game_id = year * 100 + match
            games.append({'game_id': game_id, 'competition_id': 'GB1', 'round': 'Regular season'})
            for p in range(1, 7):
                appearances.append({'game_id': game_id, 'player_id': p,
                    'player_club_id': 100 + p,
                    'date': f'{year}-08-{match:02}', 'minutes_played': 90,
                    'goals': p % 3, 'assists': p % 2})
        for p in range(1, 7):
            # Earlier/same-day values must never be labels for that season's features.
            for date, value in [(f'{year+1}-01-01', 1), (f'{year+1}-06-30', 2),
                                (f'{year+1}-07-15', 1000000 * p + year)]:
                values.append({'player_id': p, 'date': date, 'market_value_in_eur': value})
    # Exact repeated source row must not inflate appearance eligibility or totals.
    appearances.append(appearances[0].copy())
    pd.DataFrame(appearances).to_csv(raw/'appearances.csv', index=False)
    pd.DataFrame(games).to_csv(raw/'games.csv', index=False)
    pd.DataFrame(values).to_csv(raw/'player_valuations.csv', index=False)
    return raw


def test_pipeline_training_recruitment_and_http(tmp_path, monkeypatch):
    raw = source_tables(tmp_path)
    processed = tmp_path/'processed'
    cleaned = build_dataset(raw, tmp_path/'cleaned.csv', processed)
    assert len(cleaned) == 30
    assert cleaned.minutes_played.eq(1800).all()
    assert cleaned.total_filtered_appearances.eq(100).all()
    assert cleaned.yellow_cards.isna().all()
    assert cleaned.loc[cleaned.season_start_year == 2020, 'age_at_season_start'].eq(19).all()
    training = load_data(processed/'valuation_training.csv')
    assert len(training) == 30
    assert (training.valuation_date > training.feature_cutoff_date).all()
    assert training[VALUATION_TARGET].gt(1000000).all()
    assert not {'club', 'league', 'position', 'current_club_name'} & set(VALUATION_FEATURES)
    model = tmp_path/'TEST_ONLY.joblib'
    report = train_model(processed/'valuation_training.csv', model)
    assert report['test']['rows'] > 0
    monkeypatch.setenv('VALUATION_MODEL_PATH', str(model))
    row = cleaned.iloc[-1].to_dict()
    assert list(model_input(row)) == list(VALUATION_FEATURES)
    assert predict_player_value(row) == predict_player_value(model_input(row))
    request = {'club': 'TEST A', 'position': 'Defensive Midfield', 'budget': 100000000, 'max_age': 30}
    result = recommend_players(request, cleaned)
    assert len(result['recommendations']) == 5
    assert all(r['club'] != 'TEST A' for r in result['recommendations'])
    app.dependency_overrides[get_players] = lambda: cleaned
    try:
        with TestClient(app) as client:
            assert client.get('/clubs').json() == ['TEST A', 'TEST B']
            assert client.get('/clubs/TEST A/needs').status_code == 200
            response = client.post('/recommendations', json=request)
            assert response.status_code == 200, response.text
            assert response.json() == result
    finally:
        app.dependency_overrides.clear()
    assert json.loads((processed/'pipeline_report.json').read_text())['training_rows'] == 30


def test_training_eligibility_does_not_use_future_appearances(tmp_path):
    raw = source_tables(tmp_path)
    build_dataset(raw, tmp_path/'cleaned.csv', tmp_path/'processed', minimum_appearances=40)
    training = load_data(tmp_path/'processed/valuation_training.csv')
    assert len(training) == 24
    assert '2020/21' not in set(training.season)


def test_competition_and_knockout_rules():
    rounds = ['Round of 16', '1/8-finals', 'Quarter-finals', 'Semi-finals', 'Final', 'Third-place play-off', 'Group Stage']
    games = pd.DataFrame({'game_id': range(1, 8), 'competition_id': ['EURO']*7, 'round': rounds})
    appearances = pd.DataFrame({
        'game_id': range(1, 8), 'player_id': [1]*7, 'player_club_id': [101]*7
    })
    assert _filter_appearances(appearances, games)['round'].tolist() == rounds[2:5]
    games['competition_id'] = 'UNKNOWN'
    assert _filter_appearances(appearances, games).empty


def test_missing_stats_stay_unknown_and_recruitment_does_not_crash(tmp_path, monkeypatch):
    raw = source_tables(tmp_path)
    frame = pd.read_csv(raw/'appearances.csv')
    frame['goals'] = frame['goals'].astype(float)
    frame.loc[frame.player_id == 2, 'goals'] = np.nan
    frame.to_csv(raw/'appearances.csv', index=False)
    cleaned = build_dataset(raw, tmp_path/'cleaned.csv', tmp_path/'processed')
    assert cleaned.loc[cleaned.player_id == 2, 'goals'].isna().all()
    monkeypatch.setattr('recruitment.valuation._predict', None)
    recs = recommend_players({'club':'TEST A', 'position':'Defensive Midfield', 'budget':100000000}, cleaned)['recommendations']
    unknown = next(r for r in recs if r['player_id'] == 2)
    assert unknown['stats']['goals'] is None
    assert unknown['score_breakdown']['performance'] == 50
    assert any('missing' in text for text in unknown['weaknesses'])
    json.dumps(recs, allow_nan=False)


def test_conflicting_duplicates_fail(tmp_path):
    raw = source_tables(tmp_path)
    frame = pd.read_csv(raw/'appearances.csv')
    duplicate = frame.iloc[0].copy(); duplicate['goals'] += 1
    pd.concat([frame, duplicate.to_frame().T]).to_csv(raw/'appearances.csv', index=False)
    with pytest.raises(ValueError, match='Conflicting appearances'):
        build_dataset(raw, tmp_path/'out.csv', tmp_path/'processed')


@pytest.mark.parametrize('partial', [True, False])
def test_archive_download_terminates(tmp_path, partial):
    stream = io.BytesIO()
    with ZipFile(stream, 'w') as archive:
        archive.writestr('players.csv.gz', gzip.compress(b'player_id,name\n1,TEST ONLY\n'))
    payload = stream.getvalue()
    class Response:
        headers = {'Content-Range': f'bytes 0-{len(payload)-1}/{len(payload)}'} if partial else {}
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def read(self): return payload
    with patch('data.data_pipeline.urllib.request.urlopen', return_value=Response()) as fetch:
        download_tables(tmp_path, tables=['players'])
        assert fetch.call_count == 1
    assert pd.read_csv(tmp_path/'players.csv.gz').iloc[0]['name'] == 'TEST ONLY'


@pytest.mark.parametrize("header,payload", [
    ("bytes 1-9/10", b"123456789"),
    ("bytes 0-9/10", b"short"),
    ("bytes nonsense", b"data"),
])
def test_download_rejects_invalid_ranges(tmp_path, header, payload):
    class Response:
        headers = {"Content-Range": header}
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def read(self): return payload
    with patch("data.data_pipeline.urllib.request.urlopen", return_value=Response()):
        with pytest.raises(RuntimeError):
            download_tables(tmp_path, tables=["players"])


def test_latest_season_without_future_label_is_excluded(tmp_path):
    raw = source_tables(tmp_path)
    values = pd.read_csv(raw / "player_valuations.csv")
    values = values[values.date < "2025-07-01"]
    values.to_csv(raw / "player_valuations.csv", index=False)
    cleaned = build_dataset(raw, tmp_path / "cleaned.csv", tmp_path / "processed")
    training = load_data(tmp_path / "processed/valuation_training.csv")
    assert len(cleaned) == 30  # Still useful for recruitment.
    assert len(training) == 24  # No invented targets for the latest six rows.
    assert "2024/25" not in set(training.season)


def test_target_beyond_365_days_is_not_used():
    from data.data_pipeline import build_training_dataset
    features = pd.DataFrame([{
        "player_id": 1, "season": "2020/21", "age_at_season_start": 20,
        "minutes_played": 1800, "goals": 2, "assists": 1,
        "feature_cutoff_date": pd.Timestamp("2021-06-30"), "appearances_at_cutoff": 20,
    }])
    features["player_id"] = features.player_id.astype("Int64")
    values = pd.DataFrame([{"player_id": 1, "date": "2022-07-01", "market_value_in_eur": 1000000}])
    assert build_training_dataset(features, values).empty
