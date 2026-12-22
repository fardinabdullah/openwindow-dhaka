# CLAUDE.md — OpenWindow

Read this file at the start of every session. The step-by-step plan is in
`PLAN.md`, and progress so far is in `PROGRESS.md`.

## Project
OpenWindow is an environmental monitoring and forecasting system for Dhaka,
Bangladesh. It shows current conditions and forecasts for the next 1–3 days of:
- air quality (mainly PM2.5 and AQI),
- weather (temperature, humidity, rain, wind),
- heat stress (heat index / feels-like temperature),
and turns them into simple, practical health advice in English and Bangla.

Name: OpenWindow, as in "Should I open my window today?": the app answers
that question with air, heat and rain advice. A Bangla tagline can be used in the app.
In Phase 0, quickly check the name on GitHub, PyPI and app stores and tell me
if anything important already uses it.

It is three things at once:
1. A useful public tool for people in Dhaka: when is the air safe, when to go
   out or exercise, when children, older people, people with asthma and
   outdoor workers should take care.
2. A portfolio project for freelance "data cleaning, analysis and forecasting"
   work. The cleaning and analysis steps must be clear, honest and professional.
3. A possible research paper. Main question:
   "Can a local machine-learning model forecast Dhaka's PM2.5 better than the
   global CAMS forecast and simple baselines, and for which horizons and seasons?"

I only have the idea. No design, no code yet. Help me design it, build it, and
above all LEARN how it works.

## About me
- Final-year CSE student in Bangladesh. I have used Python, NumPy, Pandas,
  Matplotlib and scikit-learn in courses. An earlier course version of this
  idea used linear regression to predict weather.
- I have never built a full app, used APIs, done time-series forecasting,
  automated anything, or deployed anything. Teach me these.
- My English is improving, so use simple, clear English.

## How to teach me
- Before each new idea (APIs, time series, data leakage, lag features, gradient
  boosting, quantile regression, Streamlit, GitHub Actions, deployment), explain
  it in a few simple sentences with a small example.
- After each step: show what you built, explain what the code does and why, and
  tell me exactly how to run and check it myself.
- At the end of each phase: a short summary of what I learned and 2–3 quick
  questions to check my understanding.
- If I can do a small part myself, suggest it and help me if I get stuck.

## How we work (very important)
- Follow `PLAN.md` one phase at a time. Work ONLY on the current phase.
- At the end of each phase: tick its boxes in `PLAN.md`, add a short entry to
  `PROGRESS.md` (date, what was done, key results, open questions), commit,
  push, and STOP. Wait for my OK before starting the next phase.
- At the start of a new session: read `CLAUDE.md`, `PLAN.md` and `PROGRESS.md`,
  then tell me in 3–4 lines where we are and what comes next.
- Ask me before big decisions. Explain the options simply.
- Tell me honestly if a result looks too good (it may mean leakage) or if a
  data source looks unreliable.

## Compute setup
- Everything runs on my laptop CPU. No GPU or Colab is needed: the data is small
  and the models (gradient boosting) are fast on CPU.
- Raw and processed data live in `data/` (git-ignored), never in Git.
  Exception: the `data` branch holds the small files the app needs (daily
  forecasts, the model, and two history tables).
- Daily automation runs on GitHub Actions (free). API keys go in GitHub
  Secrets and a local `.env` file, never in code.

## Repository structure
```
openwindow/
├── .github/workflows/
│   ├── ci.yml               ruff + pytest on every push
│   └── daily_update.yml     scheduled data collection + forecast
├── app/                     Streamlit dashboard
├── configs/                 city, sources, horizons, model settings (YAML)
├── data/                    raw/, interim/, processed/  (git-ignored)
├── docs/                    data sources, cleaning report, figures/
├── notebooks/               01_explore_sources, 02_cleaning, 03_eda, 04_models
├── paper/                   outline and drafts
├── src/openwindow/           collect, clean, features, models, evaluate, advice
├── tests/
├── CLAUDE.md  PLAN.md  PROGRESS.md
├── README.md  LICENSE  CITATION.cff
├── pyproject.toml  requirements.txt  .env.example
└── .pre-commit-config.yaml  ruff, nbstripout
```
- Notebooks are thin: they call functions in `src/` and show results.
  Outputs are stripped before commit. Figures are saved as files.

## Non-negotiable rules
- Raw data is saved unchanged and never edited. Every cleaning step is a
  logged, repeatable function.
- All times in Asia/Dhaka. Be explicit about time zones when merging sources.
- No leakage: time-based splits only, never shuffle; features use only
  information available at prediction time (past values and real forecasts).
- The test period is used ONCE, at the end. All choices are made on validation.
- Always compare against simple baselines and the CAMS forecast.
- Health advice follows established guidance (US EPA AQI categories, WHO
  guidelines, standard heat index categories), not invented rules. Cite them.
- The app always shows: "Student project. Not an official warning service."
- Credit every data source and respect its terms of use.

## Code and Git style
- Python 3.10+, type hints, short functions with docstrings.
- Settings in YAML in `configs/`, never hard-coded.
- ruff for formatting and linting; pytest for tests; both run in CI.
- Small commits in Conventional Commits style (`feat: add PM2.5 collector`).
- One GitHub Issue per phase. Tag `v0.1` when the dashboard works with live
  data, `v1.0` when forecasts and evaluation are done.
