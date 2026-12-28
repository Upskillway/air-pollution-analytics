"""
aqi.py - Air Quality Index (AQI) engine using the CPCB (India) method.

How CPCB AQI works:
  1. For each pollutant, find the breakpoint band that contains the
     measured concentration.
  2. Convert the concentration into a "sub-index" with linear interpolation:
         I = (I_hi - I_lo) / (C_hi - C_lo) * (C - C_lo) + I_lo
  3. The overall AQI is the HIGHEST sub-index; that pollutant is the
     "prominent pollutant".

Units: PM2.5, PM10, NO2, SO2, O3 in ug/m3 (24-hr / 8-hr averages), CO in mg/m3.
"""

# (C_lo, C_hi, I_lo, I_hi) for each band - National AQI, CPCB 2014
CPCB_BREAKPOINTS = {
    "pm25": [(0, 30, 0, 50), (31, 60, 51, 100), (61, 90, 101, 200),
             (91, 120, 201, 300), (121, 250, 301, 400), (251, 500, 401, 500)],
    "pm10": [(0, 50, 0, 50), (51, 100, 51, 100), (101, 250, 101, 200),
             (251, 350, 201, 300), (351, 430, 301, 400), (431, 800, 401, 500)],
    "no2":  [(0, 40, 0, 50), (41, 80, 51, 100), (81, 180, 101, 200),
             (181, 280, 201, 300), (281, 400, 301, 400), (401, 800, 401, 500)],
    "so2":  [(0, 40, 0, 50), (41, 80, 51, 100), (81, 380, 101, 200),
             (381, 800, 201, 300), (801, 1600, 301, 400), (1601, 3000, 401, 500)],
    "co":   [(0, 1.0, 0, 50), (1.1, 2.0, 51, 100), (2.1, 10, 101, 200),
             (10.1, 17, 201, 300), (17.1, 34, 301, 400), (34.1, 60, 401, 500)],
    "o3":   [(0, 50, 0, 50), (51, 100, 51, 100), (101, 168, 101, 200),
             (169, 208, 201, 300), (209, 748, 301, 400), (749, 1000, 401, 500)],
}

POLLUTANTS = ["pm25", "pm10", "no2", "so2", "co", "o3"]
LABELS = {"pm25": "PM2.5", "pm10": "PM10", "no2": "NO2",
          "so2": "SO2", "co": "CO", "o3": "O3"}

# CPCB AQI categories with their official colours
CATEGORIES = [
    (50, "Good", "#00b050"),
    (100, "Satisfactory", "#92d050"),
    (200, "Moderate", "#e6b800"),
    (300, "Poor", "#f08c00"),
    (400, "Very Poor", "#e02020"),
    (500, "Severe", "#8b1a1a"),
]


def compute_aqi(pollutant, concentration):
    """Return the CPCB sub-index (0-500) for one pollutant value.

    Returns None for a missing or negative value, so bad readings
    never produce an AQI.
    """
    if concentration is None or concentration != concentration or concentration < 0:
        return None  # None, NaN or a negative (invalid) reading
    for c_lo, c_hi, i_lo, i_hi in CPCB_BREAKPOINTS[pollutant]:
        # values between two bands (e.g. 30.5 for PM2.5) belong to the upper band
        if concentration <= c_hi:
            c_lo = min(c_lo, concentration)
            aqi = (i_hi - i_lo) / (c_hi - c_lo) * (concentration - c_lo) + i_lo
            return round(aqi)
    return 500  # beyond the last breakpoint: Severe


def overall_aqi(readings):
    """readings: dict like {"pm25": 72, "pm10": 128, ...}.

    Returns (aqi, prominent_pollutant). The overall AQI is the maximum
    sub-index across the pollutants that have valid values.
    """
    subs = {p: compute_aqi(p, v) for p, v in readings.items() if p in CPCB_BREAKPOINTS}
    subs = {p: s for p, s in subs.items() if s is not None}
    if not subs:
        return None, None
    prominent = max(subs, key=subs.get)
    return subs[prominent], prominent


def aqi_category(aqi):
    """Return (category_name, colour) for an AQI value."""
    if aqi is None:
        return "No data", "#9ca3af"
    for upper, name, colour in CATEGORIES:
        if aqi <= upper:
            return name, colour
    return "Severe", "#8b1a1a"
