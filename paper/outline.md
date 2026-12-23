# Paper outline

**Status:** plan with real numbers, not a finished text. Every number comes from the saved tables in
[`docs/results/`](../docs/results/). The final test was run once (2026-12-22) and is not run again.
On 2026-12-23 only the CAMS rows were scored again, with real past forecasts and a rule fixed in advance.

**Working title:** *Can a small local model beat the global CAMS forecast? Hourly PM2.5 forecasts for
Dhaka, 1 to 72 hours ahead*

## The paper in five sentences

1. Dhaka has very polluted air, but few forecasts for it have been checked against simple guesses or
   against the free global forecast (CAMS).
2. We repaired nine years of hourly PM2.5 from the US Embassy monitor and trained a small LightGBM
   model for 1, 6, 24, 48 and 72 hours ahead.
3. On 15 unseen months it has a lower mean absolute error (MAE) than persistence, climatology, linear
   regression, raw CAMS and corrected CAMS at every horizon.
4. Against corrected CAMS it removes 20 % of the error at 24 h (95 % interval 14 to 27 %) and 18 % at
   72 h (13 to 24 %).
5. It has two clear weaknesses: extreme peaks are far too low, and after the monsoon it is not clearly
   better than corrected CAMS at 48 and 72 h.

## 1. Introduction

- Why it matters: January median 189 µg/m³, July 27; 98 % of days are above the WHO 24-hour guideline.
- **Question:** can a local machine-learning model forecast Dhaka's PM2.5 better than CAMS and simple
  baselines, and for which horizons and seasons?
- **What we add** (say this carefully, see section 2):
  1. a comparison with CAMS, both raw and corrected, by horizon and season;
  2. a repair of hidden clock errors in a public record that others also use (about 17,700 hours);
  3. a small experiment on weather leakage: what happens if a study trains on observed weather;
  4. open code, one single final test, and a public app.

## 2. Related work

Read on 2026-12-22 with an AI assistant: [1], [3], [6] and [8] from the full text; [2], [4], [5] and [7]
**only from the abstract** ([2] and [7]: the journal site blocked us). Read them yourself before citing them.

| Work | What it does | How it was tested | Difference from ours |
|---|---|---|---|
| Shahriar et al. 2021 [1] | Daily PM2.5 in Dhaka, Narayanganj, Gazipur, 2013 to 2019; CatBoost, ARIMA hybrids | 80/20 split, not stated if in time order. No persistence, climatology or CAMS. CatBoost uses weather and gases **of the same day** | An estimate for the same day, not a forecast in real use |
| Afrin et al. 2021 [2] | Daily particle model for Dhaka from weather and the day before | Fitted on 2002 to 2004, checked on 2013 to 2017 | Abstract only |
| Nobin 2026 [3] | Graph neural network, 12 cities, daily means, 1 to 3 days ahead | In time order; against persistence, climatology, random forest, XGBoost and others | **Closest published work.** Daily, not hourly; no CAMS, no weather forecast as input |
| Olia et al. 2026 [4] | SARIMA, XGBoost, random forest, LSTM; Dhaka and Rajshahi | Check in the full text | Abstract only |
| Sarwar et al. 2023 [5] | The same embassy record, with the CMAQ model | Not a machine-learning forecast | Explains the pollution. Abstract only |
| Wu et al. 2020 [6] | Corrects CAMS PM2.5 with a random forest, 3 to 120 h ahead; China and USA | **Random** 80/20 split; only raw CAMS as baseline | We split by time and add simple baselines |
| Tan et al. 2023 [7] | Tests CAMS PM2.5 forecasts in Malaysia, 2018 to 2020 | R² 0.36 against hourly monitors | Test of CAMS, other region. Abstract only |
| Garcia Crespi et al. 2026 [8] (preprint) | Daily **PM10** in one Spanish city, 1 to 7 days ahead | XGBoost beats persistence with one fixed split, but at 1 day loses to it with a rolling test | Supports several test years and a persistence baseline |
| Hasan et al. 2026 [14] | Neural networks on the same embassy record; predict the AQI from NowCast and hourly PM2.5 | 80/20 split; only against other neural networks | We found no forecast horizon in the text and no simple baseline. Partly read |
| **Seo et al. 2025** [15] | Corrects a NASA global model with data from more than 60 US embassies and consulates, up to 72 h | RMSE and AQI accuracy | **Must read:** check if Dhaka is reported separately. Abstract only |
| Castillo-Miranda et al. 2025 [16] | CAMS against persistence, Puebla valley, Mexico | Persistence was better in general | Shows why simple baselines matter. Abstract only |

