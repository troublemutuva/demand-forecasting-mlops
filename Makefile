.PHONY: install lint test train run up down traffic drift check
install:   ; pip install -r requirements-dev.txt
lint:      ; ruff check .
test:      ; PYTHONPATH=src pytest --cov=ibl_forecast --cov-fail-under=85
train:     ; PYTHONPATH=src python -m ibl_forecast.train
run:       ; PYTHONPATH=src uvicorn ibl_forecast.api:app --reload --port 8000
up:        ; docker compose up --build -d
down:      ; docker compose down
traffic:   ; python scripts/simulate_traffic.py --n 300
drift:     ; python scripts/simulate_traffic.py --n 300 --drift
check: lint test train
