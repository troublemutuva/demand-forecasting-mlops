"""Shared constants. Categories mirror the main business clusters in Mauritius in Mauritius."""
import os
from pathlib import Path

# Clusters: seafood (Princes Tuna), consumer/distribution (Ireland Blyth),
# healthcare, agro, logistics (cold chain).
CATEGORIES = (
    "Canned Tuna",
    "Frozen Seafood",
    "Packaged Groceries",
    "Medical Supplies",
    "Pet Food",
    "Cold-Chain Logistics",
)

REGIONS = ("Port Louis", "Curepipe", "Flacq", "Grand Baie", "Mahebourg")

NUMERIC_FEATURES = [
    "week_of_year",
    "month",
    "is_holiday",
    "cyclone_season",
    "tourism_index",
    "price_mur",
    "promo",
    "lag_1",
    "lag_4",
]
CATEGORICAL_FEATURES = ["category", "region"]
FEATURES = CATEGORICAL_FEATURES + NUMERIC_FEATURES
TARGET = "units"

# Features monitored for data drift in production
DRIFT_FEATURES = ["lag_1", "tourism_index", "price_mur"]

MODEL_DIR = Path(os.getenv("MODEL_DIR", "models"))
MAX_MAPE = float(os.getenv("MAX_MAPE", "0.15"))  # CI quality gate
