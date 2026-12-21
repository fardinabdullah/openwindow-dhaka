# PLAN.md — Step-by-step plan

Work on one phase at a time. Tick boxes as they are done. At the end of each
phase: update `PROGRESS.md`, commit, push, and stop until I say OK.

---

## Phase 0 — Design and setup
- [x] Help me design the app before coding: who uses it, what they see, which
      pages, what data we need, and how the parts connect
      (collect → clean → features → model → advice → dashboard).
      Draw a simple architecture diagram (Mermaid) and a sketch of each page.
      Explain your suggestions and let me choose.
- [x] Check the name "OpenWindow" on GitHub, PyPI and app stores, and tell me
      if anything important already uses it.
- [x] Create the structure from `CLAUDE.md`, virtual environment,
      `pyproject.toml`, pinned `requirements.txt`, `.gitignore`, MIT `LICENSE`,
      `.env.example`, empty `PROGRESS.md`.
- [x] pre-commit (ruff, nbstripout), a first tiny test, GitHub Actions CI.
- [x] Teach me the Git workflow. Create the public GitHub repo, first commit,
      push, and one GitHub Issue per phase.

## Phase 1 — Explore data sources
- [x] Research current free sources and their access, limits, keys and terms:
      - Air quality: hourly PM2.5 for Dhaka (e.g. OpenAQ, which includes the
        US Embassy Dhaka monitor; Bangladesh DoE stations if accessible).
      - Weather history and forecasts: Open-Meteo (archive + forecast API),
        NASA POWER as a backup.
      - Air-quality forecasts: CAMS (e.g. through the Open-Meteo air-quality API).
- [x] `notebooks/01_explore_sources.ipynb`: small test downloads, plots,
      coverage (which years, how many missing hours).
- [x] `docs/data_sources.md`: a table of sources, variables, time range,
      resolution, licence, and their problems. Recommend which to use.
- [x] Check whether PAST CAMS forecasts are available. If not, we must start
      saving them every day from now (Phase 2), so we can compare later.

## Phase 2 — Data collection and daily collector
- [x] `src/openwindow/collect.py`: download several years of hourly history
      and save raw files unchanged in `data/raw/` with the download date.
- [ ] Daily collector: fetch the latest observations and today's forecasts
      (weather and CAMS) and archive them. This archive becomes our own
      forecast history for the paper.
      *(Forecasts: done and running daily. Observations: waiting for an
      OpenAQ key, see `PROGRESS.md`.)*
- [x] GitHub Actions `daily_update.yml` runs the collector on a schedule and
      stores the small daily files (e.g. a data branch or a Hugging Face
      dataset). Explain the options and let me choose.
- [x] Tests for parsing and time-zone handling.

## Phase 3 — Cleaning (the showcase part)
- [x] Handle missing hours, gaps, duplicates, impossible values (e.g.
      negative PM2.5), stuck sensors (same value for many hours), outliers,
      and time-zone mismatches. Every rule is a function with a test.
- [x] Log every step with counts (e.g. "removed 312 negative values").
- [x] Gap filling only for short gaps, clearly flagged; long gaps stay missing.
- [x] `notebooks/02_cleaning.ipynb` and `docs/cleaning_report.md` with
      before/after charts. This report is my Fiverr portfolio sample.

## Phase 4 — Analysis (EDA)
- [x] Daily, weekly and seasonal PM2.5 patterns (winter dry-season peak,
      monsoon drop), weekday vs weekend, Eid and holiday effects.
- [x] Effects of wind speed and direction, rain, humidity, temperature and
      boundary-layer height on PM2.5.
- [x] Heat index patterns: how many dangerous-heat hours per month.
- [x] `notebooks/03_eda.ipynb` with clear figures and short plain-English findings.

## Phase 5 — Forecasting
- [x] Targets: PM2.5 (and AQI category) for the next 1, 6, 24, 48 and 72 hours.
- [x] Baselines: persistence, seasonal naive (same hour yesterday / last week),
      linear regression, and the CAMS forecast itself.
- [x] Main model: gradient boosting (LightGBM or XGBoost). Optional small
      LSTM only if it clearly helps.
- [x] Features: past PM2.5 lags and rolling means, time of day, day of week,
      season, holidays, and weather FORECASTS (not observed future weather).
- [ ] (validation done, final test waiting for OK) Time-based train / validation / test split and rolling-origin
      (walk-forward) validation. Test period used once.
- [x] Prediction intervals with quantile regression, so users see uncertainty.
- [x] Metrics: MAE, RMSE, skill score vs persistence and vs CAMS,
      AQI-category accuracy, performance on high-pollution days.
      Results by horizon and by season. Show where the model fails.
- [x] Explain the model with feature importance / SHAP.
- [x] Weather (temperature, rain, wind) is NOT forecast by our own model:
      we show professional forecasts, and only compute heat index from them.
      Explain why in the README.

## Phase 6 — Advice engine
- [ ] `src/openwindow/advice.py`: turn AQI, heat index and rain into simple
      advice for groups: everyone, children, older people, people with asthma
      or heart disease, outdoor workers.
- [ ] "Best hours to go outside today" from the hourly forecast.
- [ ] Based on US EPA AQI categories, WHO guidance and standard heat index
      categories, cited in `docs/advice_sources.md`.
- [ ] Every message in English and Bangla. Tests for the category boundaries.

## Phase 7 — Dashboard
- [ ] Streamlit app:
      - Home: current AQI with colour, temperature, feels-like, rain chance,
        and today's advice.
      - Forecast: hourly and 3-day charts with uncertainty bands, best hours.
      - History: explorer with date filters and seasonal patterns.
      - About: how it works, data sources, accuracy, disclaimer.
- [ ] English / Bangla toggle. Mobile-friendly. Fast to load.
- [ ] The app reads the latest forecast produced by the daily job.
- [ ] Deploy free (Streamlit Community Cloud); teach me each step. Tag `v0.1`.

## Phase 8 — Automation and live evaluation
- [ ] The daily job: collect → clean → forecast → save → the app updates.
- [ ] Track our forecast accuracy on new real data, next to CAMS, and show
      it on the About page.
- [ ] Optional: a daily Telegram message with the forecast and advice.

## Phase 9 — Paper
- [ ] `paper/outline.md`: research question, data, cleaning, methods,
      baselines (including CAMS), results by horizon and season, limitations.
- [ ] Final figures and tables (PNG + PDF) in one consistent style.
- [ ] Suggest suitable venues (conferences and journals) and their requirements.

## Phase 10 — Polish and release
- [ ] README: one-line summary, badges (live app, CI, licence), screenshots /
      GIF, what it does for people, results vs baselines and CAMS, how to run,
      data sources and credits, limitations, note that it was built with AI
      assistance.
- [ ] `CITATION.cff`, remove unused code, CI green.
- [ ] Short portfolio text for my Fiverr/Upwork data gig, using the
      cleaning report and dashboard.
- [ ] Tag `v1.0` and create a GitHub Release.
