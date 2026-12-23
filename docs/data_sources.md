# Data sources

Checked on 2026-12-18 (Phase 1). Test downloads and plots are in
`notebooks/01_explore_sources.ipynb`; figures are in `docs/figures/01_*.png`.

## Summary table

| Source | Variables | Time range | Resolution | Access | Licence / terms | Problems found |
|---|---|---|---|---|---|---|
| **US Embassy Dhaka monitor** (AirNow, US Dept. of State), BAM-1020 | PM2.5 raw + NowCast, AQI, QC flag | 2016-03 → **2025-03-24** | Hourly, 1 point | Yearly CSV files, no key | US government data (public domain). Credit: "U.S. Department of State / AirNow" | **Feed stopped in March 2025** (budget cut, see below). Sensor failure Aug–Oct 2018 (mostly no data, scattered readings of 985 µg/m³); negative values (min −15); 6 duplicate timestamps; missing 17 % (2016), 25 % (2018); time labels that shift by one hour in 2021 and 2024 (repaired, see `cleaning_report.md`) |
| **OpenAQ v3** | PM2.5 from many providers (embassy copy, low-cost sensors, maybe DoE) | Varies by station | Hourly | Free API key; 60 req/min, 2,000/h | Each provider keeps its own licence; OpenAQ terms ask for attribution | **API not tested yet: needs your key.** This is our best chance of a *live* PM2.5 source. Found in Phase 3: past files are also public without a key (`openaq-data-archive` on Amazon S3); the embassy is stations 2445 and 8415 |
| **AirGradient map: sensors of Jahangirnagar University** (Dept. of Public Health and Informatics) | PM2.5, PM10, temperature, humidity | Current reading only; history needs the owner's token | ~18 low-cost sensors in and around Dhaka | Open API, no key | **No clear licence for the data found.** We save only the city median and credit both. Ask the department before using it in the paper | Found in Phase 8 (2026-12-22). Low-cost Plantower sensors; we apply the [US EPA correction](https://www.airgradient.com/documentation/correction-algorithms/), which was not tuned for Dhaka |
| **Bangladesh DoE CAMS stations** | PM2.5, PM10, gases | Since ~2012 (reported) | Hourly | No public API found | Unclear | Not publicly accessible as far as we found; may appear in OpenAQ |
| **Open-Meteo weather archive** (ERA5 reanalysis) | Temperature, humidity, feels-like, rain, wind, pressure, boundary-layer height | 1940 → about 5 days ago | Hourly, ~25 km grid | No key | CC BY 4.0; non-commercial free tier. Credit Open-Meteo + ECMWF ERA5 | None for 2016–2025. Boundary-layer height (BLH) is missing from **1 January to 1 July 2024** (complete in other years), which falls in our proposed test period. Reanalysis is a model, not a station |
| **Open-Meteo historical forecast / previous runs** | Same weather variables, *as forecast* | ~2021 → now | Hourly | No key | Same as above | Useful to train with *real forecasts* as features (no leakage). Checked in Phase 2 (GFS): 1–3 day-old temperature forecasts exist from 2021, but **humidity, rain, wind and pressure only from early 2024**, and BLH never |
| **Open-Meteo forecast API** | Weather forecast, 7+ days | Now | Hourly | No key | Same as above | — |
| **CAMS global via Open-Meteo air-quality API** | PM2.5, PM10, US AQI, dust… | Archive **2022-08-05** → now; forecast 5 days | Hourly (3-hourly model), 0.4° (~45 km) | No key | Credit "CAMS / Copernicus" + Open-Meteo | **Strong low bias**: −55 µg/m³ on average vs embassy, −128 in January (corr 0.70, 23,048 shared hours). Archive is the *latest* forecast for each hour, not fixed lead times |
| **CAMS via Copernicus ADS** (`cams-global-atmospheric-composition-forecasts`) | PM2.5 and more, every run | 2015 → now | 1-hourly, 0.4° | Free ECMWF account + key | CAMS licence (free, attribution) | **Works** (2026-12-23): 33 monthly files, July 2022 to March 2025, every run complete, about 6 MB. The only source of true *past* CAMS forecasts at 24/48/72 h lead |
| **NASA POWER** (backup weather) | T2M, RH2M, … | 2001 → now | Hourly, 0.5° | No key | Public, attribution | Works. Coarser than ERA5; keep as backup only |

