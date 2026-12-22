"""Real past CAMS forecasts, and a fair test of CAMS at each horizon.

    python -m openwindow.cams try                  # one recent day: checks key and format
    python -m openwindow.cams download             # all months (slow: old data is on tape)
    python -m openwindow.cams compare validation   # score CAMS again on saved predictions
    python -m openwindow.cams compare test

The free CAMS archive we used before keeps only the newest forecast for each hour.
Here we use every run of the Copernicus Atmosphere Data Store. For a forecast made
at time t we take the newest run that was already published at t.

"compare" trains nothing. It replaces only the two CAMS columns in the saved
predictions; our own model's forecasts stay exactly as they were.
"""

from __future__ import annotations

import argparse
import io
import os
import zipfile
from calendar import monthrange
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
from dotenv import load_dotenv

from openwindow import models
from openwindow.collect import DHAKA, RAW_DIR, Job, append_manifest, manifest_entry
from openwindow.config import load_config
from openwindow.evaluate import PREDICTIONS, RESULTS, load_series, skill_interval, summary

ROOT = Path(__file__).resolve().parents[2]
FOLDER = "cams_forecasts"
TRY_FOLDER = "cams_forecasts_try"
UG_PER_KG = 1e9


def months(first: str, last: str) -> list[tuple[date, date]]:
    """First and last day of every month, e.g. from "2022-07" to "2025-03"."""
    return [
        (p.start_time.date(), date(p.year, p.month, monthrange(p.year, p.month)[1]))
        for p in pd.period_range(first, last, freq="M")
    ]


def make_request(start: date, end: date, cfg: dict) -> dict:
    """What we ask the data store for: PM2.5 around Dhaka, all runs and lead times."""
    return {
        "variable": ["particulate_matter_2.5um"],
        "date": [f"{start}/{end}"],
        "time": cfg["runs_utc"],
        "leadtime_hour": [str(h) for h in range(cfg["max_lead_h"] + 1)],
        "type": ["forecast"],
        "data_format": "netcdf_zip",
        "area": cfg["area"],
    }


def fetch(request: dict, target: Path, cfg: dict) -> None:
    """Download one request to ``target``. The key comes from ``.env``."""
    import cdsapi  # only this function needs it

    key = os.environ.get(cfg["api_key_env"], "").strip()
    if not key:
        raise SystemExit(f"No key found. Put {cfg['api_key_env']}=... in the file .env")
    client = cdsapi.Client(url=cfg["url"], key=key, quiet=True, progress=False)
    client.retrieve(cfg["dataset"], request, str(target))


def download(ranges: list[tuple[date, date]], folder: str, cfg: dict) -> list[str]:
    """Save each period unchanged as one file. Periods we already have are skipped."""
    now = datetime.now(DHAKA)
    out_dir = RAW_DIR / folder / now.date().isoformat()
    out_dir.mkdir(parents=True, exist_ok=True)

    def one(period: tuple[date, date]) -> str | None:
        name = f"cams_{period[0]}_{period[1]}.zip"
        if any((RAW_DIR / folder).glob(f"*/{name}")):
            return None
        request, part = make_request(*period, cfg), out_dir / f"{name}.part"
        try:
            fetch(request, part, cfg)
            content = part.read_bytes()
            check_complete(read_zip(content), *period, cfg)
        except Exception as err:  # one bad month must not stop the others
            part.unlink(missing_ok=True)
            return f"{name}: {err}"
        part.rename(out_dir / name)
        job = Job(folder, name, f"{cfg['url']} {cfg['dataset']}", request)
        append_manifest(out_dir, manifest_entry(job, content, out_dir / name, datetime.now(DHAKA)))
        print(f"saved {name} ({len(content):,} bytes)", flush=True)
        return None

    with ThreadPoolExecutor(cfg["workers"]) as pool:
        return [failure for failure in pool.map(one, ranges) if failure]


def read_zip(content: bytes) -> pd.DataFrame:
    """PM2.5 in µg/m³ at the grid point nearest to Dhaka: columns run, lead_h, pm25."""
    import xarray as xr

    city = load_config("city")
    parts = []
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        for name in archive.namelist():
            if not name.endswith(".nc"):
                continue
            with xr.open_dataset(
                io.BytesIO(archive.read(name)), engine="h5netcdf", decode_timedelta=True
            ) as data:
                values = data["pm2p5"].sel(
                    latitude=city["latitude"], longitude=city["longitude"], method="nearest"
                )
                table = values.to_dataframe().reset_index()
            lead = table["forecast_period"] / pd.Timedelta(hours=1)
            parts.append(
                pd.DataFrame(
                    {
                        "run": table["forecast_reference_time"].dt.tz_localize("UTC"),
                        "lead_h": lead.round().astype(int),
                        "pm25": table["pm2p5"] * UG_PER_KG,
                    }
                )
            )
    out = pd.concat(parts, ignore_index=True).dropna()
    return out.drop_duplicates(["run", "lead_h"]).sort_values(["run", "lead_h"], ignore_index=True)


