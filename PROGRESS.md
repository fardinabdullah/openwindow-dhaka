# PROGRESS.md — Progress log

One short entry per phase: date, what was done, key results, open questions.

## 2026-12-18 — Phase 0: Design and setup

**Done**
- Design in `docs/design.md`: users, 4 page sketches (Home, Forecast, History,
  About), data needs, Mermaid architecture diagram.
- Name check: PyPI `openwindow` is free; no big project uses the name. But
  several small apps already use "OpenWindow" for the *same* idea
  ("OpenWindow: Weather tracker" on iOS/Snap, OpenWindow.live, "Open Window"
  on Product Hunt) and a C# library is called OpenWindow (46 stars).
  → **Decision: name the project "OpenWindow Dhaka"** (repo `openwindow-dhaka`,
  package `openwindow`).
- Decision: show **one value for Dhaka** (main long-record monitor), no map yet.
- Decision: public GitHub repo from the first commit.
- Repo structure, Python 3.12 venv, `pyproject.toml`, pinned
  `requirements.txt` + `requirements-dev.txt`, `.gitignore` (data/ and .env
  never committed), MIT licence, `.env.example`, `configs/city.yaml`.
- pre-commit (ruff, ruff-format, nbstripout, basic checks), first 2 tests,
  GitHub Actions CI (ruff + pytest).

**Open questions (for Phase 1)**
- Which monitor has the longest clean PM2.5 record (US Embassy via OpenAQ?)
- Are *past* CAMS forecasts downloadable, or must we start archiving them now?
- Bangla tagline: draft "আজ কি জানালা খুলবেন?" — please check it sounds natural.

## 2026-12-18 — Phase 1: Explore data sources

**Done**
- `src/openwindow/sources.py`: download helpers (US Embassy CSV, Open-Meteo
  weather archive, CAMS archive + forecast) with automatic retries;
  `explore.py`: coverage and comparison helpers; settings in `configs/sources.yaml`.
- `notebooks/01_explore_sources.ipynb` + figures `docs/figures/01_*.png`.
- `docs/data_sources.md`: source table, problems, recommendation.
- 8 tests pass (config, parsing, time zones, coverage).

**Key results**
- US Embassy PM2.5: 2016-03 → 2025-03-24, ~75,000 valid hours. **Public feed
  stopped in March 2025** (State Dept. budget cut): good for training, no live data.
- Data problems for Phase 3: stuck sensor ~985 µg/m³ (Aug–Oct 2018), negative
  values, 6 duplicate timestamps, big gaps in 2016 and 2018, 12-hour time labels.
- Weather (ERA5 via Open-Meteo): complete for 2016–2025.
- CAMS (Open-Meteo, Aug 2022+): corr 0.70 with the embassy, but **55 µg/m³ too
  low on average** (−128 in January). → Phase 5 must include a bias-corrected
  CAMS baseline, or our model will look too good.
- Past CAMS forecasts at fixed lead times: NOT in Open-Meteo; available in the
  Copernicus ADS archive (2015+). We archive our own daily from Phase 2.

**Open questions / reminders (skipped for now on request)**
- [ ] Get an **OpenAQ API key** (explore.openaq.org/register) → put it in `.env`
      → check which Dhaka stations are live. Needed for "current PM2.5" in the app.
- [ ] Decide on a **Copernicus ADS account** for true past CAMS forecasts (paper).

## 2026-12-21 — Phase 2: Data collection and daily collector

**Done**
- `src/openwindow/collect.py`: `history` (all past years) and `daily` (today's
  forecasts). Replies are saved unchanged, never overwritten, with a checksum.
- History downloaded: 32 files, about 20 MB in `data/raw/`. Checksums match; no
  skipped or repeated hours in the weather and CAMS files.
- `daily_update.yml`: runs every day at about 05:07 Dhaka time and saves about
  30 KB to the `data` branch. A manual test run on GitHub worked.
