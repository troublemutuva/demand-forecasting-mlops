"""Train, evaluate, quality-gate and package the demand model.

Usage: python -m ibl_forecast.train
Exit code 1 if MAPE exceeds MAX_MAPE (used as a CI/CD quality gate).
"""
import json
import os
import sys
from datetime import datetime, timezone

import joblib
import numpy as np
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

from . import __version__
from .config import (
    CATEGORICAL_FEATURES,
    DRIFT_FEATURES,
    FEATURES,
    MAX_MAPE,
    MODEL_DIR,
    NUMERIC_FEATURES,
    TARGET,
)
from .data import generate_data
from .dataset import load_csv, resolve_data_path
from .monitoring import make_reference


def build_pipeline() -> Pipeline:
    pre = ColumnTransformer(
        [
            (
                "cat",
                OneHotEncoder(handle_unknown="ignore", sparse_output=False),
                CATEGORICAL_FEATURES,
            ),
            ("num", "passthrough", NUMERIC_FEATURES),
        ]
    )
    model = HistGradientBoostingRegressor(max_iter=300, learning_rate=0.08, random_state=42)
    return Pipeline([("pre", pre), ("model", model)])


def evaluate(y_true, y_pred) -> dict:
    return {
        "mae": float(mean_absolute_error(y_true, y_pred)),
        "rmse": float(np.sqrt(mean_squared_error(y_true, y_pred))),
        "mape": float(np.mean(np.abs((y_true - y_pred) / y_true))),
        "r2": float(r2_score(y_true, y_pred)),
    }


def _log_mlflow(params: dict, metrics: dict, model_dir) -> None:
    try:
        import mlflow
    except ImportError:  # optional dependency
        return
    os.environ.setdefault("MLFLOW_ALLOW_FILE_STORE", "true")
    try:  # experiment tracking must never break training
        mlflow.set_tracking_uri(os.getenv("MLFLOW_TRACKING_URI", "file:./mlruns"))
        mlflow.set_experiment("demand-forecasting-mlops")
        with mlflow.start_run():
            mlflow.log_params(params)
            mlflow.log_metrics(metrics)
            mlflow.log_artifacts(str(model_dir), artifact_path="model")
    except Exception as exc:  # noqa: BLE001
        print(f"WARNING: MLflow logging skipped: {exc}", file=sys.stderr)


def run(
    model_dir=MODEL_DIR,
    n_weeks: int = 156,
    test_weeks: int = 26,
    max_mape: float = MAX_MAPE,
    data_path=None,
) -> dict:
    source = resolve_data_path(data_path)
    df = load_csv(source) if source else generate_data(n_weeks=n_weeks)
    cutoff = df["date"].max() - np.timedelta64(7 * test_weeks, "D")
    train_df, test_df = df[df["date"] <= cutoff], df[df["date"] > cutoff]

    pipe = build_pipeline()
    pipe.fit(train_df[FEATURES], train_df[TARGET])
    metrics = evaluate(test_df[TARGET].to_numpy(), pipe.predict(test_df[FEATURES]))

    # Final model is refit on all data; metrics come from the hold-out period.
    pipe.fit(df[FEATURES], df[TARGET])

    version = os.getenv("MODEL_VERSION") or datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    metadata = {
        "version": version,
        "package_version": __version__,
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "git_sha": os.getenv("GITHUB_SHA", "local"),
        "data_source": str(source) if source else "synthetic",
        "n_rows": int(len(df)),
        "n_train_rows": int(len(train_df)),
        "n_test_rows": int(len(test_df)),
        "metrics": metrics,
        "max_mape": max_mape,
        "references": {f: make_reference(train_df[f]) for f in DRIFT_FEATURES},
    }

    model_dir = os.fspath(model_dir)
    os.makedirs(model_dir, exist_ok=True)
    joblib.dump(pipe, os.path.join(model_dir, "model.joblib"))
    with open(os.path.join(model_dir, "metadata.json"), "w") as fh:
        json.dump(metadata, fh, indent=2)

    _log_mlflow(
        {"n_weeks": n_weeks, "test_weeks": test_weeks, "version": version}, metrics, model_dir
    )
    return metadata


def main() -> int:
    meta = run()
    m = meta["metrics"]
    print(
        f"version={meta['version']} MAE={m['mae']:.1f} RMSE={m['rmse']:.1f} "
        f"MAPE={m['mape']:.3%} R2={m['r2']:.3f}"
    )
    if m["mape"] > meta["max_mape"]:
        print(
            f"QUALITY GATE FAILED: MAPE {m['mape']:.3%} > {meta['max_mape']:.1%}", file=sys.stderr
        )
        return 1
    print("Quality gate passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
