# Can we forecast Dhaka's PM2.5?

**Status: finished.** All choices were made on the validation years (2021 to 2023). The final test
(January 2024 to March 2025) was then run **once**, on 2026-12-22, with the code of commit `6f81449`.
Full tables: [`results/`](results/). Charts: `notebooks/04_models.ipynb`.

## Short answer

**Yes.** On unseen data, our local model has a smaller average error than the simple guesses, linear
regression and the CAMS forecast at all five horizons. There are two limits: it **misses sudden
pollution peaks**, and in October and November it is **not clearly better than corrected CAMS** from
24 hours on.

## Final test: January 2024 to March 2025

![Final test: average error of every method](figures/05_test_error_by_method.png)

How much of the error the model removes, with 95 % intervals (weeks resampled):

| Compared with | 1 h | 6 h | 24 h | 48 h | 72 h |
|---|---|---|---|---|---|
| Same as now | 9 % (7–11) | 39 % (35–42) | 24 % (21–26) | 30 % (26–33) | 32 % (29–35) |
| Usual level for the month and hour | 53 % (51–56) | 21 % (17–25) | 14 % (10–19) | 9 % (5–14) | 8 % (5–12) |
| Linear regression | 6 % (5–7) | 9 % (7–12) | 8 % (4–12) | 9 % (5–13) | 11 % (6–17) |
| CAMS, corrected | 54 % (50–57) | 21 % (17–26) | 15 % (8–21) | 11 % (5–17) | 11 % (4–17) |
| CAMS, original | 70 % (67–73) | 50 % (45–54) | 45 % (40–50) | 42 % (36–47) | 41 % (35–47) |

- **By season:** compared with corrected CAMS, the model removes 13 to 17 % of the error in winter,
  pre-monsoon and monsoon at 24 to 72 hours. After the monsoon there is no clear winner: 2 % better at
  24 h, 8 % and 10 % *worse* at 48 and 72 h. These intervals are wide and include zero, and the test
  has only one such season (2024).
- **Range:** the 80 % range held 79 to 82 % of the hours. After the monsoon only 74 to 76 %.
- **Category:** the right AQI category was found 57 % of the time at 24 hours.
- **Peaks:** above 225 µg/m³, the 24-hour forecast was about 100 µg/m³ too low on average. It said
  "Hazardous" in 30 % of those hours, and at least "Very unhealthy" in 92 %.
- **Bias:** about 12 µg/m³ too low on average at 24 hours.
- **Weather forecasts**, now real ones, removed 3 to 7 % of the error from 6 hours on, and nothing at 1 hour.

![Final test: error removed, by season](figures/05_test_skill_by_season.png)

The results are close to the validation results below, so there is no sign that we tuned too much.

## Validation: 2021 to 2023

![Average error of every method](figures/04_error_by_method.png)

How much of the error the model removes, with 95 % intervals (weeks resampled):

| Compared with | 1 h | 6 h | 24 h | 48 h | 72 h |
|---|---|---|---|---|---|
| Same as now | 10 % (8–11) | 38 % (35–40) | 17 % (14–19) | 20 % (17–23) | 24 % (21–27) |
| Usual level for the month and hour | 55 % (53–57) | 26 % (24–29) | 19 % (16–21) | 11 % (8–14) | 11 % (7–14) |
| CAMS, corrected | 57 % (52–62) | 28 % (21–35) | 21 % (13–28) | 15 % (6–23) | 14 % (5–21) |

The chart and the CAMS row use August 2022 to December 2023, because our CAMS data starts
then. The other rows use all three years.

## How it works

- **Target:** hourly PM2.5 at the US Embassy, 1, 6, 24, 48 and 72 hours ahead.
- **Inputs:** past PM2.5 (last hours, means, same hour on earlier days), calendar (hour, time of
  year, weekday, Eid) and the weather forecast (wind, rain, temperature, humidity, pressure).
- **Model:** LightGBM, on the logarithm of PM2.5. It is trained three times per horizon: for the
  middle value (our forecast) and for the lower and upper end of the 80 % range.
- **Walk-forward validation:** train on all years before 2021, predict 2021. Then the same for 2022
  and 2023. The model never trains on the future.
- **Baselines:** same as now; same hour on the last day or week; usual level for the month and
  hour; linear regression; CAMS; and CAMS corrected with its own error over the last 28 days.
- **Tuning:** we tried five model settings. They differed by only 0.1 µg/m³, so we kept the first.

### The weather problem, and what we did

The model needs weather *forecasts*. Real past forecasts of wind and rain only start in January
2024. Using the observed weather instead would be a kind of cheating (leakage).

So for the years before 2024 we **simulate** forecasts. From a later period (April 2025 to December
2026, weather only) we learn the habits and errors of real forecasts, and add them to the
past weather. In an early check on 2022, 24 hours ahead:

| Weather used | Error (µg/m³) |
|---|---|
| Observed weather in training and use (cheating) | 26.3 |
| **Simulated forecasts in training and use (our choice)** | **28.1** |
| No weather | 28.6 |
| Observed weather in training, simulated forecasts in use | 31.5 |

The last row is a useful lesson: training on perfect weather gives a *worse* model than using no weather.
In the final test the model used real past forecasts. They start on 19 January 2024, so for the
first days of the test it had no weather input.

## Where it works and where it fails (validation)

![Error removed, by season](figures/04_skill_by_season.png)

- Better than both references in every season. Compared with corrected CAMS, the advantage is large in
  winter and small in the pre-monsoon at 48 and 72 hours (3 to 4 %).
- **Peaks are too low.** In the most polluted hours (above 225 µg/m³), the 24-hour forecast is about
  100 µg/m³ too low on average. It says "Hazardous" in only 26 % of them, but at least "Very
  unhealthy" in 86 %.
- **It is too low on average**, by about 15 µg/m³ at 24 hours. It predicts the middle value, and high
  peaks pull the average up.
- The right AQI category is found 55 % of the time at 24 hours.
- The weather forecast helps little: 0 to 6 % of the error.

![A forecast example](figures/04_example_january.png)

**For the app:** show the range, not only one number, and base warnings on the upper part of the
range on bad days.

## Can we trust the range? (validation)

Yes, on average. After a correction learned from 2021 and 2022, the 80 % range held 80 to 81 % of the
hours in 2023. It is a little too narrow after the monsoon and in winter (73 to 76 % at 48 and 72 h).

## What the model uses

![Share of each kind of input](figures/04_input_shares.png)

These are SHAP values: how much each input moves the forecast up or down. For the next hour, recent
PM2.5 is almost everything. After three days, past PM2.5, calendar and weather count about the same.
They describe the model, not the causes of pollution.

## Limits

- **One monitor.** It does not represent all of Dhaka.
- **CAMS is not tested at fixed lead times.** Our CAMS archive holds the newest forecast for each hour.
  This makes CAMS look *better* than a real 24 to 72-hour forecast, so the comparison is careful, not
  unfair to CAMS. True past forecasts need a free Copernicus account.
- **Before 2024 the weather forecasts are simulated.** The final test used real ones.
- **What we already saw of the test period:** Phase 1 compared CAMS with PM2.5 up to March 2025, and
  the cleaning rules were set on the full record. No model or setting was chosen with it.
- The embassy record ends in March 2025. The app needs another live PM2.5 source, and the model must be
  checked again on that monitor.

## Sources

U.S. Department of State / AirNow (PM2.5); Open-Meteo.com (CC BY 4.0); ECMWF ERA5; NOAA GFS;
CAMS / Copernicus. AQI categories: US EPA (2024).
