"""Load and validate real sales data (CSV, e.g. downloaded from S3) for training.

Required columns : date, category, region, units, price_mur
Optional columns : promo (0/1, default 0), tourism_index (default 70),
                   lag_1, lag_4 (calculated per category+region when missing)
Calendar features (week, month, holiday, cyclone season) are always derived from `date`.

CLI:
  python -m ibl_forecast.dataset validate data/sales.csv
  python -m ibl_forecast.dataset sample data/sample_sales.csv
"""
import os
import sys
from pathlib import Path

import pandas as pd

from .config import CATEGORIES, FEATURES, REGIONS, TARGET
from .data import generate_data, is_cyclone_season, is_holiday_week, month_from_week

REQUIRED = ["date", "category", "region", "units", "price_mur"]
MIN_ROWS = 200
MIN_WEEKS = 40
SYNTHETIC = "synthetic"
DEFAULT_PATH = Path("data/sales.csv")


class DataError(ValueError):
    """The data file is missing, unreadable or fails validation."""


def resolve_data_path(explicit=None):
    """Priority: explicit arg > DATA_PATH env > data/sales.csv if present > synthetic (None)."""
    choice = explicit if explicit is not None else os.getenv("DATA_PATH", "")
    if choice == SYNTHETIC:
        return None
    if choice:
        path = Path(choice)
        if not path.exists():
            raise DataError(f"Data file not found: {path}")
        return path
    return DEFAULT_PATH if DEFAULT_PATH.exists() else None


def load_csv(path) -> pd.DataFrame:
    try:
        raw = pd.read_csv(path)
    except Exception as exc:
        raise DataError(f"Could not read {path}: {exc}") from exc
    return prepare(raw)


def prepare(raw: pd.DataFrame) -> pd.DataFrame:
    df = raw.copy()
    df.columns = [str(c).strip().lower() for c in df.columns]

    missing = [c for c in REQUIRED if c not in df.columns]
    if missing:
        raise DataError(f"Missing required columns: {missing}. Required: {REQUIRED}")

    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    if df["date"].isna().any():
        raise DataError("Some dates could not be read. Use the format YYYY-MM-DD.")
    for col in ("units", "price_mur"):
        df[col] = pd.to_numeric(df[col], errors="coerce")
        if df[col].isna().any() or (df[col] <= 0).any():
            raise DataError(f"Column '{col}' must contain only numbers greater than 0.")

    bad_cat = sorted(set(df["category"]) - set(CATEGORIES))
    if bad_cat:
        raise DataError(f"Unknown categories {bad_cat}. Allowed: {list(CATEGORIES)}")
    bad_reg = sorted(set(df["region"]) - set(REGIONS))
    if bad_reg:
        raise DataError(f"Unknown regions {bad_reg}. Allowed: {list(REGIONS)}")

    if "promo" not in df.columns:
        df["promo"] = 0
    if not df["promo"].isin([0, 1]).all():
        raise DataError("Column 'promo' must be 0 or 1.")
    if "tourism_index" not in df.columns:
        df["tourism_index"] = 70.0
    df["tourism_index"] = pd.to_numeric(df["tourism_index"], errors="coerce")
    if df["tourism_index"].isna().any():
        raise DataError("Column 'tourism_index' must be numeric.")

    if df.duplicated(["date", "category", "region"]).any():
        raise DataError("Duplicate rows for the same date + category + region.")

    df = df.sort_values(["category", "region", "date"]).reset_index(drop=True)
    week = df["date"].dt.isocalendar().week.astype(int)
    df["week_of_year"] = week
    df["month"] = week.map(month_from_week)
    df["is_holiday"] = week.map(is_holiday_week)
    df["cyclone_season"] = week.map(is_cyclone_season)

    grouped = df.groupby(["category", "region"])["units"]
    for col, lag in (("lag_1", 1), ("lag_4", 4)):
        if col not in df.columns:
            df[col] = grouped.shift(lag)
    df = df.dropna(subset=["lag_1", "lag_4"]).reset_index(drop=True)

    span_weeks = (df["date"].max() - df["date"].min()).days / 7 if len(df) else 0
    if len(df) < MIN_ROWS or span_weeks < MIN_WEEKS:
        raise DataError(
            f"Not enough data: {len(df)} usable rows over {span_weeks:.0f} weeks. "
            f"Need at least {MIN_ROWS} rows and {MIN_WEEKS} weeks."
        )
    return df[["date"] + FEATURES + [TARGET]]


def write_sample_csv(path, n_weeks: int = 100) -> None:
    """Write an example file in the raw format you would export from your own systems."""
    df = generate_data(n_weeks=n_weeks)
    cols = ["date", "category", "region", "units", "price_mur", "promo", "tourism_index"]
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    df[cols].to_csv(path, index=False)


def main(argv=None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 2 or args[0] not in ("validate", "sample"):
        print("Usage: python -m ibl_forecast.dataset validate|sample <file.csv>")
        return 2
    action, target = args
    if action == "sample":
        write_sample_csv(target)
        print(f"Sample file written to {target}")
        return 0
    try:
        df = load_csv(target)
    except DataError as exc:
        print(f"INVALID: {exc}")
        return 1
    print(f"OK: {len(df)} usable rows, {df['date'].min().date()} to {df['date'].max().date()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
