"""
Unit tests (Chapter 7 - UT1 to UT4).   Run:  python -m pytest -v
"""
import os
import sqlite3
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from aqi import compute_aqi, overall_aqi, aqi_category          # noqa: E402
from data_loader import clean_readings, SCHEMA                  # noqa: E402
from alerts import check_limits                                 # noqa: E402
import analysis as an                                           # noqa: E402


def test_ut1_aqi_formula():
    # PM2.5 = 45 ug/m3 -> band 31-60 -> AQI 75, Satisfactory
    assert compute_aqi("pm25", 45) == 75
    assert aqi_category(75)[0] == "Satisfactory"
    assert overall_aqi({"pm25": 45, "pm10": 40}) == (75, "pm25")


def test_ut2_cleaning():
    raw = pd.DataFrame({
        "station_id": ["S1"] * 4,
        "timestamp": ["2023-01-01 00:00", "2023-01-01 01:00", "2023-01-01 01:00", "2023-01-01 02:00"],
        "pm25": [40, 42, 42, 44], "pm10": [80, np.nan, np.nan, 90],
        "no2": [20, 21, 21, 22], "so2": [5, 5, 5, 5], "co": [1.0, -5, -5, 1.1], "o3": [30, 31, 31, 32]})
    clean, report = clean_readings(raw)
    assert report["duplicates_removed"] == 1
    assert clean.loc[1, "pm10"] == 80                 # gap filled with previous value
    assert compute_aqi("co", -5) is None              # negative value gives no AQI
    assert report["invalid_values"] == 1


def test_ut3_alert_creation():
    con = sqlite3.connect(":memory:")
    con.executescript(SCHEMA)
    con.execute("INSERT INTO station_metadata VALUES ('S1','Test','Bengaluru','KA',0,0)")
    for h in range(24):
        con.execute("INSERT INTO pollution_readings (station_id,timestamp,pm25,pm10,no2,so2,co,o3)"
                    " VALUES ('S1', ?, 125, 90, 30, 10, 1, 40)", (f"2023-01-01 {h:02d}:00:00",))
    counts = check_limits(con)
    assert counts["pm25"] == 1
    sev = con.execute("SELECT alert_severity FROM alert_logs WHERE pollutant='pm25'").fetchone()[0]
    assert sev == "Very Poor"


def test_ut4_monthly_average():
    idx = pd.date_range("2023-01-01", "2023-12-31 23:00", freq="h")
    df = pd.DataFrame({"pm25": 10.0}, index=idx)
    trend = an.monthly_trend(df, "pm25")
    assert len(trend) == 12
    assert (trend["value"] == 10.0).all()
