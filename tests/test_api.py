def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200 and r.json()["status"] == "ok"


def test_model_info_hides_references(client):
    body = client.get("/model/info").json()
    assert "metrics" in body and "references" not in body


def test_predict_returns_sensible_value(client, payload):
    r = client.post("/predict", json=payload)
    assert r.status_code == 200
    assert 500 < r.json()["predicted_units"] < 5000


def test_holiday_week_predicts_more_than_quiet_week(client, payload):
    holiday = client.post("/predict", json=payload).json()["predicted_units"]
    quiet = client.post("/predict", json={**payload, "week_of_year": 25}).json()["predicted_units"]
    assert holiday > quiet


def test_batch(client, payload):
    r = client.post("/predict/batch", json={"items": [payload, {**payload, "region": "Flacq"}]})
    assert r.status_code == 200 and len(r.json()["predicted_units"]) == 2


def test_validation_errors(client, payload):
    assert client.post("/predict", json={**payload, "category": "Bananas"}).status_code == 422
    assert client.post("/predict", json={**payload, "week_of_year": 99}).status_code == 422
    assert client.post("/predict", json={**payload, "price_mur": -5}).status_code == 422
    assert client.post("/predict/batch", json={"items": []}).status_code == 422


def test_metrics_endpoint_exposes_custom_metrics(client, payload):
    for _ in range(60):
        client.post("/predict", json=payload)
    text = client.get("/metrics").text
    for name in ("ibl_http_requests_total", "ibl_predictions_total", "ibl_predicted_units_bucket",
                 "ibl_feature_drift_psi", "ibl_model_info", "ibl_model_mape"):
        assert name in text


def test_unmatched_path_label_is_bounded(client):
    assert client.get("/nope").status_code == 404
    assert 'path="unmatched"' in client.get("/metrics").text


def test_health_503_without_model(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    from ibl_forecast.api import app

    monkeypatch.setenv("MODEL_DIR", str(tmp_path))
    with TestClient(app) as c:
        assert c.get("/health").status_code == 503
        assert c.get("/model/info").status_code == 503
