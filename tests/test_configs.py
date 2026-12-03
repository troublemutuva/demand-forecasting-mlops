"""Sanity-check the infra/config files so CI catches broken YAML/JSON."""
import json
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]


def test_yaml_files_parse():
    files = list(ROOT.glob(".github/workflows/*.yml")) + list(ROOT.glob("monitoring/**/*.yml")) \
        + list(ROOT.glob("docker-compose*.yml"))
    assert len(files) >= 7
    for f in files:
        assert yaml.safe_load(f.read_text()) is not None, f


def test_grafana_dashboard_json_and_metrics():
    dash = json.loads((ROOT / "monitoring/grafana/dashboards/ibl-mlops.json").read_text())
    exprs = " ".join(t["expr"] for p in dash["panels"] for t in p["targets"])
    for metric in ("ibl_http_requests_total", "ibl_feature_drift_psi", "ibl_model_mape"):
        assert metric in exprs
