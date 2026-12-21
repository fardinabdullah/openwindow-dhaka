# What nine years of data say about Dhaka's air and heat

Short findings from `notebooks/03_eda.ipynb`.

- **PM2.5:** US Embassy monitor, March 2016 to December 2023. Data from 2024 on is
  left out on purpose: it is the planned test period for our model.
- **Weather and heat:** ERA5 reanalysis (Open-Meteo). It is a model of past weather
  on a coarse grid (about 25 km), not a station, so the crowded city centre may be hotter.

## 1. Winter air is about six times worse than July air

The median is 189 µg/m³ in January and 27 in July. On 95 % of January days the air
was "Very unhealthy" or "Hazardous". Over all months, **98 % of days were above the
WHO 24-hour guideline** of 15 µg/m³.

![Days in each air-quality category](figures/03_aqi_months.png)

## 2. The afternoon is the cleanest time

In winter the median falls from about 200 µg/m³ around midnight to 95 at 15:00. That
is half, but still unhealthy. In the monsoon the hour makes little difference.

**For the app:** in winter, 12:00 to 16:00 is usually the best time to open the
window. The app must say "less bad", not "good".

![Median PM2.5 by month and hour](figures/03_month_hour.png)

## 3. Weekends change little, Eid changes a lot

- **Weekend (Friday and Saturday):** about 3 % less PM2.5 than working days. The 95 %
  interval is 0 to 6 %, so the effect is small and uncertain.
- **Eid:** about **37 % less** than in the days before and after. It was lower in 13 of
  the 14 Eids we could measure. (Eid-ul-Azha 2018 and Eid-ul-Fitr 2020 fall in data gaps.)

Is it luck? We repeated the measurement on random groups of ordinary days, 5,000
times. None was as low as Eid. A likely reason is that many people leave the city, and
traffic, factories and building work slow down. But this data cannot prove the cause,
and rain or wind may explain part of single years.

![Day of the week and Eid](figures/03_week_and_eid.png)

## 4. Wind cleans the air best

We compared days with their normal level for the time of year.

- **Wind speed** has a clear link in every season: more wind, less PM2.5.
- **Rain** helps most outside the monsoon. After the monsoon, days with over 10 mm had
  about 35 % less than normal. In winter such rain is very rare (11 days in the record).
- **Boundary-layer height** (how high the air can mix) matters clearly only in the monsoon.
  This surprised us. It does explain the daily rhythm, but not which winter days are bad.
- **Wind direction:** from June to November, wind from the west and north-west brings more
  PM2.5, and wind from the east brings less. In winter the direction matters less.

![Link between weather and PM2.5](figures/03_weather_links.png)
![PM2.5 by wind direction](figures/03_wind_direction.png)

These are links, not proof of causes. Weather variables also change together: windy
monsoon days are often wet days too.

## 5. Dangerous heat: about 440 hours a year

"Danger" is the US National Weather Service category for a heat index of 103 °F
(39.4 °C) or more. It happens from April to October, mostly between 11:00 and 16:00.
In June, about 4 in 10 days reach it at midday. The years differ a lot: from 313 hours (2018)
to 731 (2024). The formula is for shade, so direct sun feels hotter.

![Hours of dangerous heat per month](figures/03_heat_months.png)

**For the app:** the two dangers have opposite seasons. In winter the afternoon is the best
time to go out. In summer it is the most dangerous time. The app must weigh both.

![When the heat is dangerous](figures/03_heat_hours.png)

## 6. What this means for our forecast model

| Hours ahead | Correlation with now | After removing what is normal for the month and hour |
|---|---|---|
| 1 | 0.91 | 0.81 |
| 6 | 0.65 | 0.42 |
| 24 | 0.73 | 0.37 |
| 48 | 0.67 | 0.23 |
| 72 | 0.64 | 0.15 |

- One hour ahead is easy: "same as now" will be hard to beat.
- **After one day, today's air says little about unusual days.** To predict those, the model
  needs the weather forecast, above all wind and rain.
- Useful inputs: month, hour, recent PM2.5, forecast wind speed and direction, forecast rain,
  and Eid. The weekend probably adds little.
- Results must be shown **by season**. A model can look good just by knowing that winter
  is bad and the monsoon is clean.

## Limits

One monitor cannot represent all of Dhaka. The daily level and the season both influence
these comparisons, and we have only 14 Eids.

## Sources

- AQI categories: [US EPA, 2024 PM2.5 update](https://www.epa.gov/system/files/documents/2024-02/pm-naaqs-air-quality-index-fact-sheet.pdf).
- WHO global air quality guidelines, 2021 (24-hour PM2.5: 15 µg/m³).
- Heat index: [formula](https://www.wpc.ncep.noaa.gov/html/heatindex_equation.shtml) and
  [categories](https://www.weather.gov/ama/heatindex), US National Weather Service.
- Eid dates: Python package `holidays`, with Eid-ul-Fitr compared with
  [timeanddate.com](https://www.timeanddate.com/holidays/bangladesh/eid-ul-fitr).
- Data: U.S. Department of State / AirNow; Open-Meteo.com (CC BY 4.0); ECMWF ERA5.
