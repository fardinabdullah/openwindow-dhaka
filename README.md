# OpenWindow Dhaka: daily data archive

This branch holds only data. It is written by the "Daily update" job in the
`main` branch. Files are saved exactly as received and never edited.

`daily/<year>/<date>/<HHMMSS>/` (Dhaka time) contains:

- `weather_forecast_*.json`: weather forecasts (ECMWF IFS, NOAA GFS)
- `cams_forecast.json`: CAMS global PM2.5, PM10 and US AQI forecast
- `meta_before_*.json`, `meta_after_*.json`: when each model run started
- `manifest.jsonl`: source URL, download time, size and SHA-256 of each file

These are model forecasts, not measurements.

Credits: Open-Meteo.com (CC BY 4.0), Copernicus Atmosphere Monitoring Service
(CAMS), ECMWF, NOAA. Student project. Not an official warning service.
