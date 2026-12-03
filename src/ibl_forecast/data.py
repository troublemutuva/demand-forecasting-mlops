"""Synthetic weekly demand data for Mauritian business clusters in Mauritius.

Real Mauritius data is confidential, so we simulate realistic drivers: Christmas/New Year,
Diwali, Chinese Spring Festival, tourist season, cyclone stock-piling, promotions
and price elasticity.
"""
import numpy as np
import pandas as pd

from .config import CATEGORIES, REGIONS

BASE_UNITS = {
    "Canned Tuna": 1200,
    "Frozen Seafood": 700,
    "Packaged Groceries": 2000,
    "Medical Supplies": 500,
    "Pet Food": 400,
    "Cold-Chain Logistics": 900,
}
BASE_PRICE = {
    "Canned Tuna": 85.0,
    "Frozen Seafood": 320.0,
    "Packaged Groceries": 150.0,
    "Medical Supplies": 450.0,
    "Pet Food": 260.0,
    "Cold-Chain Logistics": 1200.0,
}
REGION_MULT = {
    "Port Louis": 1.4,
    "Curepipe": 1.1,
    "Flacq": 0.8,
    "Grand Baie": 1.0,
    "Mahebourg": 0.7,
}
# How strongly each category reacts to tourism
TOURISM_SENS = {
    "Canned Tuna": 0.3,
    "Frozen Seafood": 1.0,
    "Packaged Groceries": 0.4,
    "Medical Supplies": 0.1,
    "Pet Food": 0.05,
    "Cold-Chain Logistics": 0.8,
}


def month_from_week(week: int) -> int:
    return int(min(12, (week - 1) / 4.345 + 1))


def is_holiday_week(week: int) -> int:
    """Approximate festival weeks: NY, Chinese Spring Festival, Diwali, Christmas."""
    return int(week in {1, 6, 7, 43, 44, 51, 52})


def is_cyclone_season(week: int) -> int:
    """Nov-Apr (southwest Indian Ocean cyclone season)."""
    return int(week <= 17 or week >= 46)


def generate_data(n_weeks: int = 156, seed: int = 42, start: str = "2022-01-03") -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    dates = pd.date_range(start, periods=n_weeks, freq="W-MON")
    weeks = dates.isocalendar().week.astype(int).to_numpy()
    t = np.arange(n_weeks)

    frames = []
    for cat in CATEGORIES:
        for reg in REGIONS:
            tourism = 70 + 25 * np.cos(2 * np.pi * (weeks - 2) / 52) + rng.normal(0, 4, n_weeks)
            tourism = np.clip(tourism, 20, 120)
            holiday = np.array([is_holiday_week(w) for w in weeks])
            cyclone = np.array([is_cyclone_season(w) for w in weeks])
            promo = (rng.random(n_weeks) < 0.15).astype(int)
            price = BASE_PRICE[cat] * (1 + rng.normal(0, 0.04, n_weeks))

            seasonal = 1 + 0.12 * np.sin(2 * np.pi * t / 52)
            trend = 1 + 0.001 * t
            holiday_f = 1 + 0.25 * holiday
            tour_f = 1 + 0.004 * (tourism - 70) * TOURISM_SENS[cat]
            cyc_f = 1 + 0.05 * cyclone * (cat in {"Packaged Groceries", "Canned Tuna"})
            promo_f = 1 + 0.18 * promo
            price_f = (price / BASE_PRICE[cat]) ** -0.8
            noise = rng.lognormal(0, 0.06, n_weeks)

            units = (
                BASE_UNITS[cat] * REGION_MULT[reg] * seasonal * trend * holiday_f
                * tour_f * cyc_f * promo_f * price_f * noise
            )
            df = pd.DataFrame(
                {
                    "date": dates,
                    "category": cat,
                    "region": reg,
                    "week_of_year": weeks,
                    "month": [month_from_week(w) for w in weeks],
                    "is_holiday": holiday,
                    "cyclone_season": cyclone,
                    "tourism_index": tourism.round(2),
                    "price_mur": price.round(2),
                    "promo": promo,
                    "units": units.round(1),
                }
            )
            df["lag_1"] = df["units"].shift(1)
            df["lag_4"] = df["units"].shift(4)
            frames.append(df.dropna().reset_index(drop=True))
    return pd.concat(frames, ignore_index=True)
