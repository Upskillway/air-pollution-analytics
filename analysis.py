"""
analysis.py - AQI tables, EDA (trends, seasons, correlations), hotspots
and charts. Charts are drawn with Matplotlib/Seaborn and returned as
base64 PNG strings, so Flask can put them straight into the HTML page.
"""
import base64
import io

import matplotlib
matplotlib.use("Agg")  # draw without a screen
import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns

from aqi import POLLUTANTS, LABELS, compute_aqi, aqi_category

MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
          "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def read_station(con, station_id, start=None, end=None):
    """Indexed query: readings for one station and date range."""
    sql = "SELECT * FROM pollution_readings WHERE station_id = ?"
    params = [station_id]
    if start:
        sql += " AND timestamp >= ?"; params.append(start)
    if end:
        sql += " AND timestamp <= ?"; params.append(end + " 23:59:59")
    df = pd.read_sql(sql, con, params=params, parse_dates=["timestamp"])
    return df.set_index("timestamp")


def daily_aqi(df):
    """Daily average of each pollutant, its sub-index and the overall AQI."""
    daily = df[POLLUTANTS].resample("D").mean().dropna(how="all")
    for p in POLLUTANTS:
        daily[p + "_aqi"] = daily[p].apply(lambda c: compute_aqi(p, c))
    sub_cols = [p + "_aqi" for p in POLLUTANTS]
    daily["aqi"] = daily[sub_cols].max(axis=1)
    daily["prominent"] = daily[sub_cols].idxmax(axis=1).str.replace("_aqi", "")
    daily["category"] = daily["aqi"].apply(lambda a: aqi_category(a)[0])
    return daily


def monthly_trend(df, pollutant="pm25"):
    """Average value per calendar month (Jan..Dec) and its AQI."""
    m = df[pollutant].groupby(df.index.month).mean()
    return pd.DataFrame({"value": m.round(1).values,
                         "aqi": [compute_aqi(pollutant, v) for v in m]},
                        index=[MONTHS[i - 1] for i in m.index])


def correlation(df):
    """Pearson correlation between all six pollutants (daily means)."""
    d = df[POLLUTANTS].resample("D").mean()
    return d.corr().round(2)


def hotspots(con, pollutant="pm25", start=None, end=None):
    """Stations ranked by their average level of one pollutant."""
    sql = f"""SELECT s.station_name, AVG(r.{pollutant}) AS avg_value
              FROM pollution_readings r JOIN station_metadata s USING(station_id)
              WHERE 1=1"""
    params = []
    if start:
        sql += " AND r.timestamp >= ?"; params.append(start)
    if end:
        sql += " AND r.timestamp <= ?"; params.append(end + " 23:59:59")
    sql += " GROUP BY s.station_name ORDER BY avg_value DESC"
    out = pd.read_sql(sql, con, params=params)
    out["avg_value"] = out["avg_value"].round(1)
    out["aqi"] = [compute_aqi(pollutant, v) for v in out["avg_value"]]
    return out


def hourly_profile(df, pollutant="pm25"):
    return df[pollutant].groupby(df.index.hour).mean().round(1)


# ------------------------------------------------------------------ charts
def _to_base64(fig):
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=110, bbox_inches="tight")
    plt.close(fig)
    return base64.b64encode(buf.getvalue()).decode()


def chart_pollutant_bars(daily):
    avg = [daily[p + "_aqi"].mean() for p in POLLUTANTS]
    colours = [aqi_category(a)[1] for a in avg]
    fig, ax = plt.subplots(figsize=(5.2, 3.2))
    ax.bar([LABELS[p] for p in POLLUTANTS], avg, color=colours)
    for i, v in enumerate(avg):
        ax.text(i, v + 4, f"{v:.0f}", ha="center", fontsize=9)
    ax.set_ylabel("Average sub-index (AQI)")
    ax.set_title("Pollutant-wise AQI, selected period", fontsize=11)
    ax.spines[["top", "right"]].set_visible(False)
    return _to_base64(fig)


def chart_monthly(trend, pollutant="pm25", station=""):
    fig, ax = plt.subplots(figsize=(7.5, 3.4))
    ax.plot(trend.index, trend["value"], marker="o", color="#7b2cbf", label=f"{LABELS[pollutant]} (ug/m3)")
    ax.plot(trend.index, trend["aqi"], marker="o", color="#f08c00", label=f"{LABELS[pollutant]} AQI")
    if pollutant == "pm25":
        ax.axhline(60, ls="--", color="#e02020", lw=1)
        ax.text(11, 63, "CPCB 24-hr limit (60)", color="#e02020", ha="right", fontsize=8)
    ax.axvspan(4.6, 8.4, color="#e8f3ff")  # Jun-Sep monsoon
    ax.text(6.5, ax.get_ylim()[1] * 0.92, "Monsoon", ha="center", color="#3a6ea5", fontsize=8)
    ax.set_title(f"Monthly average {LABELS[pollutant]} and AQI - {station}", fontsize=11)
    ax.legend(frameon=False, fontsize=8)
    ax.spines[["top", "right"]].set_visible(False)
    return _to_base64(fig)


def chart_correlation(corr):
    fig, ax = plt.subplots(figsize=(4.6, 3.8))
    sns.heatmap(corr.rename(index=LABELS, columns=LABELS), annot=True, fmt=".2f",
                cmap="RdBu_r", vmin=-1, vmax=1, ax=ax, cbar=False)
    ax.set_title("Correlation between pollutants", fontsize=11)
    return _to_base64(fig)


def chart_seasonal_heatmap(df, pollutant="pm25"):
    t = df[pollutant].groupby([df.index.year, df.index.month]).mean().unstack()
    t.columns = MONTHS[: len(t.columns)]
    fig, ax = plt.subplots(figsize=(7.5, 2.9))
    sns.heatmap(t, cmap="YlOrRd", ax=ax, annot=True, fmt=".0f", cbar=False, annot_kws={"fontsize": 7})
    ax.set_ylabel("Year"); ax.set_xlabel("")
    ax.set_title(f"Seasonal heatmap - {LABELS[pollutant]} monthly average", fontsize=11)
    return _to_base64(fig)
