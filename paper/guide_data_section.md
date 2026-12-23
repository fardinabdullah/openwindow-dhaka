# Writing guide: the Data section

This is **not** paper text. It gives you the plan, the checked facts and one example. You write the sentences.
Target: 450 to 600 words, six short paragraphs and one table.

## What a Data section must do

A stranger must be able to answer three questions: *Where does the data come from? What was wrong with it?
What did you change?* Results and opinions do not belong here.

Three habits:
- **Past tense** for what you did ("We removed 222 values").
- **Every number has a unit and a period.** Not "PM2.5 was high" but "the median was 65 µg/m³ (2016 to 2025)".
- **Say what you do not know.** Reviewers trust that.

## The six paragraphs

### 1. The monitor and the record
- Hourly PM2.5, one monitor, US Embassy, Dhaka. Source: U.S. Department of State / AirNow, ten yearly files.
- 1 March 2016 to 24 March 2025. The public feed then stopped.
- After cleaning: 79,458 hours, 75,356 with a value; 4,102 missing (5.2 %).
- Mean 92.8, median 65, 5th to 95th percentile 15 to 251 µg/m³.
- **Look up and cite:** the instrument (our notes say BAM-1020) and the exact position of the monitor.

### 2. The clock errors (your most original paragraph)
- Clue: six time labels appeared twice, with *different* readings. So they were not copies.
- Four hours on US daylight-saving days had a wrong label. Bangladesh did not change its clocks then.
- All of 2021 was labelled one hour late: 8,352 hours.
- From 1 March 2024 the label means the *start* of the hour. Before, it meant the end: 9,321 hours.
- Check: the daily pollution cycle of each period against the other years. 2021: 0.70 h late before, 0.35 h early
  after. March to December 2024: 0.80 h early before, 0.15 h late after. Normal years differ by up to about 0.3 h.
- Be honest: very sure about 2024 and 2025, less sure about 2021.

### 3. The other cleaning steps
- 222 values set to missing (0.3 %): 197 marked invalid by the provider, 24 negative, 1 at the monitor's limit (985).
- Kept but flagged: 7 "suspect" values and 29 one-hour spikes.
- August to October 2018: the sensor failed. The gap was left empty.
- Gaps were **not** filled for the model.

### 4. Weather
See the example below.

### 5. CAMS
- Copernicus global forecast, 0.4° grid, runs at 00 and 12 UTC, hourly values 0 to 95 hours ahead.
- July 2022 to March 2025: 2,010 runs, none missing.
- Nearest grid point to the city centre: 24.0° N, 90.4° E.
- Be honest: this point is about 21 km north of the centre, and the next one (23.6° N) is about 23 km south.
  In January 2024 the southern point was about 7 % higher. One point is a rough picture of a city.
- Which run was used for which forecast belongs in *Methods*.

### 6. The three periods (Table 1 and Figure 1)

| Period | Dates | Hours | Missing | Mean PM2.5 (µg/m³) | Median |
|---|---|---|---|---|---|
| Training only | Mar 2016 to Dec 2020 | 42,407 | 7.1 % | 83.3 | 56 |
| Validation | Jan 2021 to Dec 2023 | 26,280 | 4.1 % | 99.7 | 73 |
| Final test | Jan 2024 to 24 Mar 2025 | 10,771 | 0.3 % | 111.1 | 81 |

- **Explain why the test mean is higher:** the test has two winters (January to March twice) in 15 months. This does
  not prove that the air became worse.

## Example: paragraph 4, weather

> Past weather came from the ERA5 reanalysis [11], downloaded through Open-Meteo at hourly resolution on a grid of
> about 25 km. We used temperature, relative humidity, surface pressure, precipitation, and wind speed and
> direction. Open-Meteo gives precipitation as the total of the previous hour, so we moved it to the hour in which it
> fell. A real forecast cannot use weather that has not happened yet. In the final test we therefore used archived
> weather forecasts from the NOAA GFS model. These are available for all variables only from January 2024; Section 4
> explains how we treated earlier years.

What each sentence does:
1. **Source** and resolution.
2. **What we took** from it.
3. **What we changed**, and why.
4. **The problem** a reader will think of.
5. **What we did** about it.
6. **The limit**, and where to read more.

Use this pattern for the other paragraphs. Write this one again in your own words too: the paper must be yours.

## Common mistakes

- "Data was cleaned to remove errors." → Which errors? How many values?
- "The accurate US Embassy monitor." → We never compared it with a second monitor. Just say "the monitor".
- "Dhaka's PM2.5" for one monitor → "PM2.5 at the US Embassy in Dhaka".
- The January median is 189 µg/m³ in the outline (2016 to 2023) but 192 for the whole record. Always name the period.

## Your first task

Write paragraph 1, four or five sentences, in simple English. It does not need to be perfect. Then paste it in the
chat for comments.
