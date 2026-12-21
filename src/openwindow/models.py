"""Baselines and the LightGBM forecast model.

Every function returns predictions for the given origin hours. The model works on
the logarithm of PM2.5, so an error from 20 to 40 counts like one from 100 to 200.
"""

from __future__ import annotations

import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from openwindow.features import same_hour_known


def simple_baselines(pm: pd.Series, horizon: int) -> pd.DataFrame:
    """Forecasts that need no training."""
    week_back = 168 * ((horizon - 1) // 168 + 1) - horizon
    return pd.DataFrame(
        {
            "Same as now": pm,
            "Same hour, last day": same_hour_known(pm, horizon),
            "Same hour, last week": pm.shift(week_back),
        }
    )


def usual_level(train: pd.Series, target: pd.DatetimeIndex) -> np.ndarray:
    """Median of the training years for the target's month and hour."""
    table = train.groupby([train.index.month, train.index.hour]).median()
    return table.reindex(pd.MultiIndex.from_arrays([target.month, target.hour])).to_numpy()


def corrected_cams(pm: pd.Series, cams: pd.Series, horizon: int, days: int) -> pd.Series:
    """CAMS at the target, scaled by its own error over the last ``days`` days.

    The scale is mean observed / mean CAMS at the same hour of day, and uses only
    hours up to the origin.
    """
    both = pm.notna() & cams.notna()
    seen, model = pm.where(both), cams.where(both)

    def recent(value: pd.Series) -> pd.Series:
        by_day = pd.concat([value.shift(24 * d) for d in range(days)], axis=1)
        return by_day.mean(axis=1).where(by_day.notna().sum(axis=1) >= days // 2)

    scale = same_hour_known(recent(seen) / recent(model), horizon)
    return cams.shift(-horizon) * scale


def _log(value: pd.DataFrame | pd.Series) -> pd.DataFrame | pd.Series:
    return np.log(value.clip(lower=1))


def fit_linear(x: pd.DataFrame, y: pd.Series):
    """Linear regression on logarithms, with month-free simple inputs."""
    model = make_pipeline(SimpleImputer(), StandardScaler(), Ridge(alpha=1.0))
    return model.fit(linear_inputs(x), _log(y))


def linear_inputs(x: pd.DataFrame) -> pd.DataFrame:
    """Logarithm of the PM2.5 columns, and the hour as a point on a circle."""
    out = x.copy()
    pm_columns = [c for c in x if c.startswith("pm_") and c != "pm_change_3h"]
    out[pm_columns] = _log(x[pm_columns])
    angle = 2 * np.pi * x["hour"] / 24
    return out.drop(columns="hour").assign(hour_sin=np.sin(angle), hour_cos=np.cos(angle))


def predict_linear(model, x: pd.DataFrame) -> np.ndarray:
    """Linear forecast, back in ug/m3."""
    return np.exp(model.predict(linear_inputs(x)))


def fit_lightgbm(x: pd.DataFrame, y: pd.Series, quantile: float, params: dict) -> lgb.LGBMRegressor:
    """One gradient-boosting model for one quantile."""
    model = lgb.LGBMRegressor(objective="quantile", alpha=quantile, **params)
    return model.fit(x, _log(y))


def predict_lightgbm(models: dict[float, lgb.LGBMRegressor], x: pd.DataFrame) -> pd.DataFrame:
    """All quantiles in ug/m3, sorted so that a lower one is never above a higher one."""
    raw = np.column_stack([np.exp(models[q].predict(x)) for q in sorted(models)])
    return pd.DataFrame(np.sort(raw, axis=1), index=x.index, columns=sorted(models))


def input_group(name: str) -> str:
    """Which kind of information an input is."""
    if name.startswith("pm_"):
        return "Past PM2.5"
    calendar = {"hour", "year_sin", "year_cos", "day_of_week", "eid"}
    return "Calendar" if name in calendar else "Weather forecast"


def input_effects(model: lgb.LGBMRegressor, x: pd.DataFrame) -> pd.Series:
    """Mean size of each input's effect on the forecast (SHAP values, log scale)."""
    values = model.predict(x, pred_contrib=True)[:, :-1]  # the last column is the average
    return pd.Series(np.abs(values).mean(axis=0), index=x.columns).sort_values(ascending=False)
