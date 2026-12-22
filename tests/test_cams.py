"""Real past CAMS forecasts: only runs that were already published may be used."""

import io
import zipfile
from datetime import date

import numpy as np
import pandas as pd
import pytest
import xarray as xr

from openwindow import cams
from openwindow.config import load_config

CFG = load_config("sources")["cams_forecasts"]


def fake_runs(first: str = "2024-01-01", n: int = 20) -> pd.DataFrame:
    """Runs whose value is the run number, so we can see which one was used."""
    runs = pd.date_range(first, periods=n, freq="12h", tz="UTC")
    return pd.DataFrame(
        [(run, lead, float(i)) for i, run in enumerate(runs) for lead in range(96)],
        columns=["run", "lead_h", "pm25"],
    )


@pytest.mark.parametrize("horizon", load_config("model")["horizons_h"])
def test_only_published_runs_are_used(horizon: int) -> None:
    runs = fake_runs()
    known = cams.known_forecast(runs, horizon, CFG["delay_h"])
    starts = runs["run"].drop_duplicates().reset_index(drop=True)
    for time, value in known.iloc[100:200:7].items():
        origin = time - pd.Timedelta(hours=horizon)
        age = (origin - starts[int(value)]) / pd.Timedelta(hours=1)
        assert 10 <= age <= 21  # published, and the newest one


def test_longest_lead_is_enough_for_every_hour() -> None:
    known = cams.known_forecast(fake_runs(), 72, CFG["delay_h"])
    middle = known.loc["2024-01-05":"2024-01-10"]
    assert len(middle) == 144
    assert middle.notna().all()


def test_time_is_converted_to_dhaka() -> None:
    runs = pd.DataFrame(
        {"run": pd.to_datetime(["2024-01-01"], utc=True), "lead_h": [20], "pm25": [5.0]}
    )
    known = cams.known_forecast(runs, 6, 10)
    assert known.index[0] == pd.Timestamp("2024-01-02 02:00", tz="Asia/Dhaka")


def test_months_and_request() -> None:
    periods = cams.months("2023-12", "2024-02")
    assert periods[-1] == (date(2024, 2, 1), date(2024, 2, 29))
    assert len(cams.make_request(*periods[0], CFG)["leadtime_hour"]) == 96


def test_zip_is_read_in_micrograms() -> None:
    data = xr.Dataset(
        {
            "pm2p5": (
                ("forecast_period", "forecast_reference_time", "latitude", "longitude"),
                np.full((96, 2, 2, 3), 1.5e-7),
            )
        },
        coords={
            "forecast_period": pd.to_timedelta(range(96), unit="h"),
            "forecast_reference_time": pd.date_range("2024-01-01", periods=2, freq="12h"),
            "latitude": [24.0, 23.6],
            "longitude": [90.0, 90.4, 90.8],
        },
    )
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("data_sfc.nc", bytes(data.to_netcdf(engine="h5netcdf")))
    table = cams.read_zip(buffer.getvalue())
    assert table["pm25"].to_numpy() == pytest.approx(150)
    cams.check_complete(table, date(2024, 1, 1), date(2024, 1, 1), CFG)
    with pytest.raises(ValueError, match="only"):
        cams.check_complete(table, date(2024, 1, 1), date(2024, 1, 2), CFG)


def test_only_the_cams_columns_change() -> None:
    hours = pd.date_range("2024-01-01", periods=24 * 60, freq="h", tz="Asia/Dhaka")
    pm = pd.Series(100.0, index=hours)
    origin = hours[24 * 45 : 24 * 46]
    old = pd.DataFrame({"origin": origin, "horizon": 24, "truth": 100.0, "LightGBM": 90.0})
    old[["CAMS", "CAMS corrected"]] = 1.0
    runs = fake_runs("2023-12-25", 140).assign(pm25=50.0)
    new = cams.replace_cams(old, pm, runs, 10, 28)
    assert (new["CAMS"] == 50).all()
    assert new["CAMS corrected"].to_numpy() == pytest.approx(100)  # its own error is removed
    pd.testing.assert_frame_equal(
        new[["origin", "truth", "LightGBM"]], old[["origin", "truth", "LightGBM"]]
    )


def test_download_stops_at_the_first_error(tmp_path, monkeypatch) -> None:
    """Repeating bad requests can get the account disabled."""
    asked = []

    def broken(request: dict, target, cfg: dict) -> None:
        asked.append(request["date"])
        raise OSError("not allowed")

    monkeypatch.setattr(cams, "RAW_DIR", tmp_path)
    monkeypatch.setattr(cams, "fetch", broken)
    error = cams.download(cams.months("2024-01", "2024-03"), "x", CFG)
    assert "not allowed" in error
    assert len(asked) == 1
