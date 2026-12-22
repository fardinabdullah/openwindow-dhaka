"""Download data and save every reply unchanged.

Two commands:

    python -m openwindow.collect history   # several years, run on the laptop
    python -m openwindow.collect daily     # today's forecasts, run every day

Rules: the bytes we receive are the bytes we save, a file is never
overwritten, and every file gets one line in a ``manifest.jsonl`` saying where
it came from and when.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from openwindow.config import load_config
from openwindow.sources import SESSION, TIMEOUT_S, open_meteo_params, parse_open_meteo

DHAKA = ZoneInfo("Asia/Dhaka")
RAW_DIR = Path(__file__).resolve().parents[2] / "data" / "raw"


@dataclass(frozen=True)
class Job:
    """One file to download: where from, and where to save it."""

    source: str
    filename: str
    url: str
    params: dict[str, str | int] = field(default_factory=dict)
    hourly: bool = False  # True for Open-Meteo hourly replies, which we can check


Fetcher = Callable[[Job], bytes]


def download(job: Job) -> bytes:
    """Get the raw bytes for a job. Raises if the server reports an error."""
    resp = SESSION.get(job.url, params=job.params, timeout=TIMEOUT_S)
    resp.raise_for_status()
    return resp.content


def check_hourly(content: bytes) -> None:
    """Raise if an hourly reply is not in Dhaka time or holds no values at all."""
    df = parse_open_meteo(json.loads(content))
    if df.empty or df.isna().all(axis=None):
        raise ValueError("reply contains no values")


def save_raw(content: bytes, path: Path) -> None:
    """Write bytes unchanged. Refuses to overwrite an existing file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as f:
        f.write(content)


def manifest_entry(job: Job, content: bytes, path: Path, now: datetime) -> dict:
    """Describe one saved file: origin, time, size and checksum."""
    return {
        "file": path.name,
        "source": job.source,
        "url": job.url,
        "params": job.params,
        "downloaded_at": now.isoformat(timespec="seconds"),
        "bytes": len(content),
        "sha256": hashlib.sha256(content).hexdigest(),
    }


