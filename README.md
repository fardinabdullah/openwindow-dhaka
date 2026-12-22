# OpenWindow Dhaka: daily data archive

This branch holds what the app needs. It is written by the "Daily update" job in the
`main` branch. Files in `daily/` are saved exactly as received and never edited.

`daily/<year>/<date>/<HHMMSS>/` (Dhaka time) contains:

- `weather_forecast_*.json`: weather forecasts (ECMWF IFS, NOAA GFS)
- `cams_forecast.json`: CAMS global PM2.5, PM10 and US AQI forecast
- `meta_before_*.json`, `meta_after_*.json`: when each model run started
- `manifest.jsonl`: source URL, download time, size and SHA-256 of each file

- `latest/forecast.json`: the hourly forecast the app shows, made from the newest daily files
- `latest/accuracy.json`: errors of older forecasts, next to CAMS
- `forecasts/`: every forecast as it was made, one file per daily run
- `observed/`: hourly median PM2.5 of low-cost sensors in Dhaka, after the US EPA correction.
  Sensors: Dept. of Public Health and Informatics, Jahangirnagar University, via AirGradient
- `model/`: the trained model that makes it (`python -m openwindow.predict train`)

- `history/`: two tables made from the cleaned US Embassy Dhaka PM2.5 record, 2016 to 2025
  (daily means, and the median for each month and hour). Made by `python -m openwindow.predict history`

The forecasts are model results, not measurements. Only `history/` and `observed/`
come from measurements. Credit for `history/`: U.S. Department of State / AirNow.

Credits: Open-Meteo.com (CC BY 4.0), Copernicus Atmosphere Monitoring Service
(CAMS), ECMWF, NOAA. Student project. Not an official warning service.
