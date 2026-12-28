"""
app.py - Flask web application (Stage 4).

Run:   python app.py      then open http://127.0.0.1:5000
"""
import base64
import os
import sqlite3

from flask import Flask, Response, g, render_template, request

import views
from aqi import LABELS, POLLUTANTS

DB_PATH = os.environ.get("AIRQ_DB", "air_quality.db")
app = Flask(__name__)


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
    return g.db


@app.teardown_appcontext
def close_db(_):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def station_options():
    return views.stations(get_db()).to_dict("records")


@app.route("/")
def home():
    return render_template("home.html", page="home", c=views.home_context(get_db()))


@app.route("/dashboard", methods=["GET", "POST"])
def dashboard():
    st = station_options()
    station = request.values.get("station", st[0]["station_id"])
    start = request.values.get("start", "2023-12-01")
    end = request.values.get("end", "2023-12-14")
    c = views.dashboard_context(get_db(), station, start, end)
    return render_template("dashboard.html", page="dashboard", c=c, stations=st,
                           station=station, start=start, end=end)


@app.route("/trends")
def trends():
    st = station_options()
    station = request.values.get("station", st[0]["station_id"])
    pollutant = request.values.get("pollutant", "pm25")
    c = views.trends_context(get_db(), station, pollutant)
    return render_template("trends.html", page="trends", c=c, stations=st, station=station,
                           pollutant=pollutant, pollutants=[(p, LABELS[p]) for p in POLLUTANTS])


@app.route("/alerts")
def alerts():
    pollutant = request.values.get("pollutant") or None
    return render_template("alerts.html", page="alerts",
                           c=views.alerts_context(get_db(), pollutant), pollutant=pollutant)


@app.route("/download/monthly/<station>.png")
def download_monthly(station):
    """Report download: the monthly trend chart as a PNG file."""
    c = views.trends_context(get_db(), station)
    return Response(base64.b64decode(c["monthly"]), mimetype="image/png",
                    headers={"Content-Disposition": f"attachment; filename=trend_{station}.png"})


if __name__ == "__main__":
    app.run(debug=True)
