"""Synthetic integration fixtures are temporary and never become production data."""
import json
import os
from pathlib import Path
import tempfile
import subprocess
import sys

import numpy as np

from valuation.tests.synthetic_data import random_testing_frame
import unittest
from unittest.mock import patch

import joblib
import pandas as pd

from valuation import predict_player_value
from valuation.data import chronological_split, load_data
from valuation.train_model import metrics, train_model


def synthetic_frame():
    rows = []
    for month in range(1, 11):
        for player in range(4):
            rows.append({
                "player_id": str(player if month < 9 else player + 2),
                "valuation_date": f"2024-{month:02d}-20",
                "feature_cutoff_date": f"2024-{month:02d}-01",
                "currency": "EUR", "next_market_value_in_eur": 100000 + player * 20000 + month * 1000,
                "age_at_season_start": 20 + player, "minutes_played": month * 90,
                "goals": player, "assists": None if player == 0 else player,
                "position": "Midfielder", "league": "Synthetic", "club": f"Club {player}",
            })
    return pd.DataFrame(rows)


class ValuationTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.csv = self.root / "synthetic.csv"
        synthetic_frame().to_csv(self.csv, index=False)

    def test_splits_keep_dates_together(self):
        train, validation, test = chronological_split(load_data(self.csv))
        self.assertLess(train.valuation_date.max(), validation.valuation_date.min())
        self.assertLess(validation.valuation_date.max(), test.valuation_date.min())
        self.assertEqual(len(train) + len(validation) + len(test), 40)

    def test_invalid_data_is_rejected(self):
        for column, value in [("feature_cutoff_date", "2030-01-01"),
                              ("currency", "GBP"), ("next_market_value_in_eur", -1),
                              ("age_at_season_start", float("inf")), ("player_id", None)]:
            with self.subTest(column=column):
                frame = synthetic_frame()
                frame[column] = frame[column].astype(object)
                frame.loc[0, column] = value
                frame.to_csv(self.csv, index=False)
                with self.assertRaises(ValueError):
                    load_data(self.csv)
        frame = synthetic_frame()
        pd.concat([frame, frame.iloc[:1]]).to_csv(self.csv, index=False)
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            load_data(self.csv)

    def test_zero_targets_and_player_weighting(self):
        self.assertIsNone(metrics([0, 0], [1, 2], [1, 2])["wape_percent"])
        result = metrics([0, 0, 0], [0, 0, 9], [1, 1, 2])
        self.assertEqual(result["mae_eur"], 3)
        self.assertEqual(result["player_balanced_mae_eur"], 4.5)

    def test_end_to_end_and_target_exclusion(self):
        model = self.root / "model.joblib"
        report = train_model(self.csv, model)
        self.assertEqual(set(report["validation"]), {"MedianBaseline", "PreviousValueBaseline", "RandomForest", "XGBoost", "XGBoostRegularized", "XGBoostLog"})
        self.assertIsNotNone(report["test_unseen_players"])
        self.assertEqual(report, json.loads(model.with_suffix(".evaluation.json").read_text()))
        artifact = joblib.load(model)
        self.assertNotIn("next_market_value_in_eur", artifact["features"])
        # Training-only numeric median verifies that later windows did not fit the imputer.
        numeric = artifact["pipeline"].named_steps["preprocessing"].named_transformers_["numeric"]
        self.assertEqual(numeric.statistics_[1], 315)
        player = synthetic_frame().iloc[0].to_dict()
        player.update(club="Unseen Club", assists=None)
        with patch.dict(os.environ, {"VALUATION_MODEL_PATH": str(model)}):
            result = predict_player_value(player)
            player["next_market_value_in_eur"] = 999999999999
            self.assertEqual(result, predict_player_value(player))
            self.assertGreaterEqual(result["predicted_value"], 0)
            self.assertEqual(result["currency"], "EUR")
            del player["age_at_season_start"]
            with self.assertRaisesRegex(ValueError, "age_at_season_start"):
                predict_player_value(player)

    def test_random_data_learns_and_cli_round_trip(self):
        frame = random_testing_frame()
        frame.to_csv(self.csv, index=False)
        model = self.root / "TEST_ONLY_random.joblib"
        report_path = self.root / "TEST_ONLY_report.json"
        completed = subprocess.run(
            [sys.executable, "-m", "valuation.train_model", "--data", str(self.csv),
             "--model", str(model), "--report", str(report_path)],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        report = json.loads(report_path.read_text())
        baseline = report["validation"]["MedianBaseline"]["mae_eur"]
        for name in ["RandomForest", "XGBoost"]:
            self.assertLess(report["validation"][name]["mae_eur"], baseline * .5)
        self.assertLess(report["test"]["wape_percent"], 15)
        artifact = joblib.load(model)
        test = chronological_split(load_data(self.csv))[2]
        expected = np.maximum(0, artifact["pipeline"].predict(test[artifact["features"]]))
        with patch.dict(os.environ, {"VALUATION_MODEL_PATH": str(model)}):
            actual = [predict_player_value(row)["predicted_value"] for row in test.to_dict("records")]
        np.testing.assert_allclose(actual, expected, rtol=1e-6)
        print("\nSYNTHETIC TEST ONLY:", json.dumps({
            "selected": report["selected_model"], "validation": report["validation"],
            "test": report["test"],
        }))

    def test_all_missing_features_and_zero_targets(self):
        frame = synthetic_frame()
        from valuation.data import FEATURES
        for column in FEATURES:
            frame[column] = np.nan
        frame["next_market_value_in_eur"] = 0
        frame.to_csv(self.csv, index=False)
        model = self.root / "TEST_ONLY_empty_features.joblib"
        report = train_model(self.csv, model)
        self.assertIsNone(report["test"]["wape_percent"])
        with patch.dict(os.environ, {"VALUATION_MODEL_PATH": str(model)}):
            result = predict_player_value(dict.fromkeys(FEATURES))
        self.assertEqual(result["predicted_value"], 0)

    def test_insufficient_dates_and_path_collision(self):
        frame = synthetic_frame().iloc[:4]
        frame.to_csv(self.csv, index=False)
        with self.assertRaisesRegex(ValueError, "three distinct"):
            train_model(self.csv, self.root / "test.joblib")
        with self.assertRaisesRegex(ValueError, "distinct"):
            train_model(self.csv, self.csv)

    def test_missing_artifact(self):
        with patch.dict(os.environ, {"VALUATION_MODEL_PATH": str(self.root / "missing.joblib")}):
            with self.assertRaises(FileNotFoundError):
                predict_player_value({"age_at_season_start": 22})


if __name__ == "__main__":
    unittest.main()
