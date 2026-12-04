import json

import pandas as pd
import pytest

from ibl_forecast import dataset, train
from ibl_forecast.config import FEATURES, TARGET
from ibl_forecast.dataset import DataError, load_csv, prepare, resolve_data_path


@pytest.fixture(scope="module")
def sample_csv(tmp_path_factory):
    path = tmp_path_factory.mktemp("data") / "sales.csv"
    dataset.write_sample_csv(path, n_weeks=80)
    return path


def raw(sample_csv):
    return pd.read_csv(sample_csv)


def test_load_csv_derives_features(sample_csv):
    df = load_csv(sample_csv)
    assert set(FEATURES + [TARGET, "date"]).issubset(df.columns)
    assert df.isna().sum().sum() == 0 and len(df) > 1000


def test_missing_column(sample_csv):
    with pytest.raises(DataError, match="Missing required columns"):
        prepare(raw(sample_csv).drop(columns=["units"]))


def test_unknown_category_and_region(sample_csv):
    df = raw(sample_csv)
    df.loc[0, "category"] = "Bananas"
    with pytest.raises(DataError, match="Unknown categories"):
        prepare(df)
    df = raw(sample_csv)
    df.loc[0, "region"] = "Nowhere"
    with pytest.raises(DataError, match="Unknown regions"):
        prepare(df)


def test_bad_values(sample_csv):
    df = raw(sample_csv)
    df.loc[0, "units"] = -5
    with pytest.raises(DataError, match="greater than 0"):
        prepare(df)
    df = raw(sample_csv)
    df.loc[0, "date"] = "not-a-date"
    with pytest.raises(DataError, match="dates"):
        prepare(df)
    df = raw(sample_csv)
    df["promo"] = 2
    with pytest.raises(DataError, match="promo"):
        prepare(df)


def test_duplicates_and_too_little_data(sample_csv):
    df = raw(sample_csv)
    with pytest.raises(DataError, match="Duplicate"):
        prepare(pd.concat([df, df.head(1)]))
    with pytest.raises(DataError, match="Not enough data"):
        prepare(df.head(50))


def test_optional_columns_get_defaults(sample_csv):
    df = prepare(raw(sample_csv).drop(columns=["promo", "tourism_index"]))
    assert (df["promo"] == 0).all() and (df["tourism_index"] == 70.0).all()


def test_unreadable_file(tmp_path):
    bad = tmp_path / "bad.csv"
    bad.write_bytes(b"")
    with pytest.raises(DataError, match="Could not read"):
        load_csv(bad)


def test_resolve_data_path(monkeypatch, tmp_path, sample_csv):
    assert resolve_data_path(dataset.SYNTHETIC) is None
    assert resolve_data_path(str(sample_csv)) == sample_csv
    with pytest.raises(DataError, match="not found"):
        resolve_data_path(str(tmp_path / "nope.csv"))
    monkeypatch.setenv("DATA_PATH", str(sample_csv))
    assert resolve_data_path() == sample_csv
    monkeypatch.setenv("DATA_PATH", "")
    monkeypatch.chdir(tmp_path)
    assert resolve_data_path() is None
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "sales.csv").write_text("x")
    assert str(resolve_data_path()).replace("\\", "/") == "data/sales.csv"


def test_train_on_real_csv_records_source(sample_csv, tmp_path):
    meta = train.run(model_dir=tmp_path, max_mape=0.5, data_path=str(sample_csv))
    assert meta["data_source"] == str(sample_csv)
    assert meta["metrics"]["mape"] < 0.5
    assert json.loads((tmp_path / "metadata.json").read_text())["n_rows"] == meta["n_rows"]


def test_train_default_is_synthetic(model_dir):
    assert json.loads((model_dir / "metadata.json").read_text())["data_source"] == "synthetic"


def test_cli(tmp_path, capsys, sample_csv):
    out = tmp_path / "s.csv"
    assert dataset.main(["sample", str(out)]) == 0 and out.exists()
    assert dataset.main(["validate", str(sample_csv)]) == 0
    assert "OK:" in capsys.readouterr().out
    bad = tmp_path / "bad.csv"
    bad.write_text("date,category\n2024-01-01,Pet Food\n")
    assert dataset.main(["validate", str(bad)]) == 1
    assert "INVALID" in capsys.readouterr().out
    assert dataset.main([]) == 2
