# ---- Stage 1: train the model so the image is self-contained and reproducible ----
FROM python:3.11-slim AS trainer
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY src ./src
COPY data ./data
ARG MODEL_VERSION=docker-build
ARG GITHUB_SHA=local
ENV PYTHONPATH=/app/src MODEL_VERSION=${MODEL_VERSION} GITHUB_SHA=${GITHUB_SHA} \
    MLFLOW_TRACKING_URI=file:/tmp/mlruns
RUN python -m ibl_forecast.train

# ---- Stage 2: slim runtime ----
FROM python:3.11-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 \
    PYTHONPATH=/app/src MODEL_DIR=/app/models
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt && useradd -m -u 1001 appuser
COPY src ./src
COPY --from=trainer /app/models ./models
USER appuser
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://localhost:8000/health').status==200 else 1)"
CMD ["uvicorn", "ibl_forecast.api:app", "--host", "0.0.0.0", "--port", "8000"]