**The gap these papers leave:** daily values, or no simple baselines, or random splits, or weather that is not
known in advance. None of the four we read in full tests CAMS in Bangladesh.

**Honest note on novelty.** We found student projects on GitHub that are close to ours, for example
[dhaka-pm25-forecaster](https://github.com/4-22/dhaka-pm25-forecaster): LightGBM, 24 and 48 h, another
Dhaka monitor, a similar error (32.7 at 24 h). So "LightGBM for Dhaka" is **not** new. We found no
published test of CAMS against a Dhaka monitor in three searches (the last on 2026-12-23, web and OpenAlex; two
OpenAlex queries failed), but none was a full literature search. Several more student projects forecast PM2.5 in Dhaka, some up to 72 h. Never write "the first study"
without a proper search in Scopus or Google Scholar.

## 3. Data (Table 1)

| Data | Use | Source |
|---|---|---|
| Hourly PM2.5, Mar 2016 to Mar 2025 | Target and past values | U.S. Department of State / AirNow |
| ERA5 weather | Past weather | ECMWF, through Open-Meteo |
| Archived weather forecasts (from 2024) | Input in the final test | Weather models, through Open-Meteo |
| CAMS global PM2.5, every run at 00 and 12 UTC, 0 to 95 h ahead (from Jul 2022) | Reference forecast | Copernicus Atmosphere Data Store |

**Cleaning.** 79,458 hours, 5.2 % missing. Only 222 values removed (0.3 %). Two clock errors repaired:
all of 2021 one hour late, and a new label meaning from 1 March 2024. Sensor failure in Aug to Oct 2018.
Details: [`cleaning_report.md`](../docs/cleaning_report.md). Writing guide:
[`guide_data_section.md`](guide_data_section.md).

## 4. Methods

- **Split (Figure 1):** walk-forward validation on 2021, 2022, 2023; one final test, Jan 2024 to Mar 2025.
- **Model:** one LightGBM model per horizon on log PM2.5, for the 10 %, 50 % and 90 % quantiles. The
  range is corrected with earlier errors (conformal method).
- **Inputs:** past PM2.5, calendar (with Eid), weather forecast.
- **Baselines:** persistence; same hour on the last day and week; climatology (month and hour); linear
  regression; raw CAMS; CAMS corrected with its own error over the last 28 days.
- **CAMS as it was really known:** for a forecast made at time t we take the newest run at least 10 hours old
  (ECMWF guarantees each run after 10 hours), at the grid point nearest to Dhaka. So the run is 10 to 21 hours
  old. We fixed this rule before downloading the data.
- **Weather without leakage:** real past forecasts of wind and rain start in January 2024. For earlier
  years we add real forecast errors to ERA5 weather.
- **Scores:** MAE (main), RMSE, bias, right AQI category, share of hours inside the 80 % range. 95 %
  intervals come from resampling whole weeks, because neighbouring hours are not independent.

## 5. Results

**5.1 By horizon** (Figure 2, Figure 3, [Table 2](tables/table2_test_scores.md)). MAE in µg/m³:

| | 1 h | 24 h | 72 h |
|---|---|---|---|
| Persistence | 19.3 | 42.3 | 50.9 |
| Climatology | 37.6 | 37.6 | 37.6 |
| CAMS, raw | 61.4 | 63.2 | 64.4 |
| CAMS, corrected | 38.3 | 40.5 | 42.2 |
| **LightGBM (ours)** | **17.5** | **32.2** | **34.5** |

At 1 h the model without weather is slightly better (17.3). Say so. Corrected CAMS is worse than
climatology on MAE at every horizon: this is a result by itself.

**The CAMS archive matters.** Our first score used an archive that keeps only the newest forecast for each hour.
It gave corrected CAMS 37.7 at 24 h and 38.6 at 72 h, and our advantage was 15 % and 11 %. With real lead times
it is 20 % and 18 %. Report both. A study that uses such an archive can make CAMS look better than it is.

**5.2 By season** (Figure 4, [Table 3](tables/table3_test_by_season.md)). 16 to 24 % better than corrected
CAMS in winter, pre-monsoon and monsoon at 24 to 72 h. After the monsoon: 10 % at 24 h (2 to 17 %), 10 % at
48 h (−4 to 22 %) and 11 % at 72 h (−2 to 27 %). The last two include zero, and the test has only one such season.
In validation (2022 and 2023) the same season gave 25 %, 19 % and 16 %, all intervals above zero.

**5.3 Range, categories, peaks.** The 80 % range held 79 to 82 % of the hours (74 to 76 % after the
monsoon). Right AQI category at 24 h: 57 %. Above 225 µg/m³ the 24 h forecast is about 100 too low.
Corrected CAMS finds more of the hours above 125.4 µg/m³ (86 % against 79 %), but with more false warnings (25 % against
14 %). Say so.

**5.4 Leakage experiment** (validation years 2021 to 2023, `python -m openwindow.leakage`), MAE:

| Weather used | 24 h | 48 h | 72 h |
|---|---|---|---|
| Observed, in training and use (leakage) | 28.4 | 30.1 | 30.8 |
| Simulated forecasts in both (ours) | 29.7 | 32.4 | 32.8 |
| No weather | 30.8 | 33.5 | 34.8 |
| Observed in training, forecasts in use | 34.8 | 38.3 | 40.0 |

A study that uses observed weather looks better on paper, but its model would be worse in real use.

## 6. Limitations

1. One monitor. It is not all of Dhaka.
2. The CAMS rows were scored a second time after the final test. The rule was fixed first and our model did not
   change, but the paper must say so. CAMS is one grid point (about 45 km), compared with one monitor. The point is
   about 21 km north of the city centre; the next one is about 23 km south and was 7 % higher in January 2024.
3. Weather forecasts before 2024 are simulated.
4. We saw the test period in data exploration and cleaning. No model choice used it.
5. The test has only one post-monsoon season.
6. The model is about 12 µg/m³ too low on average at 24 h and misses peaks, which matter most for health.
7. AQI categories are made for 24-hour means. We apply them to single hours.
8. The dates of Eid are set by the moon and can move by one day. We used the actual dates as an input.
9. The record ended in March 2025. The app uses another model, without live PM2.5, so the test results
   do **not** describe the app.

## 7. Conclusion

Yes for average error at all five horizons; not shown against corrected CAMS for the post-monsoon season at 48 and 72 h; no for peaks.

## Before we submit

- [x] **Real past CAMS forecasts** at 24, 48 and 72 h (done 2026-12-23). The model stayed frozen; only the CAMS
      rows were scored again.
- [ ] Read references 1 to 8 yourself, in full, and do a proper literature search.
- [ ] Show this outline to a supervisor. Agree on the authors and the venue.
- [ ] Do not use the university sensor data in the paper without permission.
- [ ] Write the text yourself. State the AI help openly: this project was built with an AI assistant
      (Claude). Check the AI rules of the venue. An AI cannot be an author.
- [ ] For double-blind review: remove names, the repository link and the app link from the first version.

## Where to submit

Checked on the official pages on 2026-12-22. Dates and fees change, so check again.

| Venue | Fits? | Requirements |
|---|---|---|
| [**Air Quality, Atmosphere & Health**](https://link.springer.com/journal/11869/how-to-publish-with-us) (Springer) | **Best fit by topic** | Hybrid: no fee by the subscription route; open access costs $3,690. No deadline |
| [**Environmental Data Science**](https://www.cambridge.org/core/journals/environmental-data-science/information/author-instructions/preparing-your-materials) (Cambridge) | Very good: "application paper", values open code and data | Open access, [$3,655](https://www.cambridge.org/core/journals/environmental-data-science/information/author-instructions/fees-and-pricing), but a waiver can be requested. Abstract up to 250 words, impact statement of 120 words. No deadline |
| [Aerosol and Air Quality Research](https://aaqr.org/) | Good: published [2] and [7] | Fees and rules **not checked** (the site blocked us) |
| [**IDAA 2027**](https://idaa.diu.edu.bd/author/submission), Dhaka, 11 to 12 June 2027 | Good for a first paper; topics include machine learning and data analysis | **Deadline 31 Dec 2026.** 4 to 6 pages, IEEE format, double-blind, similarity at most 20 %. Local student author: [BDT 9,000](https://idaa.diu.edu.bd/author/registration) (7,500 for IEEE members). IEEE approval was still pending |
| [ICDRET 2027](https://icdret.uiu.ac.bd/), Dhaka, 26 to 28 June 2027 | Weak: renewable energy | Deadline 1 Mar 2027, up to 6 pages, IEEE format |
| [ICEEICT 2027](https://iceeict.mist.ac.bd/), Dhaka | Closed | Deadline was 10 Nov 2026 |

**Chosen on 2026-12-23 (a supervisor may change it):** a journal, *Air Quality, Atmosphere & Health*. Its
[rules](https://link.springer.com/journal/11869/submission-guidelines): Word file, abstract of 150 to 250 words, 4 to 6 keywords, citations by name and
year, at most three heading levels, "Statements and Declarations" after the references. Use of an AI model must be
described in the Methods; only AI copy editing of human-written text is exempt. Second choice: *Environmental Data Science*.
IDAA is possible, but about a week is short for a first paper. The same paper cannot be sent to two places at once.

## Figures and tables

Make them again with `python -m openwindow.paper`. PNG (300 dpi) and PDF are in [`figures/`](figures/).

1. `fig1_data_split`: the record and the three periods
2. `fig2_test_error`: error of each method by horizon
3. `fig3_skill_intervals`: error removed, with 95 % intervals
4. `fig4_skill_by_season`: error removed against corrected CAMS, by season

## References

0. Razib, Nayeem, Hossain, Majumder (2020). *Bangladesh J. Sci. Ind. Res.* 55(2), 89–98. Names the instrument (BAM-1020, embassy roof). https://doi.org/10.3329/bjsir.v55i2.47629

1. Shahriar et al. (2021). *Atmosphere* 12(1), 100. https://doi.org/10.3390/atmos12010100
2. Afrin, Islam, Ahmed (2021). *Aerosol and Air Quality Research* 21(4), 200371. https://doi.org/10.4209/aaqr.2020.07.0371
3. Nobin (2026). *PLOS One* 21(10), e0351928. https://doi.org/10.1371/journal.pone.0351928
4. Olia et al. (2026). In *Sustainability Solutions*, 425–454. https://doi.org/10.1007/978-3-032-11300-9_19
5. Sarwar et al. (2023). *Atmospheric Environment* 296, 119587. https://doi.org/10.1016/j.atmosenv.2023.119587
6. Wu, Li, Bai (2020). *Remote Sensing* 12(22), 3813. https://doi.org/10.3390/rs12223813
7. Tan, Latif, Ashfold (2023). *Aerosol and Air Quality Research* 23(9), 220444. https://doi.org/10.4209/aaqr.220444
8. Garcia Crespi, Yubero Funes, Alfosea Simon (2026). Preprint. https://arxiv.org/abs/2603.20315
9. Kapoor, Narayanan (2023). Leakage and the reproducibility crisis. *Patterns* 4. https://doi.org/10.1016/j.patter.2023.100804
10. Peuch et al. (2022). CAMS. *Bull. Amer. Meteor. Soc.* 103(12), E2650–E2668. https://doi.org/10.1175/BAMS-D-21-0314.1
11. Hersbach et al. (2020). ERA5. *Q. J. R. Meteorol. Soc.* 146(730), 1999–2049. https://doi.org/10.1002/qj.3803
12. Ke et al. (2017). LightGBM. *NeurIPS* 30.
13. Romano, Patterson, Candès (2019). Conformalized quantile regression. https://arxiv.org/abs/1905.03222
14. Hasan et al. (2026). *Computer Science* 27(1), 43–64. https://doi.org/10.7494/csci.2026.27.1.6073
15. Seo et al. (2025). *Earth and Space Science* 12(6), e2025EA004210. https://doi.org/10.1029/2025EA004210
16. Castillo-Miranda et al. (2025). *Atmósfera* 39. https://doi.org/10.20937/atm.53408
17. Akter et al. (2026). Deaths from PM2.5 in six cities. *Pollution* 12(2), 545–559. https://doi.org/10.22059/poll.2026.406643.3202

**Also read** (found on 2026-12-23, not cited yet): Islam et al. (2023), machine learning for PM2.5 in Dhaka, in our
target journal, https://doi.org/10.1007/s11869-023-01329-w; Yadav et al. (2025), global and regional forecasts
tested in Delhi, https://doi.org/10.1029/2025JD043719.
