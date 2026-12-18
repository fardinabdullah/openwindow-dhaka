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