## Big finding 1: the US Embassy feed stopped

In March 2025 the US State Department stopped publishing embassy air-quality
data worldwide, citing budget limits ([CBS News](https://www.cbsnews.com/news/state-department-stops-reporting-air-quality-levels),
[NBC News](https://www.nbcnews.com/news/world/us-embassies-end-air-pollution-monitoring-spurred-china-others-action-rcna194825)).
The archive we downloaded ends on **2025-03-24 19:00**.

What this means:
- **Training and the paper are fine:** 9 years of high-quality reference data
  (2016-03 → 2025-03) is a strong dataset.
- **The live app needs another observed source.** Candidates are OpenAQ stations
  (low-cost sensors or DoE) once we have a key. If no good live station exists,
  the app can still show *forecasts*, but "current PM2.5" would come from
  CAMS-based estimates. We would have to label that clearly.
- **Live evaluation (Phase 8)** depends on the same live source.

## Big finding 2: CAMS is far too low for Dhaka

Over 23,048 shared hours (Aug 2022 – Mar 2025), CAMS is on average
**55 µg/m³ below** the embassy monitor. The gap is largest in winter (Jan −128,
Dec −116) and smallest in the monsoon (Jul −18). The ups and downs match
reasonably (correlation 0.70). See `docs/figures/01_embassy_vs_cams.png`.

This is honest good news for the research question, **but also a trap**:
beating raw CAMS will be easy. To be fair, the baselines in Phase 5 must
include a **bias-corrected CAMS** (for example, CAMS plus the average error by
month and hour, learned on training data only). Otherwise the result will look
"too good".

## Are past CAMS forecasts available?

- **Open-Meteo:** only a stitched "latest forecast" series. We tried the
  `pm2_5_previous_day1..3` variables, which would give forecasts issued 1–3
  days earlier, but they are empty. So this series behaves like a 0–12 h
  forecast, not a 24/48/72 h one.
- **Copernicus ADS:** the full forecast archive since 2015 (00 and 12 UTC
  runs). This gives true lead times for the overlap with the embassy data
  (2016–2025). It needs a free account. Done on 2026-12-23 for July 2022 to
  March 2025: see `src/openwindow/cams.py` and `docs/forecast_report.md`.
- **Our own archive:** from Phase 2, the daily job saves each day's CAMS
  forecast. This is needed for live evaluation from now on, whatever we decide
  about ADS.

## Past weather forecasts are short (found in Phase 2)

Forecasts with a known lead time (issued 1, 2 or 3 days earlier) cover wind and
rain only from early 2024, but the embassy PM2.5 record ends in March 2025. So
only about 14 months have both. In Phase 5 we must choose between training on
ERA5 weather for the long history (more data, but the weather is "too perfect")
and training on real forecasts only (honest, but little data). Using ERA5
future weather in the *test* would be leakage.

## Recommendation

1. **Target (observed PM2.5) for training and the paper:** the US Embassy
   archive, 2016-03 → 2025-03-24.
2. **Weather features:** Open-Meteo. Use ERA5 archive for history, and
   historical forecasts / previous runs where available, so features are real
   forecasts (no leakage). NASA POWER is a backup.
3. **CAMS baseline:** download true past forecasts from ADS (needs your
   account) for the paper. Use the Open-Meteo CAMS API for today's forecast in
   the app, and archive it daily from Phase 2.
4. **Live observations:** decide after checking OpenAQ stations (needs your
   key).
5. **Split idea (decide in Phase 5):** train 2016–2022, validate 2023, test
   2024-01 → 2025-03 (used once).

## Credits we must show in the app
- U.S. Department of State / AirNow: US Embassy Dhaka PM2.5 data.
- Open-Meteo (open-meteo.com), CC BY 4.0, with ECMWF ERA5 / national weather models.
- Copernicus Atmosphere Monitoring Service (CAMS), via Open-Meteo and the ADS.
- OpenAQ and the original data providers (if used).
- NASA POWER (if used).
