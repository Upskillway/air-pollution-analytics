"""
data_loader.py - Stage 1 and Stage 2 of the project.

Stage 1: read the CPCB-format CSV and clean it with Pandas/NumPy
         (duplicates, gaps, timestamp format, impossible values).
Stage 2: write the clean rows into SQLite and add indexes so that
         station / date queries are fast.
"""
import sqlite3
import numpy as np
import pandas as pd

from aqi import POLLUTANTS

# Values outside these ranges cannot be real sensor readings
VALID_RANGE = {"pm25": (0, 1000), "pm10": (0, 1500), "no2": (0, 1000),
               "so2": (0, 2000), "co": (0, 60), "o3": (0, 1000)}

SCHEMA = """
CREATE TABLE IF NOT EXISTS station_metadata (
    station_id   TEXT PRIMARY KEY,
    station_name TEXT, city TEXT, state TEXT,
    latitude REAL, longitude REAL
);
CREATE TABLE IF NOT EXISTS pollution_readings (
    reading_id INTEGER PRIMARY KEY AUTOINCREMENT,
    station_id TEXT REFERENCES station_metadata(station_id),
    timestamp  TEXT,
    pm25 REAL, pm10 REAL, no2 REAL, so2 REAL, co REAL, o3 REAL
);
CREATE TABLE IF NOT EXISTS aqi_results (
    aqi_id INTEGER PRIMARY KEY AUTOINCREMENT,
    station_id TEXT REFERENCES station_metadata(station_id),
    date TEXT, pm25_aqi INTEGER, pm10_aqi INTEGER,
    composite_aqi INTEGER, prominent TEXT, aqi_category TEXT
);
CREATE TABLE IF NOT EXISTS alert_logs (
    alert_id INTEGER PRIMARY KEY AUTOINCREMENT,
    station_id TEXT REFERENCES station_metadata(station_id),
    pollutant TEXT, reading_value REAL, threshold_value REAL,
    alert_timestamp TEXT, alert_severity TEXT
);
CREATE INDEX IF NOT EXISTS idx_read_station_time ON pollution_readings(station_id, timestamp);
CREATE INDEX IF NOT EXISTS idx_aqi_station_date ON aqi_results(station_id, date);
"""


def clean_readings(df):
    """Clean a raw readings DataFrame and return (clean_df, report)."""
    report = {"raw_rows": len(df)}

    # 1. one timestamp format for every row
    df["timestamp"] = pd.to_datetime(df["timestamp"], errors="coerce")
    df = df.dropna(subset=["timestamp"])

    # 2. remove duplicate rows (same station, same hour)
    before = len(df)
    df = df.drop_duplicates(subset=["station_id", "timestamp"])
    report["duplicates_removed"] = before - len(df)

    # 3. negative or impossible values are marked invalid (NaN)
    invalid = 0
    for col in POLLUTANTS:
        lo, hi = VALID_RANGE[col]
        bad = (df[col] < lo) | (df[col] > hi)
        invalid += int(bad.sum())
        df.loc[bad, col] = np.nan
    report["invalid_values"] = invalid

    # 4. small gaps (up to 3 hours) are filled with the previous valid value
    df = df.sort_values(["station_id", "timestamp"])
    missing_before = int(df[POLLUTANTS].isna().sum().sum())
    df[POLLUTANTS] = df.groupby("station_id")[POLLUTANTS].ffill(limit=3)
    report["gaps_filled"] = missing_before - int(df[POLLUTANTS].isna().sum().sum())

    df["timestamp"] = df["timestamp"].dt.strftime("%Y-%m-%d %H:%M:%S")
    report["clean_rows"] = len(df)
    return df.reset_index(drop=True), report


def load_to_sqlite(readings_csv, stations_csv, db_path="air_quality.db"):
    """Read CSV files, clean them and store them in SQLite. Returns the report."""
    raw = pd.read_csv(readings_csv)
    stations = pd.read_csv(stations_csv)
    clean, report = clean_readings(raw)

    con = sqlite3.connect(db_path)
    con.executescript(SCHEMA)
    con.execute("DELETE FROM pollution_readings")
    con.execute("DELETE FROM station_metadata")
    stations.to_sql("station_metadata", con, if_exists="append", index=False)
    clean.to_sql("pollution_readings", con, if_exists="append", index=False,
                 chunksize=50_000)
    con.commit()
    return con, report
