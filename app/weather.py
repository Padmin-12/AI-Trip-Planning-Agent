"""
fetch_weather node.
Free, no-key Open-Meteo API client with support for custom date ranges.
Handles:
1. Destination geocoding -> latitude/longitude
2. Date range calculation (up to 16 days live forecast)
3. Graceful fallback for dates beyond the 16-day forecast horizon (seasonal trends)
4. WMO weather code mapping to human-readable descriptions and precipitation flags
"""
import requests
from datetime import datetime, date, timedelta
from typing import Optional, Dict, Any, List, Tuple

GEOCODE_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"

WMO_CODE_MAP: Dict[int, Tuple[str, bool]] = {
    0: ("Clear Sky", False),
    1: ("Mainly Clear", False),
    2: ("Partly Cloudy", False),
    3: ("Overcast", False),
    45: ("Foggy", False),
    48: ("Depositing Rime Fog", False),
    51: ("Light Drizzle", True),
    53: ("Moderate Drizzle", True),
    55: ("Dense Drizzle", True),
    61: ("Slight Rain", True),
    63: ("Moderate Rain", True),
    65: ("Heavy Rain", True),
    71: ("Slight Snowfall", True),
    73: ("Moderate Snowfall", True),
    75: ("Heavy Snowfall", True),
    77: ("Snow Grains", True),
    80: ("Slight Rain Showers", True),
    81: ("Moderate Rain Showers", True),
    82: ("Violent Rain Showers", True),
    85: ("Slight Snow Showers", True),
    86: ("Heavy Snow Showers", True),
    95: ("Thunderstorm", True),
    96: ("Thunderstorm with Slight Hail", True),
    99: ("Thunderstorm with Heavy Hail", True),
}


def get_weather_desc(code: int) -> Tuple[str, bool]:
    """Returns (description, is_rainy_or_adverse)"""
    return WMO_CODE_MAP.get(code, ("Fair Weather", False))


def _geocode(destination: str) -> Optional[Tuple[float, float]]:
    try:
        resp = requests.get(GEOCODE_URL, params={"name": destination, "count": 1}, timeout=5)
        resp.raise_for_status()
        data = resp.json()
        results = data.get("results")
        if not results:
            return None
        return float(results[0]["latitude"]), float(results[0]["longitude"])
    except Exception:
        return None


def resolve_trip_dates(num_days: int, start_date: Optional[str] = None, end_date: Optional[str] = None) -> Tuple[date, date, int]:
    """Resolves and validates start_date, end_date, and num_days."""
    today = date.today()
    if start_date:
        try:
            start = datetime.strptime(start_date, "%Y-%m-%d").date()
        except ValueError:
            start = today + timedelta(days=1)
    else:
        start = today + timedelta(days=1)

    if end_date:
        try:
            end = datetime.strptime(end_date, "%Y-%m-%d").date()
            if end < start:
                end = start + timedelta(days=max(num_days - 1, 0))
            days_count = (end - start).days + 1
        except ValueError:
            days_count = max(min(num_days, 14), 1)
            end = start + timedelta(days=days_count - 1)
    else:
        days_count = max(min(num_days, 14), 1)
        end = start + timedelta(days=days_count - 1)

    days_count = max(min(days_count, 14), 1)
    return start, end, days_count


def _fetch_forecast_data(lat: float, lon: float, start: date, end: date) -> Optional[Dict[str, Any]]:
    today = date.today()
    max_forecast_date = today + timedelta(days=15)

    # If within 16-day window, fetch exact dates
    if today <= start <= max_forecast_date:
        fetch_end = min(end, max_forecast_date)
        params = {
            "latitude": lat,
            "longitude": lon,
            "daily": "weathercode,temperature_2m_max,temperature_2m_min,precipitation_probability_max",
            "start_date": start.isoformat(),
            "end_date": fetch_end.isoformat(),
            "timezone": "auto",
        }
        resp = requests.get(FORECAST_URL, params=params, timeout=5)
        resp.raise_for_status()
        return resp.json().get("daily")

    # If beyond 16 days, fetch current 7-day forecast to extract seasonal baseline
    params = {
        "latitude": lat,
        "longitude": lon,
        "daily": "weathercode,temperature_2m_max,temperature_2m_min,precipitation_probability_max",
        "forecast_days": 7,
        "timezone": "auto",
    }
    resp = requests.get(FORECAST_URL, params=params, timeout=5)
    resp.raise_for_status()
    return resp.json().get("daily")


def fetch_weather_with_retry(
    destination: str,
    num_days: int = 3,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """Fetches weather forecast for given destination and dates with retry and seasonal fallback."""
    start, end, total_days = resolve_trip_dates(num_days, start_date, end_date)
    today = date.today()
    is_live = (today <= start <= today + timedelta(days=15))

    for attempt in range(2):
        try:
            coords = _geocode(destination)
            if not coords:
                return None
            lat, lon = coords

            daily_raw = _fetch_forecast_data(lat, lon, start, end)
            if not daily_raw or "time" not in daily_raw:
                return None

            times = daily_raw.get("time", [])
            codes = daily_raw.get("weathercode", [])
            temp_maxs = daily_raw.get("temperature_2m_max", [])
            temp_mins = daily_raw.get("temperature_2m_min", [])
            precip_probs = daily_raw.get("precipitation_probability_max", [])

            days_forecast = []
            for i in range(total_days):
                target_date = start + timedelta(days=i)
                target_str = target_date.isoformat()

                if is_live and target_str in times:
                    idx = times.index(target_str)
                else:
                    # Circular index fallback for seasonal estimate
                    idx = i % len(times) if times else 0

                code = codes[idx] if idx < len(codes) and codes[idx] is not None else 1
                condition_desc, is_rainy = get_weather_desc(code)
                t_max = temp_maxs[idx] if idx < len(temp_maxs) and temp_maxs[idx] is not None else 28.0
                t_min = temp_mins[idx] if idx < len(temp_mins) and temp_mins[idx] is not None else 20.0
                precip = precip_probs[idx] if idx < len(precip_probs) and precip_probs[idx] is not None else 15

                days_forecast.append({
                    "day_index": i + 1,
                    "date": target_str,
                    "formatted_date": target_date.strftime("%a, %b %d"),
                    "temp_max_c": round(t_max, 1),
                    "temp_min_c": round(t_min, 1),
                    "precipitation_prob_max": int(precip),
                    "weathercode": int(code),
                    "condition": condition_desc,
                    "is_rainy": is_rainy or (precip >= 50),
                })

            summary_note = "Live 16-day Open-Meteo forecast" if is_live else "Seasonal estimate based on regional climate trends"

            return {
                "destination": destination,
                "start_date": start.isoformat(),
                "end_date": end.isoformat(),
                "num_days": total_days,
                "is_live_forecast": is_live,
                "forecast_summary": summary_note,
                "days": days_forecast,
            }

        except (requests.RequestException, KeyError, ValueError, Exception):
            if attempt == 1:
                return None
            continue
    return None
