# Where the health advice comes from

> **Student project. Not an official warning service.** The advice is general. It does not replace
> a doctor or the warnings of the authorities.

Rules and texts: [`configs/advice.yaml`](../configs/advice.yaml). Code:
[`advice.py`](../src/openwindow/advice.py). The texts are short versions in our own words. **No health
professional has reviewed them, and the Bangla needs a check by native speakers.**

## Taken from official sources

| Part | Source |
|---|---|
| AQI categories, breakpoints, AQI formula, cutting to one decimal | EPA, [AQI Technical Assistance Document](https://document.airnow.gov/technical-assistance-document-for-the-reporting-of-daily-air-quailty.pdf) (May 2026) |
| Current AQI from hourly readings (NowCast) | Same document |
| Air advice for everyone, children, older people, people with asthma or heart disease | EPA, [Air Quality Guide for Particle Pollution](https://www.airnow.gov/sites/default/files/2023-03/air-quality-guide-for-particle-pollution_0.pdf) (2023), and Table 5 of the document above |
| Outdoor workers are a sensitive group; stay away from busy roads | The same EPA guide |
| Move heavy outdoor work to a better time | WHO, [Personal interventions and risk communication](https://www.who.int/news-room/questions-and-answers/item/air-pollution-personal-interventions-and-risk-communication) |
| A hot closed room can be dangerous | EPA guide (note on windows and hot weather) |
| Heat categories | US National Weather Service (NWS), [heat index](https://www.weather.gov/ama/heatindex) |
| Water every hour, shade, cool places, open windows after dark, parked cars, checking on older people, heat and the heart | WHO, [Heat and health](https://www.who.int/news-room/fact-sheets/detail/climate-change-heat-and-health) |
| Work earlier or later, rest breaks | US OSHA advice, as given by [NWS](https://www.weather.gov/safety/heat-index) |
| Heat stroke signs and first aid (cool the person, no drinks) | NWS, [heat illness](https://www.weather.gov/safety/heat-illness) |
| Emergency number 999 | National emergency service of Bangladesh ([bdnews24](https://bdnews24.com/bangladesh/bangladesh-officially-launches-999-emergency-helpline)) |

## Our own choices (not official)

No official rule answers "Should I open my window?" with a number. These are our decisions:

1. **Window.** Open up to "Moderate". Only for a short time at "Unhealthy for sensitive groups". Closed
   from "Unhealthy" on. Rain (0.5 mm in the hour) or a "Danger" heat index change the answer.
2. **One risk scale for air and heat** (0 to 5), to compare hours. For example, "Danger" heat counts like
   "Very unhealthy" air.
3. **Best hours:** the 3 hours in a row between 06:00 and 21:00, in the next 24 hours, with the lowest risk.
   Then no rain, then the lowest level of the worse of air and heat. If no time is good, the app says so.
4. **"It could get worse"** is shown when the top of our forecast range is in a higher category. We do this
   because the model often predicts peaks too low (see the [forecast report](forecast_report.md)).

## Does it make sense? A check on past days (2021 to 2023)

We gave the engine the measured hours of every second day.

| Month | Best 3 hours usually start | PM2.5 in these hours | PM2.5, whole day (06:00–21:00) |
|---|---|---|---|
| January | 13:00 | 131 | 187 |
| April | 09:00 | 56 | 77 |
| July | 06:00 | 27 | 30 |
| November | 11:00 | 57 | 98 |

This check found a mistake: the first version recommended midday in June, because it only looked at the air
when all hours had the same heat category. It now compares the heat too, and a test protects this.
With forecasts instead of measured values, the choice will be less exact.

## Limits

- EPA categories are made for 24-hour means. We also use them for single forecast hours, which is only
  a rough guide.
- The EPA and NWS categories were made for the USA. People in Dhaka live with much higher pollution and
  heat, and many have no air conditioning or cannot choose their working hours.
- "Moderate" air (up to 35.4) can still be above the WHO 24-hour guideline of 15 µg/m³.
- The heat index is for shade. In full sun it can feel up to 15 °F (about 8 °C) hotter.
- **Masks:** we give no mask advice. WHO says there is too little evidence for the general public, and
  people with lung or heart disease need caution.
- We do not show the health line 16263, because it was recently suspended for some time.
