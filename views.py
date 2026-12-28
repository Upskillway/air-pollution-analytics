"""
views.py - builds the data for each page. app.py (Flask) passes these
dictionaries to the HTML templates. Keeping the logic here means the same
functions also run in the live browser demo.
"""
import time

import pandas as pd

import analysis as an
from aqi import LABELS, POLLUTANTS, aqi_category
from alerts import recent_alerts


def stations(con):
    return pd.read_sql("SELECT * FROM station_metadata ORDER BY station_name", con)


def home_context(con, station_id=None):
    st = stations(con)
    station_id = station_id or st.station_id.iloc[0]
    total = con.execute("SELECT COUNT(*) FROM pollution_readings").fetchone()[0]
    first, last = con.execute(
        "SELECT MIN(timestamp), MAX(timestamp) FROM pollution_readings").fetchone()
    last_day = last[:10]
    df = an.read_station(con, station_id, last_day, last_day)
    day = an.daily_aqi(df).iloc[-1]
    name, colour = aqi_category(day["aqi"])
    return {
        "records": f"{total:,}", "n_stations": len(st), "city": st.city.iloc[0],
        "n_pollutants": len(POLLUTANTS), "period": f"{first[:4]}-{last[:4]}",
        "station": st.set_index("station_id").loc[station_id, "station_name"],
        "date": last_day, "aqi": int(day["aqi"]), "category": name, "colour": colour,
        "prominent": LABELS[day["prominent"]],
        "scale": [(c, aqi_category(x)[1]) for x, c in
                  [(50, "Good"), (100, "Satisfactory"), (200, "Moderate"),
                   (300, "Poor"), (400, "Very Poor"), (500, "Severe")]],
    }


def dashboard_context(con, station_id, start, end):
    t0 = time.perf_counter()
    df = an.read_station(con, station_id, start, end)
    daily = an.daily_aqi(df)
    rows = []
    for d, r in daily.iterrows():
        name, colour = aqi_category(r["aqi"])
        rows.append({"date": d.strftime("%d-%m-%Y"),
                     "subs": [None if pd.isna(r[p + "_aqi"]) else int(r[p + "_aqi"]) for p in POLLUTANTS],
                     "aqi": int(r["aqi"]), "category": name, "colour": colour})
    avg = int(round(daily["aqi"].mean())) if len(daily) else None
    return {"rows": rows, "labels": [LABELS[p] for p in POLLUTANTS],
            "chart": an.chart_pollutant_bars(daily), "avg_aqi": avg,
            "avg_cat": aqi_category(avg),
            "prominent": LABELS[daily["prominent"].mode().iloc[0]],
            "n_readings": len(df), "seconds": round(time.perf_counter() - t0, 2)}


def trends_context(con, station_id, pollutant="pm25"):
    st = stations(con).set_index("station_id")
    df = an.read_station(con, station_id)
    trend = an.monthly_trend(df, pollutant)
    corr = an.correlation(df)
    hs = an.hotspots(con, pollutant)
    return {"monthly": an.chart_monthly(trend, pollutant, st.loc[station_id, "station_name"]),
            "heatmap": an.chart_seasonal_heatmap(df, pollutant),
            "corr_chart": an.chart_correlation(corr),
            "pairs": [("PM2.5 vs PM10", corr.loc["pm25", "pm10"]),
                      ("NO2 vs CO", corr.loc["no2", "co"]),
                      ("O3 vs PM2.5", corr.loc["o3", "pm25"])],
            "peak": trend["value"].idxmax(), "low": trend["value"].idxmin(),
            "hotspots": [{"name": r.station_name, "value": r.avg_value, "aqi": r.aqi,
                          "colour": aqi_category(r.aqi)[1]} for r in hs.itertuples()],
            "pollutant": LABELS[pollutant]}


def alerts_context(con, pollutant=None):
    counts = dict(con.execute(
        "SELECT pollutant, COUNT(*) FROM alert_logs GROUP BY pollutant").fetchall())
    rows = recent_alerts(con, 12, pollutant)
    return {"counts": {LABELS[p]: counts.get(p, 0) for p in ["pm25", "pm10", "no2", "so2"]},
            "rows": [{"id": r.alert_id, "station": r.station_name,
                      "pollutant": LABELS[r.pollutant], "value": r.reading_value,
                      "limit": r.threshold_value, "severity": r.alert_severity,
                      "colour": aqi_category({"Good": 50, "Satisfactory": 100, "Moderate": 200,
                                              "Poor": 300, "Very Poor": 400}.get(r.alert_severity, 500))[1],
                      "date": r.alert_timestamp} for r in rows.itertuples()]}
