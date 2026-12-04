import os

import pytest
from fastapi.testclient import TestClient

from ibl_forecast import train

# Tests always use synthetic data, even if a real data/sales.csv exists locally.
os.environ["DATA_PATH"] = "synthetic"


@pytest.fixture(scope="session")
def model_dir(tmp_path_factory):
    d = tmp_path_factory.mktemp("models")
    os.environ["MLFLOW_TRACKING_URI"] = f"file:{tmp_path_factory.mktemp('mlruns')}"
    train.run(model_dir=d, max_mape=0.5)
    return d


@pytest.fixture()
def client(model_dir, monkeypatch):
    monkeypatch.setenv("MODEL_DIR", str(model_dir))
    from ibl_forecast.api import app

    with TestClient(app) as c:
        yield c


@pytest.fixture()
def payload():
    return {
        "category": "Canned Tuna",
        "region": "Port Louis",
        "week_of_year": 51,
        "tourism_index": 90.0,
        "price_mur": 85.0,
        "promo": 0,
        "lag_1": 1500.0,
        "lag_4": 1400.0,
    }
