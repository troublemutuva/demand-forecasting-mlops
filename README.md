# Demand Forecasting using MLOps

End-to-end MLOps project: weekly demand forecasting for Mauritian business clusters
(canned tuna, frozen seafood, groceries, medical supplies, pet food, cold-chain logistics)
across five regions, covering the full lifecycle: training, CI/CD, containers, AWS and monitoring.

> Real sales data is confidential, so `data.py` simulates realistic drivers: Christmas/New Year,
> Diwali, Chinese Spring Festival, tourist season, cyclone-season stock-piling, promotions and price
> elasticity. Swap `generate_data()` for a real data source (e.g. RDS/S3 extract) to go live.

## Architecture

```
GitHub push ──► CI (ruff, pytest ≥85% cov, train + MAPE quality gate, Docker smoke test)
     │
     └─ main ─► CD (OIDC → AWS) ─► build image ─► ECR ─► S3 bundle ─► SSM ─► EC2 (docker compose)
                                                                     │
                       FastAPI /predict ──► /metrics ──► Prometheus ──► Grafana (+ alert rules)
                                   └─ PSI data-drift monitor (live inputs vs training data)
```

| Concern | Tool |
|---|---|
| Model | scikit-learn HistGradientBoosting pipeline, time-based hold-out |
| Experiment tracking | MLflow (file store; set `MLFLOW_TRACKING_URI` for a server) |
| Serving | FastAPI + Pydantic validation, batch endpoint |
| Monitoring | Prometheus metrics, Grafana dashboard, drift (PSI), alert rules |
| Containers | Multi-stage Dockerfile (trains in build stage, slim non-root runtime), docker compose |
| CI/CD | GitHub Actions (`ci.yml`, `cd.yml`), AWS OIDC (no stored keys) |
| AWS | ECR, S3, EC2 + SSM (no SSH), IAM least-privilege — all via Terraform |

## Quick start (local)

```bash
python -m venv .venv && source .venv/bin/activate
make install         # deps
make check           # lint + tests + train (quality gate)
make run             # API on http://localhost:8000/docs
```

## Full monitoring stack (Docker)

```bash
make up              # API :8000, Prometheus :9090, Grafana :3000 (admin / admin)
make traffic         # normal traffic -> dashboard fills up
make drift           # shifted inputs -> PSI > 0.25, DataDriftHigh alert fires
```
Grafana opens on the **Demand Forecasting using MLOps** dashboard (auto-provisioned).

Example request:
```bash
curl -X POST localhost:8000/predict -H 'Content-Type: application/json' -d '{
  "category":"Canned Tuna","region":"Port Louis","week_of_year":51,"tourism_index":90,
  "price_mur":85,"promo":0,"lag_1":1500,"lag_4":1400}'
```

## Web form (Gradio)
Open `http://<server>:8000/` (redirects to `/ui`): pick a category and region, enter the inputs and
press **Predict**. The form runs inside the same API container, so every prediction also feeds the
Prometheus/Grafana metrics and the drift monitor. The raw API docs stay at `/docs`.

## Training data and retraining
Without a data file the model trains on synthetic data. To use real data, upload a CSV to S3:

```powershell
.\run.ps1 sample                      # writes data/sample_sales.csv (example format)
.\run.ps1 validate data\sales.csv     # check your own file first
aws s3 cp data\sales.csv s3://<artifact_bucket>/data/sales.csv
```

Required columns: `date, category, region, units, price_mur`. Optional: `promo` (0/1), `tourism_index`,
`lag_1`, `lag_4` (calculated when missing). Calendar features are derived from `date`. At least
200 rows over 40 weeks are needed, and categories/regions must match the lists in `config.py`.

`.github/workflows/retrain.yml` runs every Monday (or manually: Actions -> Retrain model -> Run workflow).
It downloads `data/sales.csv` from S3, validates it, trains with the MAPE gate, shows the metrics and data
source in the run summary, then starts CD. CD downloads the same file so the Docker build trains on it, and
`/model/info` reports which data source the live model used. Run it when the `DataDriftHigh` alert fires.
Data files are git-ignored, so confidential data never reaches GitHub.

## Metrics exposed (`/metrics`)
`ibl_http_requests_total`, `ibl_http_request_duration_seconds`, `ibl_predictions_total`,
`ibl_predicted_units`, `ibl_feature_drift_psi`, `ibl_model_info`, `ibl_model_mape`.

## Deploy to AWS

1. **Provision** (needs AWS credentials locally, once):
   ```bash
   cd infra/terraform
   terraform init
   terraform apply -var github_repo=<your-user>/demand-forecasting-mlops -var allowed_cidr=<your-ip>/32
   ```
   Default region is `af-south-1` (closest to Mauritius; enable it in your account first) —
   override with `-var region=eu-west-1` if you prefer.
2. **GitHub → Settings → Secrets and variables → Actions**:
   - Secret `AWS_ROLE_ARN` = `github_role_arn` output
   - Variables `AWS_REGION`, `ECR_REPOSITORY` (= `ecr_repository`), `ARTIFACT_BUCKET` (= `artifact_bucket`)
3. Push to `main`: CI runs, then CD builds, pushes to ECR and deploys on EC2 through SSM.
4. Open `grafana_url` / `api_url` from the Terraform outputs. **Change the Grafana password**
   (`GRAFANA_PASSWORD` in `docker-compose.prod.yml`).

Cost note: one `t3.small` + small ECR/S3 usage. Run `terraform destroy` when finished.

## Retraining
The Docker build trains the model from scratch, so every deployment is a new model version tagged with
the Git SHA. When the `DataDriftHigh` alert fires, re-run the pipeline (`workflow_dispatch`) after
updating the data source. The quality gate (`MAX_MAPE`, default 15%) blocks bad models from shipping.

## Layout
```
src/ibl_forecast/   config, data, train, monitoring (PSI), api
tests/              data, training/gate, drift, API, config-file sanity checks
monitoring/         prometheus.yml, alerts.yml, Grafana provisioning + dashboard JSON
infra/terraform/    ECR, S3, EC2, IAM, security group, GitHub OIDC role
.github/workflows/  ci.yml, cd.yml
scripts/            simulate_traffic.py, deploy_on_host.sh
```
