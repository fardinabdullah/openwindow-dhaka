# OpenWindow Dhaka — Design (Phase 0)

> "Should I open my window today?" — air, heat and rain advice for Dhaka.
> Bangla tagline (draft): **"আজ কি জানালা খুলবেন?"** ("Will you open the window today?")

This document is the plan for *what* we build. It will change as we learn.

---

## 1. Who uses it?

| User | What they want | What we give them |
|------|----------------|-------------------|
| Parent in Dhaka | "Can my child play outside after school?" | Colour + one sentence + best hours |
| Person with asthma / heart disease, older person | "Is today risky for me?" | Group-specific advice |
| Outdoor worker (rickshaw puller, construction) | "When is heat dangerous?" | Heat-index warning + safer hours |
| Runner / anyone exercising | "When should I go for a run?" | Best hours in the next 24 h |
| Client looking at my portfolio | "Can this student clean and model data?" | Cleaning report, accuracy page, code |
| Researcher / reviewer | "Is the model better than CAMS?" | Accuracy by horizon and season |

Most public users will open it **on a phone**, once a day, for **10 seconds**.
So the Home page must answer the question at the top, with no scrolling.

---

## 2. Pages (sketches)

### Home — "the answer"
```
┌──────────────────────────────────────┐
│ OpenWindow · Dhaka        [EN | বাং] │
│ Updated 07:00 · Student project.     │
│ Not an official warning service.     │
├──────────────────────────────────────┤
│  ███  AQI 168  UNHEALTHY  ███  (red) │
│  PM2.5 89 µg/m³ · WHO 24h guide: 15  │
│                                      │
│  🌡 31°C   feels like 38°C (Caution) │
│  🌧 Rain chance 20%   💨 Wind 6 km/h │
├──────────────────────────────────────┤
│  🪟 Window: keep closed until 14:00  │
│  ✅ Best hours outside: 14:00–17:00  │
├──────────────────────────────────────┤
│  Advice                              │
│  • Everyone: limit long outdoor work │
│  • Children/older: stay indoors AM   │
│  • Asthma/heart: keep medicine ready │
│  • Outdoor workers: rest + water     │
└──────────────────────────────────────┘
```

### Forecast — "the next 3 days"
```
┌──────────────────────────────────────┐
│ PM2.5 next 72 h                      │
│  ▁▂▅▇█▆▄▂▂▃▅▇  ── our model          │
│  ░░░░░░░░░░░░  shaded = 80% range    │
│  - - - - - - -  CAMS (for compare)   │
│  coloured bands = AQI categories     │
├──────────────────────────────────────┤
│ Heat index next 72 h (same style)    │
├──────────────────────────────────────┤
│  Day    AQI(max)  Feels-like  Rain   │
│  Today  Unhealthy  38°C       20%    │
│  Sat    USG        36°C       60%    │
│  Sun    Moderate   34°C       80%    │
├──────────────────────────────────────┤
│ Best hours: hourly strip, green/red  │
└──────────────────────────────────────┘
```

### History — "what usually happens"
```
┌──────────────────────────────────────┐
│ Date range [2019-01 → today]         │
│ Line chart PM2.5 (daily mean)        │
│ Heatmap: month × hour of day         │
│ Bar: % of days in each AQI category  │
│      per month (winter vs monsoon)   │
└──────────────────────────────────────┘
```

### About — "can I trust it?"
```
┌──────────────────────────────────────┐
│ How it works (the diagram below)     │
│ Accuracy: our model vs CAMS vs       │
│   persistence, last 30 days, live    │
│ Data sources + credits + licences    │
│ Advice sources (EPA, WHO, NWS)       │
│ Limitations + disclaimer             │
└──────────────────────────────────────┘
```

---

## 3. Data we need

| Need | Likely source (checked in Phase 1) | Used for |
|------|------------------------------------|----------|
| Hourly PM2.5, past years | OpenAQ (US Embassy Dhaka monitor), maybe BD DoE | Training target, history page |
| Hourly weather, past years | Open-Meteo archive (NASA POWER backup) | Features, heat index history |
| Weather forecast, next 3 days | Open-Meteo forecast API | Features + shown to users |
| CAMS PM2.5 forecast | Open-Meteo air-quality API | Baseline to beat + feature |
| Holidays (Eid, Hartal…) | Python `holidays` package + manual list | Features |

Risk to check early: past CAMS *forecasts* may not be downloadable. If not,
we save them every day from Phase 2 so we can compare fairly later.

---

## 4. How the parts connect

```mermaid
flowchart LR
    subgraph Sources
        A[OpenAQ<br/>PM2.5 observed]
        B[Open-Meteo<br/>weather history + forecast]
        C[CAMS via Open-Meteo<br/>PM2.5 forecast]
    end

    subgraph Daily job ["GitHub Actions · every day"]
        D[collect<br/>save raw, unchanged]
        E[clean<br/>logged rules]
        F[features<br/>lags, time, weather forecast]
        G[model<br/>LightGBM + quantiles]
        H[advice<br/>EPA / WHO / heat index]
        I[evaluate<br/>vs CAMS + baselines]
    end

    A --> D
    B --> D
    C --> D
    D -->|data/raw| E -->|data/interim| F -->|data/processed| G --> H
    G --> I
    H --> J[(latest forecast<br/>small JSON / Parquet)]
    I --> J
    J --> K[Streamlit app<br/>Home · Forecast · History · About]
    K --> L((People in Dhaka))
```

Each box is one module in `src/openwindow/` (`collect.py`, `clean.py`,
`features.py`, `models.py`, `advice.py`, `evaluate.py`). The app only **reads**
the small file the daily job writes, so it loads fast and never calls APIs
directly.

---

## 5. Decisions

| # | Question | Choice | Why |
|---|----------|--------|-----|
| 1 | Name | **OpenWindow Dhaka** (repo `openwindow-dhaka`, Python package `openwindow`) | Other small apps already use "OpenWindow" for the same idea; adding the city avoids a clash and helps search |
| 2 | One value for Dhaka or a map of stations? | **One value** (main long-record monitor, likely US Embassy) | Simpler and honest; best for forecasting and the paper. A map can come later |
| 3 | Dashboard tool | Streamlit | In the plan; Python only; free hosting |
| 4 | Python version | 3.12 | Stable for LightGBM, Streamlit and Streamlit Cloud; CLAUDE.md asks for 3.10+ |
| 5 | Repo visibility | Public from the first commit | Portfolio; no data or keys are ever in Git |
