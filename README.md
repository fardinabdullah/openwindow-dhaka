# OpenWindow Dhaka 🪟

**"Should I open my window today?"** · *আজ কি জানালা খুলবেন?*

Current conditions and 1–3 day forecasts of air quality (PM2.5 / AQI),
weather and heat stress for Dhaka, Bangladesh, turned into simple health
advice in English and Bangla.

**Open the app: https://openwindow-dhaka.streamlit.app** ([বাংলা](https://openwindow-dhaka.streamlit.app/?lang=bn))

> ⚠️ Student project. Not an official warning service.

**Status:** Phase 7 done: the dashboard is online, in English and Bangla. "Now" comes from
open low-cost sensors in Dhaka. The coming days are an *estimate* (average error 32 µg/m³ in 2023), and the app says so.
The [health advice has its sources and limits](docs/advice_sources.md). On 15 months of unseen data, our model beat CAMS and all simple
baselines on average at 1 to 72 hours, but it misses sudden peaks:
[forecast report](docs/forecast_report.md). Also read the
[cleaning report](docs/cleaning_report.md) (nine years of hourly PM2.5) and
[what the data shows](docs/eda_findings.md). A daily job saves weather and CAMS
forecasts to the [`data` branch](https://github.com/fardinabdullah/openwindow-dhaka/tree/data). See [`PLAN.md`](PLAN.md),
[`PROGRESS.md`](PROGRESS.md) and the design in [`docs/design.md`](docs/design.md).

## Run it locally

```bash
py -3.12 -m venv .venv
.venv\Scripts\activate          # Windows (Linux/macOS: source .venv/bin/activate)
pip install -r requirements.txt -r requirements-dev.txt
pip install -e . --no-deps
pre-commit install
pytest
```

## Collect and clean the data

```bash
python -m openwindow.collect history   # all past years, about 20 MB in data/raw/
python -m openwindow.collect daily     # today's forecasts
python -m openwindow.clean             # build the clean hourly tables
python -m openwindow.evaluate validate # train and score the forecasts (about 2 minutes)
python -m openwindow.advice --pm25 89 --temp 31 --humidity 60 --lang bn   # try the advice
```

## Run the dashboard

```bash
streamlit run app/streamlit_app.py
```

It reads the newest forecast from the `data` branch. To use your own files instead, make them with
`python -m openwindow.predict` (`train`, `history`, then `publish`) and set `OPENWINDOW_DATA` to
their folder.

## What runs by itself

- **Every hour:** read the open low-cost sensors in Dhaka and save the city median (`openwindow.track observe`).
- **Every day at 05:07:** collect the forecasts, make ours, and compare older forecasts with the
  measurements, next to CAMS (`openwindow.track score`). A backup run starts at 07:37.

GitHub Actions runs both and saves to the `data` branch. The app reads from there.

## Why we do not forecast the weather ourselves

We forecast only PM2.5. For temperature, rain and wind we show professional forecasts, and
compute the heat index from them. Weather services use physics models, satellites and
supercomputers, so a small local model would be worse. PM2.5 is different: the global forecast is
far too low for Dhaka, so a local model can really help.

## Research question

Can a local machine-learning model forecast Dhaka's PM2.5 better than the
global CAMS forecast and simple baselines, and for which horizons and seasons?

## Licence

Code: MIT. Data sources keep their own licences (listed in `docs/` from Phase 1).
Built with AI assistance (Claude).
