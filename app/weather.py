"""
fetch_weather node.
Free, no-key Open-Meteo. Two calls: geocode destination -> lat/lon, then daily forecast.
Contract: on any failure after one retry, return None. Never raise. Caller decides fallback behavior.
"""
import requests

GEOCODE_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"


def _geocode(destination: str):
    resp = requests.get(GEOCODE_URL, params={"name": destination, "count": 1}, timeout=5)
    resp.raise_for_status()
    data = resp.json()
    results = data.get("results")
    if not results:
        return None
    return results[0]["latitude"], results[0]["longitude"]


def _forecast(lat: float, lon: float, num_days: int):
    resp = requests.get(
        FORECAST_URL,
        params={
            "latitude": lat,
            "longitude": lon,
            "daily": "weathercode,temperature_2m_max,temperature_2m_min,precipitation_probability_max",
            "forecast_days": min(max(num_days, 1), 16),  # Open-Meteo free tier caps at 16
            "timezone": "auto",
        },
        timeout=5,
    )
    resp.raise_for_status()
    return resp.json().get("daily")


def fetch_weather_with_retry(destination: str, num_days: int):
    """Try once, retry once on failure, then give up and return None (soft fail)."""
    for attempt in range(2):
        try:
            coords = _geocode(destination)
            if coords is None:
                return None
            lat, lon = coords
            daily = _forecast(lat, lon, num_days)
            return daily
        except (requests.RequestException, KeyError, ValueError):
            if attempt == 1:
                return None
            continue
    return None
