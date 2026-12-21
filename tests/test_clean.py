"""One test (or more) for every cleaning rule, on tiny hand-made tables."""

import numpy as np
import pandas as pd
import pytest

from openwindow import clean
from openwindow.config import load_config

CFG = load_config("cleaning")
NAN = np.nan


def ts(text: str) -> pd.Timestamp:
    return pd.Timestamp(text, tz="Asia/Dhaka")


def raw(file: int, labels: list[str]) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "file": file,
            "label": [ts(x) for x in labels],
            "pm25": np.arange(len(labels), dtype=float),
            "qc": "Valid",
        }
    )


def hourly(values: list[float]) -> pd.DataFrame:
    index = pd.date_range("2020-01-01", periods=len(values), freq="h", tz="Asia/Dhaka")
    return pd.DataFrame({"pm25": values, "qc": "Valid"}, index=index)


def test_clock_normal_label_means_hour_ending() -> None:
    df, _ = clean.fix_clock(raw(2020, ["2020-01-01 01:00"]), CFG["clock"])
    assert df["time"].iloc[0] == ts("2020-01-01 00:00")


def test_clock_dst_error_becomes_two_different_hours() -> None:
    labels = ["2016-03-13 01:00", "2016-03-13 03:00", "2016-03-13 03:00", "2016-03-13 04:00"]
    df, n = clean.fix_clock(raw(2016, labels), CFG["clock"])
    assert df["time"].dt.hour.tolist() == [0, 1, 2, 3]
    assert n["dst"] == 1


def test_clock_2021_file_covers_exactly_the_year_2021() -> None:
    labels = ["2021-01-01 02:00", "2022-01-01 01:00"]  # first and last label in the file
    df, _ = clean.fix_clock(raw(2021, labels), CFG["clock"])
    assert df["time"].tolist() == [ts("2021-01-01 00:00"), ts("2021-12-31 23:00")]


def test_clock_2024_change_leaves_no_duplicate_and_no_hole() -> None:
    labels = ["2024-02-29 23:00", "2024-03-01 00:00", "2024-03-01 00:00", "2024-03-01 01:00"]
    df, _ = clean.fix_clock(raw(2024, labels), CFG["clock"])
    assert df["time"].dt.hour.tolist() == [22, 23, 0, 1]


def test_clock_refuses_times_out_of_order() -> None:
    with pytest.raises(ValueError):
        clean.fix_clock(raw(2020, ["2020-01-01 05:00", "2020-01-01 04:00"]), CFG["clock"])


def test_duplicate_hours_keep_first() -> None:
    df = pd.DataFrame({"time": [ts("2020-01-01"), ts("2020-01-01")], "pm25": [1.0, 2.0]})
    out, n = clean.drop_duplicate_hours(df)
    assert n == 1 and out["pm25"].tolist() == [1.0]


def test_make_hourly_adds_absent_hours_and_trims_empty_start() -> None:
    times = [ts(f"2020-01-01 0{h}:00") for h in (0, 1, 4)]
    df = pd.DataFrame({"time": times, "pm25": [NAN, 5.0, 8.0], "qc": "Valid"})
    out, n_cut, n_added = clean.make_hourly(df)
    assert (n_cut, n_added) == (1, 2)
    assert out.index[0] == ts("2020-01-01 01:00") and len(out) == 4


def test_bad_qc_and_limit_and_negative() -> None:
    df = hourly([10.0, 985.0, -1.0, 0.0])
    df.loc[df.index[0], "qc"] = "Invalid"
    assert clean.find_bad_qc(df, ["Invalid"]).tolist() == [True, False, False, False]
    assert clean.find_at_limit(df, 985).tolist() == [False, True, False, False]
    assert clean.find_too_low(df, 0).tolist() == [False, False, True, False]


def test_stuck_needs_enough_hours_in_a_row() -> None:
    assert clean.find_stuck(hourly([7.0] * 6 + [8.0]), 6).tolist() == [True] * 6 + [False]
    assert not clean.find_stuck(hourly([7.0] * 5), 6).any()


def test_stuck_is_broken_by_a_gap() -> None:
    assert not clean.find_stuck(hourly([7.0] * 3 + [NAN] + [7.0] * 3), 6).any()
    assert not clean.find_stuck(hourly([NAN] * 10), 6).any()


def test_spike_is_one_hour_not_an_episode() -> None:
    rule = CFG["pm25"]["spike"]
    assert clean.find_spikes(hourly([30, 30, 30, 400, 30, 30, 30.0]), **rule).sum() == 1
    assert not clean.find_spikes(hourly([30, 30, 390, 400, 395, 30, 30.0]), **rule).any()


def test_only_short_gaps_are_filled() -> None:
    value = hourly([0.0, NAN, NAN, NAN, 4.0, NAN, NAN, NAN, NAN, 9.0])["pm25"]
    filled, flag = clean.fill_short_gaps(value, 3)
    assert filled.iloc[:5].tolist() == [0.0, 1.0, 2.0, 3.0, 4.0]
    assert filled.iloc[5:9].isna().all()
    assert flag.sum() == 3


def test_gap_at_the_edge_is_not_filled() -> None:
    filled, flag = clean.fill_short_gaps(hourly([NAN, 5.0, NAN])["pm25"], 3)
    assert filled.isna().sum() == 2 and not flag.any()


def test_filling_never_changes_the_original_column() -> None:
    df = raw(2020, [f"2020-01-01 0{h}:00" for h in (1, 2, 3, 5)])
    out, log = clean.clean_pm25(df, CFG)
    assert out["pm25"].isna().sum() == 1
    assert out["pm25_filled"].isna().sum() == 0
    assert log["step"].is_unique


def test_rain_moves_to_the_hour_it_fell_in_and_limits_apply() -> None:
    index = pd.date_range("2020-01-01", periods=3, freq="h", tz="Asia/Dhaka")
    df = pd.DataFrame(
        {"precipitation": [0.0, 5.0, 0.0], "temperature_2m": [20.0, 99.0, 20.0]}, index
    )
    limits = {k: CFG["weather_limits"][k] for k in df.columns}
    out, removed = clean.clean_weather(df, limits)
    assert out["precipitation"].iloc[0] == 5.0
    assert removed["temperature_2m"] == 1 and pd.isna(out["temperature_2m"].iloc[1])