- Each forecast is saved with its model run time, so lead times are known.
- 17 tests pass.

**Decisions**
- Daily files go to a `data` branch: free, no new account (choice left to Claude).
- One run a day at 05:07 Dhaka, after the CAMS 12 UTC forecast is ready. So we
  archive the 12 UTC run only, not the 00 UTC run.

**Key results**
- Past weather forecasts with known lead times: temperature from 2021, but wind,
  rain, humidity and pressure only from early 2024. Overlap with the embassy
  PM2.5 is only about 14 months. Phase 5 must plan for this.
- Boundary-layer height is missing for half of 2024 (proposed test period).

**Not done / open questions**
- [ ] **No live PM2.5 observations yet.** Needs an OpenAQ key (register at
      explore.openaq.org/register, put it in `.env` and in GitHub Secrets).
      Live evaluation is not possible for days without observations.
- [ ] Copernicus ADS account for true past CAMS forecasts (paper).
- [ ] Check that the first *scheduled* run worked (Actions tab).

## 2026-12-21 — Phase 3: Cleaning

**Done**
- `src/openwindow/clean.py`: one function per rule, settings in
  `configs/cleaning.yaml`, a log of every step in `docs/cleaning_log.csv`.
- `docs/cleaning_report.md` (portfolio sample), `notebooks/02_cleaning.ipynb`,
  4 charts, chart style in `src/openwindow/plots.py`.
- 32 tests pass. New package: `pyarrow` (to save Parquet files).

**Key results**
- Clean table: 79,458 hours, 75,356 PM2.5 values. Only 222 values removed (0.3 %).
- **The clock labels were wrong for about 17,700 hours**: all of 2021 one hour
  late, and a new meaning from 2024-03-01. The "duplicates" were real hours.
- CAMS comparison hardly changes: bias −54.9 µg/m³, correlation 0.71.

**Corrections to Phase 1**
- 2018 was not a sensor "stuck for weeks": it was mostly off, with scattered
  readings of 985.
- The boundary-layer-height gap is one block, 1 January to 1 July 2024.

**Rules for Phase 5**
- `time` is the START of the hour: a value is only known one hour later.
- Never use `pm25_filled` as a model input or target (it looks ahead).
- `era5_*` columns are not forecasts: future values would be leakage.

**Open questions**
- [ ] The 2021 repair is less certain than the 2024 one (see the report).
- [ ] OpenAQ key and ADS account are still open. OpenAQ's past files are public
      without a key; not yet checked for active Dhaka stations.

## 2026-12-22 — Phase 4: Analysis (EDA)

**Done**
- `docs/eda_findings.md`, `notebooks/03_eda.ipynb` and 8 charts.
- `src/openwindow/eda.py` (analysis), `heat.py` (NWS heat index, checked against
  the official chart), settings and Eid dates in `configs/eda.yaml`.
- 48 tests pass.

**Decision**
- PM2.5 from 2024-01-01 on was NOT analysed: it is the planned test period.

**Key results** (PM2.5: March 2016 to December 2023)
- January median 189 µg/m³, July 27. 98 % of days above the WHO guideline.
- Winter afternoons are half as polluted as winter nights.
- Eid: about 37 % lower PM2.5 (13 of 14 Eids). Weekend: only about 3 %.
- Wind speed has the clearest weather link, in every season.
- About 440 hours of dangerous heat a year, April to October (ERA5, 2016-2025).
- Without the season, the correlation with "now" is 0.37 after 24 h and 0.15 after 72 h.

**For Phase 5**
- Weather forecasts are essential beyond 24 h, but past ones for wind and rain start in
  2024. This is the main decision to make first.
- Report skill by season.

**Open questions**
- [ ] OpenAQ key and ADS account are still open.
- [ ] Check that the first scheduled daily run worked (05:07 on 2026-12-22).

## 2026-12-22 — Phase 5: Forecasting (validation done, final test NOT run)

