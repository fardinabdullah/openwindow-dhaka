# Cleaning report: nine years of hourly PM2.5 in Dhaka

**Data:** US Embassy Dhaka air monitor, March 2016 to March 2025, hourly PM2.5.
**Source:** U.S. Department of State / AirNow, 10 yearly CSV files.

## The result

| | Raw files | Cleaned table |
|---|---|---|
| Rows | 77,716, with 6 repeated labels and 3,184 absent hours | 79,458, exactly one per hour |
| PM2.5 values | 75,578 | 75,356 |
| Highest value | 985 (the monitor's limit) | 970 |
| Lowest value | −15 | 0 |
| Meaning of the time label | Changes during the record | Always the start of the hour, Dhaka time |

We removed only **222 values (0.3 %)**. The most important repair removed
nothing: **about 17,700 hours had a time label one hour out of step** with the rest.

![Daily mean PM2.5 before and after cleaning](figures/02_before_after.png)

## What we found and what we did

Every step is a tested function in `src/openwindow/clean.py`. The settings are in
`configs/cleaning.yaml`. This table comes from the log that each run writes,
[`cleaning_log.csv`](cleaning_log.csv).

| Step | Hours | Action |
|---|---|---|
| US daylight-saving label errors | 4 | Time corrected |
| 2021 labels one hour late | 8,352 | Time corrected |
| Label meaning changed on 2024-03-01 | 9,321 | Time corrected |
| Duplicate hours left after the clock repair | 0 | None needed |
| Empty rows at the two ends of the record | 1,442 | Cut |
| Hours absent from the files | 3,184 | Added as missing |
| Marked Invalid by the provider | 197 | Set to missing |
| At the monitor's limit (985) | 1 | Set to missing |
| Negative values | 24 | Set to missing |
| Stuck sensor (6 or more equal hours) | 0 | None found |
| Marked Suspect by the provider | 7 | Flagged, kept |
| One-hour spikes | 29 | Flagged, kept |
| Gaps of 1 to 3 hours | 524 | Filled in a separate column |

## The clock problem

Six labels appeared twice, but with **different readings**. The easy fix is to
delete one of each. That would have been wrong: both are real hours, and the
repeated label is a sign that the clock moved.

- **Four are on US daylight-saving days** (for example 2016-03-13). The 02:00 row
  was printed as 03:00. Bangladesh did not change its clocks on those days.
- **The whole 2021 file is one hour late.** It starts at 02:00 instead of 01:00,
  and ends one hour into 2022.
- **From 2024-03-01 the label means something else.** Before, "01:00" meant the
  hour that *ended* at 01:00. After, it means the hour that *starts* at 01:00.

**How we checked it.** Pollution follows the sun and the traffic, so its daily
rhythm cannot jump by an hour in one year. We measured how far each period is
out of step with the other years:

| Period | Before the repair | After |
|---|---|---|
| 2021 | 0.70 h late | 0.35 h early |
| March to December 2024 | 0.80 h early | 0.15 h late |
| January to March 2025 | 0.90 h early | 0.05 h late |

Normal years differ from each other by up to about 0.3 h. After the repair no
duplicates are left, although no row was deleted.

**How sure are we?** Very sure about 2024–2025. Less sure about 2021, where the
rhythm fits the repair better than no repair, but not perfectly. If it is wrong,
2021 times are off by one hour, which matters little for forecasts 24 to 72 hours
ahead.

![Daily cycle before and after the clock repair](figures/02_clock_repair.png)

## The 2018 sensor failure

From late July to October 2018 the monitor failed. It sent scattered readings of exactly
985 µg/m³, its maximum, and from 17 August to the end of October almost nothing
else. In the raw data the daily mean reaches 985. We set these readings to
missing and left the long gap empty. Inventing ten weeks of data would be dishonest.

![Hourly values around the 2018 failure](figures/02_sensor_failure_2018.png)

## Choices we made, and why

- **Stuck sensor: 6 equal hours, not 4.** Values are whole numbers, so short
  repeats happen by chance. Runs of 2, 3, 4 and 5 equal hours occur 2,425, 120,
  7 and 1 times: a smooth decline, as chance predicts.
- **Spikes are flagged, not deleted.** 29 single hours are far above the hours
  around them. A nearby fire could cause that, and we cannot prove an error.
- **"Suspect" values are kept.** All 7 are high (489 to 569) during polluted hours.
  Deleting them would make the air look cleaner than it was.
- **Negative values are set to missing.** The 24 left after the provider's own
  checks are small (−1 to −4), and they are measurement noise near zero.
- **Only gaps of up to 3 hours are filled**, in the separate column
  `pm25_filled` with the flag `is_filled`. The original column is never filled.

> **Warning for modelling:** filling uses the value *after* the gap, which is not
> known at prediction time. So `pm25_filled` is for charts and daily means only,
> never for model inputs or targets.

## What is still missing

4,102 of 79,458 hours (5.2 %) have no value. More than half of them are in 2018.

![Share of hours with a value, by month](figures/02_coverage.png)

- **August to October 2018:** the sensor failure. September and October are empty.
- **March to September 2021:** one hour is missing almost every night, just after
  midnight. It is probably an automatic daily check of the monitor.
- **May 2020, September 2021 and July 2022:** gaps of a week or more.

## Weather and CAMS data

Checked against physically possible ranges: **no value was out of range**. One
time correction was needed: Open-Meteo reports rain as the total of the *previous*
hour, so we moved it to the hour in which it fell.

Boundary-layer height is missing from 1 January to 1 July 2024.

## Limits of this work

- One monitor cannot represent all of Dhaka.
- We did not compare the values with a second monitor.
- OpenAQ keeps a copy of this record. It matches our time labels in 2017–2019,
  but it has one-hour shifts of its own in later years, so it could not settle
  the question for 2021 and 2024.

## Run it again

```bash
python -m openwindow.collect history
python -m openwindow.clean
```

This writes `data/interim/pm25_hourly.parquet` and `data/processed/dhaka_hourly.parquet`.
The charts come from `notebooks/02_cleaning.ipynb`.

*Student project, built with AI assistance. Data credits: U.S. Department of
State / AirNow; Open-Meteo.com (CC BY 4.0); ECMWF ERA5; Copernicus Atmosphere
Monitoring Service.*
