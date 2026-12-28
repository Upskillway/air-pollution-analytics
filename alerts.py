"""
alerts.py - Stage 3 (second part): check every station-day against the
CPCB 24-hour limits (National Ambient Air Quality Standards, 2009) and
save each violation in the alert_logs table.
"""
import pandas as pd

from aqi import compute_aqi, aqi_category

# 24-hour limits in ug/m3 (CPCB NAAQS 2009, residential areas)
CPCB_LIMITS = {"pm25": 60, "pm10": 100, "no2": 80, "so2": 80}
WHO_LIMITS = {"pm25": 15, "pm10": 45, "no2": 25, "so2": 40}  # WHO 2021 guideline


def check_limits(con, limits=CPCB_LIMITS):
    """Compare daily averages with the limits and write alert_logs.

    Returns the number of alerts per pollutant.
    """
    df = pd.read_sql(
        "SELECT station_id, timestamp, pm25, pm10, no2, so2 FROM pollution_readings",
        con, parse_dates=["timestamp"])
    df["date"] = df["timestamp"].dt.date
    daily = df.groupby(["station_id", "date"])[list(limits)].mean().reset_index()

    rows = []
    for pollutant, limit in limits.items():
        over = daily[daily[pollutant] > limit]
        for r in over.itertuples():
            value = round(getattr(r, pollutant), 1)
            severity = aqi_category(compute_aqi(pollutant, value))[0]
            rows.append((r.station_id, pollutant, value, limit, str(r.date), severity))

    con.execute("DELETE FROM alert_logs")
    con.executemany(
        """INSERT INTO alert_logs (station_id, pollutant, reading_value,
           threshold_value, alert_timestamp, alert_severity) VALUES (?,?,?,?,?,?)""",
        rows)
    con.commit()
    counts = pd.Series([r[1] for r in rows]).value_counts().to_dict() if rows else {}
    return {p: int(counts.get(p, 0)) for p in limits}


def recent_alerts(con, limit=12, pollutant=None):
    sql = """SELECT a.alert_id, s.station_name, a.pollutant, a.reading_value,
                    a.threshold_value, a.alert_severity, a.alert_timestamp
             FROM alert_logs a JOIN station_metadata s USING(station_id)"""
    params = []
    if pollutant:
        sql += " WHERE a.pollutant = ?"; params.append(pollutant)
    sql += " ORDER BY a.alert_timestamp DESC, a.reading_value DESC LIMIT ?"
    params.append(limit)
    return pd.read_sql(sql, con, params=params)
