from fastapi.testclient import TestClient

from backend.main import app
from research import config
from research.experiments import normalize_config


def test_allowed_route_matches_validator():
    response = TestClient(app).get("/research/allowed")
    assert response.status_code == 200
    body = response.json()
    assert body["models"] == list(config.MODELS)
    assert body["features"] == config.ALLOWED_FEATURES
    assert body["feature_aliases"] == config.FEATURE_ALIASES
    assert body["test_seasons"] == config.WALK_FORWARD_SEASONS
    assert body["final_season"] not in body["test_seasons"]
    for model, parameters in config.MODELS.items():
        for name, (kind, lower, upper) in parameters.items():
            assert body["hyperparameters"][model][name] == {
                "type": {int: "integer", float: "number", bool: "boolean"}[kind],
                "minimum": lower, "maximum": upper,
            }
            for value in ([False, True] if kind is bool else [lower, upper]):
                normalize_config({"model": model, "features": ["goals"],
                                  "hyperparameters": {name: value}})
