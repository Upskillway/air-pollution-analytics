"""
generate_sample_data.py - creates SAMPLE hourly readings in the same
column format as CPCB data downloaded from data.gov.in, so the project
can be run and demonstrated anywhere.

The values are synthetic (generated, not measured). They follow the
patterns known for Bengaluru: high PM in winter, low in the monsoon,
traffic peaks in the morning and evening, ozone highest at midday.
To use real data, download CPCB station CSVs, rename the columns to
station_id, timestamp, pm25, pm10, no2, so2, co, o3 and replace
data/readings.csv.

Output: data/stations.csv and data/readings.csv (5 stations x 8 years
of hourly data = 350,640 rows, plus a few dirty rows to clean).
"""
import numpy as np
import pandas as pd

rng = np.random.default_rng(42)

STATIONS = pd.DataFrame([
    # id,  name,                      factor, so2 factor, lat, lon
    ("KA001", "Silk Board, Bengaluru", 1.10, 1.0, 12.9177, 77.6238),
    ("KA002", "Peenya, Bengaluru", 1.18, 1.8, 13.0285, 77.5197),
    ("KA003", "BTM Layout, Bengaluru", 0.95, 0.9, 12.9135, 77.5951),
    ("KA004", "City Railway Station, Bengaluru", 1.05, 1.1, 12.9779, 77.5713),
    ("KA005", "Hebbal, Bengaluru", 0.90, 0.8, 13.0358, 77.5970),
], columns=["station_id", "station_name", "f", "fso2", "latitude", "longitude"])

# Monthly PM2.5 base level (ug/m3): winter high, monsoon low
MONTH_BASE = np.array([74, 66, 55, 46, 38, 27, 22, 24, 29, 44, 69, 82], float)
# Hour-of-day traffic pattern (peaks around 9 am and 9 pm)
hours = np.arange(24)
TRAFFIC = 0.75 + 0.35 * np.exp(-((hours - 9) ** 2) / 6) + 0.45 * np.exp(-((hours - 21) ** 2) / 8)


def station_series(row, idx):
    n = len(idx)
    month = idx.month.values - 1
    hour = idx.hour.values
    years = (idx.year.values - 2016)
    trend = 1.0 - 0.025 * years                     # slow improvement over the years
    # day-to-day weather changes: one shared factor plus each pollutant's own
    days = (idx.normalize() - idx[0].normalize()).days.values
    def daily_factor(sigma):
        walk = np.convolve(rng.normal(0, sigma, days.max() + 30), np.ones(4) / 2, "same")
        return np.exp(walk)[days]
    shared = daily_factor(0.18)
    noise = rng.lognormal(0, 0.12, n)
    season = MONTH_BASE[month] / MONTH_BASE.mean()                   # 0.5 (Jul) .. 1.7 (Dec)

    pm25 = MONTH_BASE[month] * TRAFFIC[hour] * row.f * trend * shared * noise
    DRY = np.array([1.0, 1.2, 1.4, 1.5, 1.3, 0.6, 0.4, 0.5, 0.6, 0.8, 0.9, 1.0])[month]   # road / construction dust
    pm10 = pm25 * 1.3 * rng.lognormal(0, 0.15, n) + 32 * DRY * daily_factor(0.35) * rng.lognormal(0, 0.3, n)
    no2 = (18 + 8 * season) * TRAFFIC[hour] * row.f * daily_factor(0.20) * shared ** 0.3 * rng.lognormal(0, 0.25, n)
    co = (0.30 + 0.018 * no2) * daily_factor(0.12) * rng.lognormal(0, 0.25, n)
    so2 = (7 + 3 * season) * row.fso2 * daily_factor(0.30) * rng.lognormal(0, 0.40, n)
    sun = np.clip(np.sin((hour - 6) / 12 * np.pi), 0, None)          # daylight hours
    o3 = (12 + 44 * sun) * (1.15 - 0.15 * season) * daily_factor(0.18) / shared ** 0.25 * rng.lognormal(0, 0.18, n) + 4

    values = pd.DataFrame({"pm25": pm25, "pm10": pm10, "no2": no2,
                           "so2": so2, "co": co, "o3": o3}).round(2)
    values.insert(0, "timestamp", idx)
    values.insert(0, "station_id", row.station_id)
    return values


def main():
    idx = pd.date_range("2016-01-01 00:00", "2023-12-31 23:00", freq="h")
    df = pd.concat([station_series(r, idx) for r in STATIONS.itertuples()], ignore_index=True)

    # add realistic dirt so the cleaning step has work to do
    n = len(df)
    for col in ["pm25", "pm10", "no2", "so2", "co", "o3"]:
        df.loc[rng.choice(n, n // 120, replace=False), col] = np.nan     # missing values
    df.loc[rng.choice(n, 300, replace=False), "co"] = -5                 # negative values
    df.loc[rng.choice(n, 120, replace=False), "pm10"] = 9999             # sensor errors
    dupes = df.sample(600, random_state=1)                               # duplicate uploads
    df = pd.concat([df, dupes]).sort_values(["station_id", "timestamp"])
    df["timestamp"] = df["timestamp"].dt.strftime("%Y-%m-%d %H:%M:%S")

    df.to_csv("data/readings.csv", index=False)
    STATIONS.assign(city="Bengaluru", state="Karnataka")[
        ["station_id", "station_name", "city", "state", "latitude", "longitude"]
    ].to_csv("data/stations.csv", index=False)
    print(f"wrote data/readings.csv ({len(df):,} rows) and data/stations.csv")


if __name__ == "__main__":
    main()
