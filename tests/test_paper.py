"""The paper must show exactly the saved results."""

import pandas as pd
import pytest

from openwindow import paper


def test_labels_are_moved_apart_but_keep_their_order() -> None:
    placed = paper.spread([38.6, 37.6, 58.0, 38.9], gap=3)
    ordered = sorted(placed)
    assert min(b - a for a, b in zip(ordered[:-1], ordered[1:], strict=True)) >= 3 - 1e-3
    assert placed[1] < placed[0] < placed[3] < placed[2]


def test_intervals_agree_with_the_saved_errors() -> None:
    """The interval table was copied from the report, so check it for typing errors."""
    scores = pd.read_csv(paper.RESULTS / "test_by_horizon.csv")
    mae = scores.pivot(index="horizon", columns="method", values="MAE")
    table = pd.read_csv(paper.RESULTS / "test_skill_intervals.csv")
    assert len(table) == 25
    for row in table.itertuples():
        skill = 100 * (1 - mae.loc[row.horizon, "LightGBM"] / mae.loc[row.horizon, row.reference])
        assert row.skill == pytest.approx(skill, abs=1.01)
        assert row.low < row.skill < row.high


def test_real_cams_changes_only_the_cams_rows() -> None:
    """Our model was not trained or scored differently: only CAMS was replaced."""
    keys = ["horizon", "method"]
    old = pd.read_csv(paper.RESULTS / "test_by_horizon.csv").set_index(keys)
    new = pd.read_csv(paper.RESULTS / "test_real_cams_by_horizon.csv").set_index(keys)
    same = ["hours", "MAE", "RMSE", "bias"]
    ours = ~old.index.get_level_values("method").str.startswith("CAMS")
    pd.testing.assert_frame_equal(old.loc[ours, same], new.loc[old.index][ours][same])
    assert (new.loc[old.index].loc[~ours, "MAE"] > old.loc[~ours, "MAE"]).all()


def test_intervals_use_the_real_cams_forecasts() -> None:
    table = paper.load_intervals()
    assert len(table) == 25
    row = table.query("reference == 'CAMS corrected' and horizon == 24").iloc[0]
    assert (row["skill"], row["low"], row["high"]) == (20.5, 14.2, 26.8)


def test_score_table_marks_the_best_method() -> None:
    text = paper.table_scores(pd.read_csv(paper.RESULTS / "test_by_horizon.csv"))
    ours = text.splitlines()[-1]
    assert ours.startswith("| LightGBM (ours) | 17.5 / 32.9")  # not the best at 1 hour
    assert "**32.2** / 55.1 / −12.4" in ours