**Done**
- `features.py`, `weather_errors.py`, `models.py`, `evaluate.py`, `configs/model.yaml`.
- `docs/forecast_report.md`, `docs/results/*.csv`, `notebooks/04_models.ipynb`, 4 charts.
- 86 tests pass. Many check that no input uses the future.

**Decisions**
- Walk-forward validation on 2021, 2022, 2023. Final test: 2024-01-01 to 2025-03-24.
- Before 2024 we use simulated weather forecasts (past weather plus real forecast errors).
- LightGBM with its first settings: five settings differed by only 0.1 µg/m³.
- No LSTM: more complex, and no sign that it is needed.

**Key results** (validation, 24 h ahead, Aug 2022 to Dec 2023, mean absolute error in µg/m³)
- LightGBM 30.0, linear regression 31.8, same as now 36.5, corrected CAMS 37.8, CAMS 56.9.
- Weak point: hours above 225 µg/m³ are predicted about 100 too low.
- The 80 % range held 80 to 81 % in 2023.

**Goal (from Fardin):** a research paper with the results, and an app that real people can use.

**Open questions**
- [ ] OK to run the final test? It works only once.
- [ ] ADS account: true past CAMS forecasts would make the paper stronger.
- [ ] OpenAQ key: needed for live PM2.5 in the app.

## 2026-12-22 — Phase 5: Final test (run once, Phase 5 finished)

**Done**
- Final test on January 2024 to March 2025 with the frozen code of commit `6f81449`.
  `docs/results/test_opened.txt` records it, and the program refuses a second run.

**Key results** (mean absolute error in µg/m³)

| | 1 h | 24 h | 72 h |
|---|---|---|---|
| LightGBM | 17.5 | 32.2 | 34.5 |
| Linear regression | 18.7 | 35.0 | 38.9 |
| Same as now | 19.3 | 42.3 | 50.9 |
| CAMS corrected | 37.8 | 37.7 | 38.6 |
| CAMS | 59.2 | 58.9 | 58.6 |

- Better than every baseline and CAMS at every horizon. Close to the validation results.
- At 1 h the version without weather is just as good (17.3).
- Not better than corrected CAMS after the monsoon at 48 and 72 h (uncertain: one season).
- Peaks above 225 are still predicted about 100 too low.
- The 80 % range held 79 to 82 %.

**Rule from now on:** do not change the model to improve this score. A changed model needs new test data.

**Open questions**
- [ ] ADS account: true past CAMS forecasts for the paper.
- [ ] OpenAQ key: live PM2.5 for the app, and a check of the model on that monitor.

## 2026-12-22 — Phase 6: Advice engine

**Done**
- `advice.py`: AQI, NowCast, window answer, advice for 5 groups, extra warnings, best hours.
- `configs/advice.yaml`: all texts in English and Bangla. `docs/advice_sources.md`: sources and limits.
- 165 tests pass: every category boundary, both languages, best hours.

**Decisions**
- No mask advice (WHO: too little evidence for the public). Only 999 as emergency number.
- The window rule and the common risk scale for air and heat are our own, and we say so.

**Key results**
- Past days, 2021 to 2023: best hours start around 13:00 in January and 06:00 in July.
- January: 131 µg/m³ in the best hours, 187 over the whole day.

**Open questions**
- [ ] Fardin (and one or two other people) to check the Bangla texts.
- [ ] Phase 7 needs a forecast for EVERY hour up to 72. The tested model has only 1, 6, 24, 48 and 72 h.
- [ ] OpenAQ key: needed for the live values in the app.

## 2026-12-22 — Phase 7: Dashboard

**Done**
- Streamlit app in English and Bangla: Home, Forecast, History, About. Checked at phone and desktop size.
- `predict.py`: an hourly forecast for the next 3 days. The daily job now writes it to `latest/forecast.json` on the `data` branch, and the app reads it.
- Tests open every page in both languages, and check missing and old forecasts.

