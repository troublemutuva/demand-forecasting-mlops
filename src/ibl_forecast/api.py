"""FastAPI service exposing demand predictions + Prometheus metrics."""
import json
import os
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

import joblib
import pandas as pd
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import RedirectResponse
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Gauge, Histogram, generate_latest
from pydantic import BaseModel, Field

from .config import CATEGORIES, FEATURES, REGIONS
from .data import is_cyclone_season, is_holiday_week, month_from_week
from .monitoring import DriftMonitor

REQUESTS = Counter("ibl_http_requests_total", "HTTP requests", ["method", "path", "status"])
LATENCY = Histogram("ibl_http_request_duration_seconds", "Request latency", ["path"])
PREDICTIONS = Counter("ibl_predictions_total", "Predictions served", ["category", "region"])
PREDICTED_UNITS = Histogram(
    "ibl_predicted_units", "Predicted weekly units", ["category"],
    buckets=(100, 250, 500, 1000, 2000, 4000, 8000, 16000),
)
DRIFT = Gauge("ibl_feature_drift_psi", "PSI of live inputs vs training data", ["feature"])
MODEL_INFO = Gauge("ibl_model_info", "Loaded model version", ["version"])
MODEL_MAPE = Gauge("ibl_model_mape", "Hold-out MAPE of the loaded model")

Category = Literal[CATEGORIES]  # type: ignore[valid-type]
Region = Literal[REGIONS]  # type: ignore[valid-type]


class PredictRequest(BaseModel):
    category: Category
    region: Region
    week_of_year: int = Field(ge=1, le=53)
    tourism_index: float = Field(ge=0, le=150)
    price_mur: float = Field(gt=0)
    promo: int = Field(ge=0, le=1)
    lag_1: float = Field(ge=0, description="Units sold last week")
    lag_4: float = Field(ge=0, description="Units sold 4 weeks ago")


class PredictResponse(BaseModel):
    predicted_units: float
    model_version: str


class BatchRequest(BaseModel):
    items: list[PredictRequest] = Field(min_length=1, max_length=500)


def _to_frame(items: list[PredictRequest]) -> pd.DataFrame:
    rows = []
    for it in items:
        row = it.model_dump()
        row["month"] = month_from_week(it.week_of_year)
        row["is_holiday"] = is_holiday_week(it.week_of_year)
        row["cyclone_season"] = is_cyclone_season(it.week_of_year)
        rows.append(row)
    return pd.DataFrame(rows)


@asynccontextmanager
async def lifespan(app: FastAPI):
    model_dir = Path(os.getenv("MODEL_DIR", "models"))
    app.state.model = None
    app.state.meta = None
    app.state.drift = None
    if (model_dir / "model.joblib").exists():
        app.state.model = joblib.load(model_dir / "model.joblib")
        app.state.meta = json.loads((model_dir / "metadata.json").read_text())
        app.state.drift = DriftMonitor(app.state.meta["references"])
        MODEL_INFO.labels(app.state.meta["version"]).set(1)
        MODEL_MAPE.set(app.state.meta["metrics"]["mape"])
    yield


app = FastAPI(title="Demand Forecasting API", version="1.0.0", lifespan=lifespan)


@app.middleware("http")
async def metrics_middleware(request: Request, call_next):
    start = time.perf_counter()
    status = 500
    try:
        response = await call_next(request)
        status = response.status_code
        return response
    finally:
        route = request.scope.get("route")
        path = route.path if route else "unmatched"
        LATENCY.labels(path).observe(time.perf_counter() - start)
        REQUESTS.labels(request.method, path, str(status)).inc()


def _require_model(request: Request):
    if request.app.state.model is None:
        raise HTTPException(status_code=503, detail="Model not loaded")
    return request.app.state.model


def _predict(request: Request, items: list[PredictRequest]) -> list[float]:
    _require_model(request)
    return _run_prediction(request.app, items)


def _run_prediction(application: FastAPI, items: list[PredictRequest]) -> list[float]:
    """Shared by the REST API and the Gradio UI so both feed the same metrics."""
    model = application.state.model
    frame = _to_frame(items)
    preds = [max(0.0, round(float(p), 1)) for p in model.predict(frame[FEATURES])]
    drift: DriftMonitor = application.state.drift
    for it, p in zip(items, preds, strict=True):
        PREDICTIONS.labels(it.category, it.region).inc()
        PREDICTED_UNITS.labels(it.category).observe(p)
        scores = drift.update(it.model_dump())
    for feature, score in scores.items():
        DRIFT.labels(feature).set(score)
    return preds


def _ui_predict(payload: dict) -> tuple[float, str]:
    """Called by the Gradio form. Returns (units, model_version)."""
    if app.state.model is None:
        raise RuntimeError("Model not loaded yet - try again in a moment")
    units = _run_prediction(app, [PredictRequest(**payload)])[0]
    return units, app.state.meta["version"]


@app.get("/", include_in_schema=False)
def root():
    return RedirectResponse("/ui")


@app.get("/health")
def health(request: Request):
    if request.app.state.model is None:
        raise HTTPException(status_code=503, detail="Model not loaded")
    return {"status": "ok", "model_version": request.app.state.meta["version"]}


@app.get("/model/info")
def model_info(request: Request):
    _require_model(request)
    meta = dict(request.app.state.meta)
    meta.pop("references", None)
    return meta


@app.post("/predict", response_model=PredictResponse)
def predict(body: PredictRequest, request: Request):
    pred = _predict(request, [body])[0]
    return PredictResponse(predicted_units=pred, model_version=request.app.state.meta["version"])


@app.post("/predict/batch")
def predict_batch(body: BatchRequest, request: Request):
    preds = _predict(request, body.items)
    return {"model_version": request.app.state.meta["version"], "predicted_units": preds}


@app.get("/metrics")
def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


# Gradio web form, served by this same app on /ui (no extra container or port).
os.environ.setdefault("GRADIO_ANALYTICS_ENABLED", "False")
import gradio as gr  # noqa: E402

from .ui import build_ui  # noqa: E402

app = gr.mount_gradio_app(app, build_ui(_ui_predict), path="/ui")
