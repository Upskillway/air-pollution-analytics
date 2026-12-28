"""
setup_db.py - builds the SQLite database from the CSV files:
cleaning -> SQLite -> daily AQI results -> alert checking.

Run once before starting the app:   python setup_db.py
"""
import time

import pandas as pd

import analysis as an
from alerts import check_limits
from data_loader import load_to_sqlite


def main():
    t0 = time.perf_counter()
    con, report = load_to_sqlite("data/readings.csv", "data/stations.csv")
    print("Cleaning report:", report)

    # daily AQI for every station, saved in aqi_results
    rows = []
    for sid in pd.read_sql("SELECT station_id FROM station_metadata", con).station_id:
        daily = an.daily_aqi(an.read_station(con, sid))
        out = pd.DataFrame({"station_id": sid, "date": daily.index.strftime("%Y-%m-%d"),
                            "pm25_aqi": daily["pm25_aqi"], "pm10_aqi": daily["pm10_aqi"],
                            "composite_aqi": daily["aqi"], "prominent": daily["prominent"],
                            "aqi_category": daily["category"]})
        rows.append(out)
    con.execute("DELETE FROM aqi_results")
    pd.concat(rows).to_sql("aqi_results", con, if_exists="append", index=False)

    print("Alerts written:", check_limits(con))
    con.commit()
    print(f"Database ready: air_quality.db ({time.perf_counter() - t0:.1f} s)")


if __name__ == "__main__":
    main()
