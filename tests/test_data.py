from ibl_forecast.config import CATEGORIES, FEATURES, REGIONS, TARGET
from ibl_forecast.data import generate_data, is_cyclone_season, is_holiday_week, month_from_week


def test_generate_data_shape_and_columns():
    df = generate_data(n_weeks=60)
    assert set(FEATURES + [TARGET]).issubset(df.columns)
    assert df["category"].nunique() == len(CATEGORIES)
    assert df["region"].nunique() == len(REGIONS)
    assert df.isna().sum().sum() == 0
    assert (df[TARGET] > 0).all()


def test_generate_data_is_deterministic():
    a, b = generate_data(n_weeks=30, seed=1), generate_data(n_weeks=30, seed=1)
    assert a.equals(b)


def test_calendar_helpers():
    assert is_holiday_week(51) == 1 and is_holiday_week(20) == 0
    assert is_cyclone_season(2) == 1 and is_cyclone_season(30) == 0
    assert month_from_week(1) == 1 and month_from_week(53) == 12