**Decisions**
- Without a live monitor the tested model cannot run. The app shows an estimate (CAMS + weather + calendar) and says so.
- Choices for the estimate were made on 2023 only. The test period was not used to score it.

**Key results**
- Estimate, average error in 2023: 32.2 µg/m³ (winter 48.1). Usual level for month and hour: 39.5. It was 16 too low on average.
- Real CAMS forecasts 1 to 3 days ahead may be a little worse than this check, because the CAMS archive keeps only the newest forecast.

**Open questions**
- [x] Online at https://openwindow-dhaka.streamlit.app (Fardin's account, Python 3.12). All pages checked in both languages. Tagged `v0.1`.
- [x] The two history tables (54 KB, processed data) may go on the `data` branch: Fardin said yes.
- [ ] OpenAQ key: live PM2.5, so the tested model can be used.
- [ ] The first scheduled daily run (05:07 on 22 Dec) had not started at 08:30.

## 2026-12-22 — Phase 8: Automation and live evaluation

**Done**
- New hourly job: reads the open low-cost sensors in Dhaka and saves the city median (`track.py observe`).
- Daily job: collect, forecast, keep every forecast, compare older ones with the measurements (`track.py score`). Backup start at 07:37.
- About page: a live check next to CAMS. It shows numbers after 7 days with measurements.

**Decisions**
- Live PM2.5 without a key: about 14 working sensors in Dhaka city (18 with Savar), run by Jahangirnagar University, on the AirGradient map.
- Sensor values get the US EPA correction. Faulty, old and indoor sensors are left out. At least 5 must work.
- Only the median is saved: no clear licence for the data was found.
- A forecast is scored only for hours after its data was collected, and only the first forecast of each day counts.

**Key results**
- First reading, 22 Dec 09:00: median 269 µg/m³. Our estimate for that hour: 215 (range 140 to 309). One hour proves nothing yet.

**Open questions**
- [x] Do the scheduled runs start by themselves? Yes. The first one came at 09:47 instead of 05:07: GitHub starts free jobs late.
- [ ] Does the hourly job start by itself, and how many hours does it miss?
- [ ] Look at the live check after 7 days.
- [ ] Ask the university department for permission and past data (important for the paper).
- [ ] The low-cost sensors were never compared with the embassy monitor, which stopped in March 2025.
- [ ] Optional Telegram message: not built. It needs Fardin's bot.

## 2026-12-22 — After Phase 8: live reading on the Home page

- Home now shows the measured PM2.5 (median of the Dhaka sensors, read at most every 15 minutes), and our estimate next to it.
- The window answer and the advice use the measurement. With fewer than 5 working sensors the page goes back to the estimate and says so.
- The best hours still come from the forecast, which may be too low when the measured air is worse.

## 2026-12-22 — Phase 9: Paper outline

**Done**
- `paper/outline.md`: question, related work, data, methods, results by horizon and season, limits, to-do list, venues.
- `src/openwindow/paper.py`: four figures (PNG and PDF) and two tables, made only from the saved results. The final test was not run again.

**Key results**
- "LightGBM for Dhaka" is not new. Our contribution is the CAMS comparison, the clock repair and the leakage experiment.
- Best venues: *Air Quality, Atmosphere & Health* (no fee by the subscription route) or *Environmental Data Science* (waiver possible). IDAA 2027 in Dhaka closes on 31 Dec 2026.

**Open questions**
- [ ] Copernicus ADS account: real past CAMS forecasts at 24, 48 and 72 h. Most important before submitting.
- [ ] Read the related papers in full. So far mostly abstracts.
- [ ] Supervisor, authors and venue.

## 2026-12-22 — After Phase 9: real past CAMS forecasts (plan)

