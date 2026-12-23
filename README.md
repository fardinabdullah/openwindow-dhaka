# OpenWindow Dhaka 🪟

**"Should I open my window today?"** · *আজ কি জানালা খুলবেন?*

[![Live app](https://img.shields.io/badge/live_app-open-257de0)](https://openwindow-dhaka.streamlit.app)
[![CI](https://github.com/fardinabdullah/openwindow-dhaka/actions/workflows/ci.yml/badge.svg)](https://github.com/fardinabdullah/openwindow-dhaka/actions/workflows/ci.yml)
[![Licence: MIT](https://img.shields.io/badge/licence-MIT-green)](LICENSE)

Air quality, weather and heat for Dhaka, Bangladesh: now and for the next 3 days, with simple health
advice in English and Bangla.

**➡️ [Open the app](https://openwindow-dhaka.streamlit.app)** · [বাংলায় দেখুন](https://openwindow-dhaka.streamlit.app/?lang=bn)

> ⚠️ Student project. Not an official warning service.

<p>
  <img src="docs/figures/app_home_en.png" alt="Home page in English: window answer, AQI, weather and best time to go outside" width="66%">
  <img src="docs/figures/app_home_bn.png" alt="Home page in Bangla on a phone" width="31%">
</p>

## What it does for people

- Answers one question: open the window now, or keep it closed?
- Shows the measured PM2.5 in Dhaka and the US AQI category.
- Finds the best hours to go out or to air a room.
- Gives advice for children, older people, people with asthma or heart disease, and outdoor workers.
  It follows US EPA, WHO and US National Weather Service guidance ([sources](docs/advice_sources.md)).
  No health professional has reviewed our texts yet.

## Can a small local model beat the global forecast?

**On average, yes.** We trained a LightGBM model on nine years of hourly PM2.5 from the US Embassy
monitor and tested it **once** on 15 unseen months (January 2024 to March 2025).

Average error in µg/m³ (lower is better):

| Method | 1 hour ahead | 24 hours | 72 hours |
|---|---|---|---|
| Same as now | 19.3 | 42.3 | 50.9 |
| Usual level for the month and hour | 37.6 | 37.6 | 37.6 |
| Linear regression | 18.7 | 35.0 | 38.9 |
| CAMS, the global forecast | 61.4 | 63.2 | 64.4 |
| CAMS, corrected with recent errors | 38.3 | 40.5 | 42.2 |
| **Our model** | **17.5** | **32.2** | **34.5** |

The CAMS rows use its real forecasts, as they were known 1, 24 and 72 hours before.

**Where it fails:**
- Sudden peaks. Above 225 µg/m³, the 24-hour forecast is about 100 µg/m³ too low.
- After the monsoon (October and November), it is only a little better than corrected CAMS at
  24 hours, and not clearly better at 48 and 72 hours.

**The app uses a different model.** The embassy monitor stopped in March 2025, and the tested model needs
its live readings. So the app shows an *estimate* from the CAMS and weather forecasts. In a check on 2023
its average error was 32 µg/m³ (48 in winter). "Now" comes from open low-cost sensors.

More: [forecast report](docs/forecast_report.md) · [paper outline](paper/outline.md)

## The data work

The raw record looked fine, but **about 17,700 hours had a time label that was one hour out of step**. We
found and repaired this, and removed only 0.3 % of the values. Every step is logged and tested:
[cleaning report](docs/cleaning_report.md) · [what the data shows](docs/eda_findings.md)

![Mean PM2.5 by month and hour](docs/figures/03_month_hour.png)

## How it works

1. **Every day**, GitHub Actions collects the weather and CAMS forecasts and makes our forecast.
2. **Up to once an hour**, it saves the middle value of about 15 open sensors in Dhaka.
3. Old forecasts are compared with these measurements. The result is on the app's About page.
4. Results go to the [`data` branch](https://github.com/fardinabdullah/openwindow-dhaka/tree/data), and
   the app reads them there.

GitHub often starts free jobs late, so some hours may be missing. We show professional forecasts for
temperature, rain and wind, because a small local model could not beat them.

## Run it yourself

Python 3.12, no GPU.

```bash
git clone https://github.com/fardinabdullah/openwindow-dhaka.git
cd openwindow-dhaka
py -3.12 -m venv .venv
.venv\Scripts\activate          # Linux and macOS: source .venv/bin/activate
pip install -r requirements.txt -r requirements-dev.txt
pip install -e . --no-deps
pytest                          # run the tests
streamlit run app/streamlit_app.py
```

Do the analysis again:

```bash
python -m openwindow.collect history     # download all past data, about 20 MB
python -m openwindow.clean               # clean hourly tables
python -m openwindow.evaluate validate   # train and score on 2021 to 2023
python -m openwindow.leakage             # why training on observed weather is a mistake
python -m openwindow.paper               # figures and tables of the paper
```

The final test is locked, so that nobody tunes the model on it by accident.

## Limits

- One value for all of Dhaka. Your street can be better or worse.
- The live sensors are low-cost and were never compared with the embassy monitor.
- AQI categories are made for 24-hour means. We apply them to single hours.

## Data sources and credits

- **PM2.5 history:** U.S. Department of State / AirNow.
- **Live PM2.5:** sensors of the Department of Public Health and Informatics, Jahangirnagar University, on
  the [AirGradient](https://www.airgradient.com/) map, with the US EPA correction.
- **Weather:** [Open-Meteo](https://open-meteo.com/) (CC BY 4.0), with ECMWF and NOAA models and ERA5.
- **Global air quality forecast:** Copernicus Atmosphere Monitoring Service (CAMS), through Open-Meteo
  and the Atmosphere Data Store. Contains modified Copernicus Atmosphere Monitoring Service information.
  Neither the European Commission nor ECMWF is responsible for our use of this information.

Details and terms: [data sources](docs/data_sources.md).

## Licence, citation and AI help

The code has the [MIT licence](LICENSE). The data keeps the licences of its owners. To cite this project,
use [`CITATION.cff`](CITATION.cff). It was built by Fardin Abdullah, a computer science student in
Bangladesh, **with AI assistance (Claude)**. How it was built: [plan](PLAN.md), [progress](PROGRESS.md),
[design](docs/design.md).
