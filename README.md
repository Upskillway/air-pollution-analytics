# Air Pollution Analytics using Big Data

A Flask web application that cleans hourly air-quality readings, stores them in
SQLite, calculates the CPCB Air Quality Index (AQI), finds trends and hotspots,
and logs every day that crosses the CPCB 24-hour limits.

## Live demo

- **In the browser (GitHub Pages):** the `docs/` folder runs this same Python code in the
  browser with Pyodide - app on the left, source code on the right.
- **Flask server (Render, free):** `render.yaml` deploys `app.py` with Gunicorn.

## How to run (Windows / macOS / Linux)

```bash
pip install -r requirements.txt
python generate_sample_data.py    # creates data/readings.csv (350,640 rows) + data/stations.csv
python setup_db.py                # cleans the data, builds air_quality.db, AQI results and alerts
python -m pytest -v               # unit tests UT1-UT4 (all should pass)
python app.py                     # open http://127.0.0.1:5000
```

## Project files

| File | What it does (report chapter) |
|---|---|
| `aqi.py` | CPCB breakpoint tables, sub-index formula, overall AQI, categories (Ch 6, Stage 3) |
| `data_loader.py` | Cleaning with Pandas/NumPy and loading into SQLite with indexes (Stage 1-2) |
| `analysis.py` | Daily AQI, monthly trend, correlation, hotspots, Matplotlib/Seaborn charts |
| `alerts.py` | Checks daily averages against CPCB limits and writes `alert_logs` |
| `views.py` | Builds the data for each page |
| `app.py` | Flask routes: `/`, `/dashboard`, `/trends`, `/alerts`, `/download/monthly/<station>.png` |
| `setup_db.py` | Runs the full pipeline once: clean, store, AQI, alerts |
| `templates/`, `static/` | HTML pages (Jinja2) and CSS |
| `tests/test_project.py` | Unit tests UT1-UT4 from Chapter 7 |
| `generate_sample_data.py` | Sample data in CPCB column format |

## About the data

`generate_sample_data.py` makes **sample (synthetic) data** for 5 Bengaluru
stations, 2016-2023, following known patterns (winter peak, monsoon low,
traffic peaks, midday ozone). It also adds duplicates, gaps and bad values so
the cleaning step has real work to do.

To use real data: download station CSVs from the CPCB portal or data.gov.in,
rename the columns to `station_id, timestamp, pm25, pm10, no2, so2, co, o3`,
save as `data/readings.csv`, update `data/stations.csv`, and run
`python setup_db.py` again. No code changes are needed.