- New `src/openwindow/cams.py`: downloads every CAMS run (July 2022 to March 2025) from the Copernicus Atmosphere Data Store.
- **Rule, fixed before seeing the data:** for a forecast made at time t, CAMS is the newest run at least 10 hours old at t (ECMWF guarantees each run after 10 hours), at the grid point nearest to Dhaka. The 28-day correction stays the same.
- Our model is not trained again and its test forecasts do not change. Only the two CAMS columns are scored again, on the hours where every method has a value. The result will be reported whatever it is, next to the old one.
- [x] Waiting for Fardin's Copernicus key (came on 2026-12-23).

## 2026-12-22 — Phase 10: Polish and release

**Done**
- New README: screenshots, results next to the baselines and CAMS, limits, credits, AI help.
- `CITATION.cff` and `docs/portfolio.md` (text for the data gig).
- Removed the only unused function (`nowcast`). The first date on the forecast chart is no longer cut.
- Release `v1.0`.

**Open questions**
- [ ] Copernicus key in `.env`: then download the real past CAMS forecasts and score them (`cams.py`).
- [ ] Permission from Jahangirnagar University for the sensor data.
- [ ] Bangla texts checked by a native speaker, health advice by a professional.
- [ ] Look at the live check after 7 days, and at how many hours the hourly job misses.

## 2026-12-22 — After the release: small repairs

**Done**
- **Problem found:** GitHub did not start the hourly job once in its first 7 hours. Now it has three chances every hour (one reading per hour is kept), and the daily job takes a reading too. The app now says "up to once an hour".
- **Bangla mistakes fixed:** "24 hours ahead" was written as "24 hours ago" on the About page. The indoor tip said "no mosquito coils", which the English text does not say.
- **App problem fixed:** corrected texts did not reach the live app until a restart. Now it reads the settings files again when they change.
- `docs/bangla_check.md`: 86 Bangla texts next to the English, to share with people who can check them.
- `paper/outline.md`: related work is now based on the full text of four papers. The other four are still abstracts only.

**Open questions**
- [ ] Does the hourly job start by itself now?
- [ ] Still waiting: Copernicus key, Jahangirnagar University, Bangla check, supervisor.

## 2026-12-23 — Real past CAMS forecasts: done

**Done**
- Fardin got the Copernicus key. All 33 months (July 2022 to March 2025) are saved: 2,010 runs, none missing, about 6 MB.
- CAMS was scored again with the rule fixed on 2026-12-22. Our model was not trained again; its forecasts are the same.
- A second, separate check of 400 random forecasts found no mistake: no run was used before it was 10 hours old.
- Paper figures and tables, forecast report, README and the About page now use the real CAMS forecasts. The old scores stay in the report.

**Key results** (final test, average error in µg/m³)

| | 1 h | 24 h | 72 h |
|---|---|---|---|
| Our model | 17.5 | 32.2 | 34.5 |
| CAMS corrected, real forecasts (first test) | 38.3 (37.8) | 40.5 (37.7) | 42.2 (38.6) |
| CAMS, real forecasts (first test) | 61.4 (59.2) | 63.2 (58.9) | 64.4 (58.6) |

- Against corrected CAMS: 20 % less error at 24 h (14 to 27 %), 18 % at 72 h (13 to 24 %). It was 15 % and 11 %.
- After the monsoon still not clearly better at 48 and 72 h.

**Open questions**
- [ ] Supervisor, authors and venue. Read the related papers in full.
- [ ] Jahangirnagar University, Bangla check, health professional.
- [ ] Live check after 7 days; how many hours the hourly job misses.

## 2026-12-23 — Paper: Data section started

- `paper/guide_data_section.md`: plan for six paragraphs, checked facts, one example. Fardin writes the text.
- Found while checking: Dhaka lies almost exactly between two CAMS grid points. We use the nearest (north). Added to the limits.
- [x] Paragraph 1 (the monitor and the record).

## 2026-12-23 — Paper: manuscript started