def append_manifest(folder: Path, entry: dict) -> None:
    """Add one line to the folder's ``manifest.jsonl``."""
    with (folder / "manifest.jsonl").open("a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def year_ranges(first: date, last: date) -> list[tuple[date, date]]:
    """Split a period into calendar years, e.g. one download per year."""
    return [
        (max(first, date(y, 1, 1)), min(last, date(y, 12, 31)))
        for y in range(first.year, last.year + 1)
    ]


def history_jobs(today: date) -> list[Job]:
    """List every file needed for the full history."""
    cfg = load_config("sources")
    om, hist, emb = cfg["open_meteo"], cfg["history"], cfg["embassy"]
    jobs = [
        Job("embassy", f"embassy_pm25_{year}.csv", emb["url"].format(year=year))
        for year in range(emb["first_year"], emb["last_year"] + 1)
    ]
    series = [
        ("weather_archive", om["archive_url"], om["weather_hourly"], {}),
        ("cams_archive", om["air_quality_url"], om["air_quality_hourly"], {}),
    ]
    for name in ("previous_runs", "previous_runs_day4"):
        prev = hist[name]
        variables = [f"{v}_previous_day{n}" for v in prev["variables"] for n in prev["lead_days"]]
        series.append((name, om["previous_runs_url"], variables, {"models": prev["model"]}))
    for name, url, variables, extra in series:
        first = date.fromisoformat(hist[name]["first_date"])
        last = today - timedelta(days=hist[name]["lag_days"])
        for start, end in year_ranges(first, last):
            params = open_meteo_params(
                variables, start_date=start.isoformat(), end_date=end.isoformat(), **extra
            )
            jobs.append(Job(name, f"{name}_{start}_{end}.json", url, params, hourly=True))
    return jobs


def collect_history(raw_dir: Path, now: datetime, fetch: Fetcher = download) -> list[str]:
    """Download missing history files into ``raw_dir/<source>/<date>/``.

    Files already downloaded on any earlier day are skipped, so it is safe to
    run again after a network problem. Returns a list of failures.
    """
    todo = [
        j for j in history_jobs(now.date()) if not any(raw_dir.glob(f"{j.source}/*/{j.filename}"))
    ]

    def attempt(job: Job) -> bytes | Exception:
        try:
            content = fetch(job)
            if job.hourly:
                check_hourly(content)
            return content
        except Exception as err:  # keep going: one bad file must not stop the rest
            return err

    failures = []
    with ThreadPoolExecutor(load_config("sources")["history"]["workers"]) as pool:
        for job, result in zip(todo, pool.map(attempt, todo), strict=True):
            if isinstance(result, Exception):
                failures.append(f"{job.filename}: {result}")
                continue
            path = raw_dir / job.source / now.date().isoformat() / job.filename
            save_raw(result, path)
            append_manifest(path.parent, manifest_entry(job, result, path, now))
            print(f"saved {path.relative_to(raw_dir)} ({len(result):,} bytes)")
    return failures


def daily_jobs() -> list[Job]:
    """List today's files: model run times, forecasts, then run times again.

    The run times ("meta") tell us when each forecast was issued. We read them
    before and after the forecasts: if both agree, the issue time is certain.
    """
    cfg = load_config("sources")
    om, day = cfg["open_meteo"], cfg["daily"]

    def meta(when: str) -> list[Job]:
        weather = [(m, om["weather_meta_url"]) for m in day["weather_meta_models"]]
        cams = [(m, om["air_quality_meta_url"]) for m in day["cams_meta_models"]]
        return [
            Job("meta", f"meta_{when}_{m}.json", url.format(model=m)) for m, url in weather + cams
        ]

    forecasts = [
        Job(
            "weather_forecast",
            f"weather_forecast_{model}.json",
            om["forecast_url"],
            open_meteo_params(
                [*om["weather_hourly"], *day["weather_extra"]],
                models=model,
                past_days=day["past_days"],
                forecast_days=day["weather_forecast_days"],
            ),
            hourly=True,
        )
        for model in day["weather_models"]
    ]
    forecasts.append(
        Job(
            "cams_forecast",
            "cams_forecast.json",
            om["air_quality_url"],
            open_meteo_params(
                om["air_quality_hourly"],
                past_days=day["past_days"],
                forecast_days=day["cams_forecast_days"],
            ),
            hourly=True,
        )
    )
    return [*meta("before"), *forecasts, *meta("after")]


def collect_daily(out_dir: Path, now: datetime, fetch: Fetcher = download) -> list[str]:
    """Save today's forecasts in ``out_dir/<YYYY>/<date>/<HHMMSS>/`` (Dhaka time).

    Each run has its own folder, so running twice in a day overwrites nothing.
    If one source fails the others are still saved. Returns the failures.
    """
    folder = out_dir / f"{now:%Y}" / f"{now:%Y-%m-%d}" / f"{now:%H%M%S}"
    failures = []
    for job in daily_jobs():
        try:
            content = fetch(job)
            if job.hourly:
                check_hourly(content)
        except Exception as err:
            failures.append(f"{job.filename}: {err}")
            continue
        path = folder / job.filename
        save_raw(content, path)
        append_manifest(folder, manifest_entry(job, content, path, datetime.now(DHAKA)))
        print(f"saved {path.relative_to(out_dir)} ({len(content):,} bytes)")
    return failures


def main() -> int:
    """Command line entry point. Returns 1 if any download failed."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=["history", "daily"])
    parser.add_argument("--out", type=Path, help="folder to save in (default: data/raw)")
    args = parser.parse_args()

    now = datetime.now(DHAKA)
    if args.command == "history":
        failures = collect_history(args.out or RAW_DIR, now)
    else:
        failures = collect_daily(args.out or RAW_DIR / "daily", now)
    for failure in failures:
        print(f"FAILED {failure}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
