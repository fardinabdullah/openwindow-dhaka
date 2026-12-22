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


def test_score_table_marks_the_best_method() -> None:
    text = paper.table_scores(pd.read_csv(paper.RESULTS / "test_by_horizon.csv"))
    ours = text.splitlines()[-1]
    assert ours.startswith("| LightGBM (ours) | 17.5 / 32.9")  # not the best at 1 hour
    assert "**32.2** / 55.1 / −12.4" in ours