- Target: a journal, *Air Quality, Atmosphere & Health*. The Word file follows its author rules.
- `paper/draft/manuscript.docx`: title page, all headings, declarations, and portion 1 (Data, about 900 words, Fig. 1, Table 1). It is not in Git, because this repository is public and the paper is not published. **Keep a backup.**
- Written by the AI assistant at Fardin's request. The journal wants this stated in the Methods: a draft sentence is in Section 3.1.
- Source found for the instrument (BAM-1020): Razib et al. 2020.
- [ ] Fardin reads and corrects portion 1.
- [x] Portion 2 Methods.
- [x] Portion 3 Results.
- [x] Portion 4 Introduction.
- [x] Portion 5 Discussion and Conclusions.
- [x] Portion 6 Abstract.

## 2026-12-23 — Paper: Methods written, leakage experiment repeatable

- Methods in the Word file: about 1,300 words, 9 short parts, Table 2, two equations. Every setting was taken from the code.
- **Problem found:** the weather leakage experiment had no saved code and used only 2022. New `src/openwindow/leakage.py` repeats it on 2021 to 2023 for 24, 48 and 72 h. The final test period was not used.
- Average error at 24 h: observed weather in both 28.4 (not possible in practice), ours 29.7, no weather 30.8, trained on observed weather but used with forecasts 34.8. Same order as before.
- New small limit: the exact Eid date is not known days in advance.
- [ ] Fardin reads and corrects the Methods.

## 2026-12-23 — Paper: Results written

- Results in the Word file: about 950 words, Tables 3 to 6, Figures 2 to 4. Numbers were filled in by a script from the unrounded results, not typed.
- New finding to report honestly: corrected CAMS finds more "very unhealthy" hours (86 % against 79 %), but 25 % of its warnings are false (ours 14 %).
- Almost all of our low bias comes from the 1,215 hours above 225 µg/m³.
- [ ] Fardin reads and corrects the Results.

## 2026-12-23 — Paper: Introduction written

- Introduction in the Word file: about 710 words and 10 new references, now 22 in total.
- **Found late:** Seo et al. (2025) already make 72-hour PM2.5 forecasts for US embassies with a corrected NASA model. We cite it, and we do not claim to be the first.
- "We found no published test of CAMS against a Dhaka monitor" is marked yellow until a full search in Scopus or Google Scholar is done.
- Six papers are cited from their abstract only: Afrin, Tan, Seo, Castillo-Miranda, Akter and Sarwar. Hasan was read in part.
- [ ] Fardin reads these papers, then corrects the Introduction.

## 2026-12-23 — Paper: Discussion and Conclusions written

- Discussion (about 860 words, four parts) and Conclusions (about 180 words) in the Word file. The main text is now about 5,000 words.
- **Weak post-monsoon result checked:** in the validation seasons of 2022 and 2023 the model was better than corrected CAMS by 25 % (24 h), 19 % (48 h) and 16 % (72 h). So the weak result comes from one test season. These years were used to choose the model, so this is weaker evidence.
- **Peaks:** the error in hours above 225 µg/m³ grows from 36 µg/m³ at 1 h to 108 at 72 h. Uncertainty is a likely cause, not proven.
- One sentence for each of these two points was added to the Results (4.3 and 4.4).
- The final test was not run again. All numbers come from saved predictions and tables.
- [ ] Fardin reads and corrects the Discussion.

## 2026-12-23 — Paper: Abstract written, first full draft complete

- Abstract: 243 words (the journal allows 150 to 250). Every number in it is also in the Results.
- All six portions are now written. This is a draft, not a finished paper.
- [ ] Fill the yellow places: authors, department, e-mail, ORCID, acknowledgments, declarations.
- [ ] Confirm the sentence about AI use (Section 3.9) and correct it if it is not true.
- [ ] Search Scopus or Google Scholar for a CAMS test in Dhaka. Read the related papers in full.
- [ ] Check the layout in Word. Show the draft to a supervisor.