def check_complete(table: pd.DataFrame, start: date, end: date, cfg: dict) -> None:
    """Raise if values are impossible or more than 5 % of the period is absent."""
    expected = ((end - start).days + 1) * len(cfg["runs_utc"]) * (cfg["max_lead_h"] + 1)
    if len(table) < 0.95 * expected:
        raise ValueError(f"only {len(table)} of {expected} values")
    if not table["pm25"].between(0, 3000).all():
        raise ValueError("impossible PM2.5 values: check the unit")


def known_forecast(runs: pd.DataFrame, horizon: int, delay_h: int) -> pd.Series:
    """CAMS for each hour, as it was known ``horizon`` hours earlier (Dhaka time).

    A run counts as known ``delay_h`` hours after its start time. If the newest
    run is absent, the one before it is used, as in real life.
    """
    valid = runs["run"] + pd.to_timedelta(runs["lead_h"], unit="h")
    known = runs["run"] + pd.Timedelta(hours=delay_h) <= valid - pd.Timedelta(hours=horizon)
    table = pd.DataFrame({"time": valid, "run": runs["run"], "pm25": runs["pm25"]})[known]
    newest = table.sort_values("run").drop_duplicates("time", keep="last")
    return newest.set_index("time")["pm25"].sort_index().tz_convert("Asia/Dhaka").asfreq("h")


def replace_cams(
    predictions: pd.DataFrame, pm: pd.Series, runs: pd.DataFrame, delay_h: int, days: int
) -> pd.DataFrame:
    """The same predictions, with both CAMS columns made from real past forecasts."""
    parts = []
    for horizon, rows in predictions.groupby("horizon"):
        cams = known_forecast(runs, horizon, delay_h).reindex(pm.index)
        origin = pd.DatetimeIndex(rows["origin"])
        fixed = models.corrected_cams(pm, cams, horizon, days)
        raw = cams.reindex(origin + pd.Timedelta(hours=horizon)).to_numpy()
        new = {"CAMS": raw, "CAMS corrected": fixed.reindex(origin).to_numpy()}
        parts.append(rows.assign(**new))
    return pd.concat(parts, ignore_index=True)


def compare(name: str) -> pd.DataFrame:
    """Score again with real CAMS forecasts and save ``<name>_real_cams_*.csv``."""
    cfg = load_config("sources")["cams_forecasts"]
    paths = sorted(RAW_DIR.glob(f"{FOLDER}/*/*.zip"))
    if len(paths) < len(months(cfg["first_month"], cfg["last_month"])):
        raise SystemExit("Some months are missing. Run the download first.")
    runs = pd.concat([read_zip(p.read_bytes()) for p in paths], ignore_index=True)
    old = pd.read_parquet(PREDICTIONS / f"{name}_predictions.parquet")
    days = load_config("model")["cams_correction_days"]
    new = replace_cams(old, load_series()[0], runs, cfg["delay_h"], days)
    intervals = []
    for horizon, rows in new.groupby("horizon"):
        # The same hours for every method, as in the main tables.
        rows = rows.dropna(subset=[c for c in rows if c not in ("low", "high")])
        for reference in ("CAMS", "CAMS corrected"):
            for season, part in [("All", rows), *rows.groupby("season")]:
                values = np.multiply(100, skill_interval(part, "LightGBM", reference))
                intervals.append([horizon, season, reference, *values])
    columns = ["horizon", "season", "reference", "skill", "low", "high"]
    tables = {
        "by_horizon": summary(new, ["horizon"]).round(3),
        "by_season": summary(new, ["horizon", "season"]).round(3),
        "intervals": pd.DataFrame(intervals, columns=columns).round(1),
    }
    for part, table in tables.items():
        path = RESULTS / f"{name}_real_cams_{part}.csv"
        table.to_csv(path, index=False, lineterminator="\n")
    return tables["by_horizon"]


def main() -> int:
    """Command line entry point. Returns 1 if a download failed."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=["try", "download", "compare"])
    parser.add_argument("period", nargs="?", choices=["validation", "test"])
    args = parser.parse_args()
    if args.command == "compare":
        if not args.period:
            parser.error("compare needs: validation or test")
        print(compare(args.period).to_string())
        return 0
    load_dotenv(ROOT / ".env")
    cfg = load_config("sources")["cams_forecasts"]
    if args.command == "try":
        day = datetime.now(DHAKA).date() - timedelta(days=3)
        failures = download([(day, day)], TRY_FOLDER, cfg)
    else:
        failures = download(months(cfg["first_month"], cfg["last_month"]), FOLDER, cfg)
    print("\n".join(["Failed:", *failures]) if failures else "All files are here.")
    return int(bool(failures))


if __name__ == "__main__":
    raise SystemExit(main())
