import json

import joblib

from ibl_forecast import train
from ibl_forecast.config import DRIFT_FEATURES


def _fake(max_mape):
    metrics = {"mae": 1, "rmse": 1, "mape": 0.1, "r2": 0.9}
    return {"version": "t", "max_mape": max_mape, "metrics": metrics}


def test_train_creates_artifacts(model_dir):
    assert (model_dir / "model.joblib").exists()
    meta = json.loads((model_dir / "metadata.json").read_text())
    assert set(meta["references"]) == set(DRIFT_FEATURES)
    assert meta["metrics"]["r2"] > 0.8
    assert meta["metrics"]["mape"] < 0.15
    assert joblib.load(model_dir / "model.joblib") is not None


def test_main_fails_quality_gate(monkeypatch, tmp_path):
    monkeypatch.setattr(train, "run", lambda: _fake(max_mape=0.0001))
    assert train.main() == 1


def test_main_passes_quality_gate(monkeypatch):
    monkeypatch.setattr(train, "run", lambda: _fake(max_mape=0.2))
    assert train.main() == 0



def test_mlflow_failure_does_not_break_training(tmp_path, monkeypatch, capsys):
    import mlflow

    def boom(*a, **k):
        raise RuntimeError("tracking server down")

    monkeypatch.setattr(mlflow, "set_tracking_uri", boom)
    meta = train.run(model_dir=tmp_path, max_mape=0.5)
    assert (tmp_path / "model.joblib").exists() and meta["metrics"]["mape"] > 0
    assert "MLflow logging skipped" in capsys.readouterr().err
