"""Pobieranie prognozy pogody z Open-Meteo (bez klucza API)."""

from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

GEOCODE_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
USER_AGENT = "PrognozaPogody/1.0"

WEATHER_CODES = {
    0: "bezchmurnie",
    1: "przeważnie bezchmurnie",
    2: "częściowe zachmurzenie",
    3: "pochmurno",
    45: "mgła",
    48: "mgła osadzająca szadź",
    51: "lekka mżawka",
    53: "mżawka",
    55: "gęsta mżawka",
    56: "marznąca mżawka",
    57: "gęsta marznąca mżawka",
    61: "słaby deszcz",
    63: "deszcz",
    65: "ulewa",
    66: "marznący deszcz",
    67: "silny marznący deszcz",
    71: "słaby śnieg",
    73: "śnieg",
    75: "silny śnieg",
    77: "ziarna śniegu",
    80: "słabe przelotne opady",
    81: "przelotne opady",
    82: "gwałtowne przelotne opady",
    85: "słabe opady śniegu",
    86: "silne opady śniegu",
    95: "burza",
    96: "burza z lekkim gradem",
    99: "burza z gradem",
}


class WeatherError(Exception):
    """Błąd podczas wyszukiwania miasta albo pobierania prognozy."""


def _get_json(url: str, params: dict[str, Any]) -> dict[str, Any]:
    query = urllib.parse.urlencode(params)
    request = urllib.request.Request(
        f"{url}?{query}",
        headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            payload = response.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        raise WeatherError(f"Serwer pogody zwrócił błąd HTTP {exc.code}.") from exc
    except urllib.error.URLError as exc:
        raise WeatherError("Nie udało się połączyć z serwisem pogodowym.") from exc

    try:
        data = json.loads(payload)
    except json.JSONDecodeError as exc:
        raise WeatherError("Serwis pogodowy zwrócił niepoprawne dane.") from exc

    if not isinstance(data, dict):
        raise WeatherError("Serwis pogodowy zwrócił nieoczekiwany format danych.")
    return data


def find_city(name: str) -> dict[str, Any]:
    city = name.strip()
    if not city:
        raise WeatherError("Podaj nazwę miasta.")

    data = _get_json(
        GEOCODE_URL,
        {"name": city, "count": 1, "language": "pl", "format": "json"},
    )
    results = data.get("results") or []
    if not results:
        raise WeatherError(f'Nie znaleziono miasta "{city}".')

    place = results[0]
    return {
        "name": place.get("name") or city,
        "country": place.get("country") or "",
        "admin": place.get("admin1") or "",
        "latitude": place["latitude"],
        "longitude": place["longitude"],
        "timezone": place.get("timezone") or "auto",
    }


def fetch_forecast(place: dict[str, Any], days: int = 7) -> dict[str, Any]:
    data = _get_json(
        FORECAST_URL,
        {
            "latitude": place["latitude"],
            "longitude": place["longitude"],
            "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_sum,wind_speed_10m_max",
            "timezone": place.get("timezone") or "auto",
            "forecast_days": days,
        },
    )
    daily = data.get("daily")
    if not daily or not daily.get("time"):
        raise WeatherError("Brak danych prognozy dla wybranego miasta.")
    return daily


def describe_weather(code: int | None) -> str:
    if code is None:
        return "brak danych"
    return WEATHER_CODES.get(int(code), f"kod pogody {code}")


def format_forecast(place: dict[str, Any], daily: dict[str, Any]) -> str:
    location = place["name"]
    extras = [part for part in (place.get("admin"), place.get("country")) if part]
    if extras:
        location = f"{location} ({', '.join(extras)})"

    lines = [f"Prognoza pogody dla: {location}", ""]
    times = daily["time"]
    for index, day in enumerate(times):
        description = describe_weather(_value(daily, "weather_code", index))
        t_min = _format_number(_value(daily, "temperature_2m_min", index), "°C")
        t_max = _format_number(_value(daily, "temperature_2m_max", index), "°C")
        rain = _format_number(_value(daily, "precipitation_sum", index), " mm")
        wind = _format_number(_value(daily, "wind_speed_10m_max", index), " km/h")
        lines.append(
            f"{day}: {description}, {t_min} .. {t_max}, opady {rain}, wiatr {wind}"
        )
    return "\n".join(lines)


def location_label(place: dict[str, Any]) -> str:
    location = place["name"]
    extras = [part for part in (place.get("admin"), place.get("country")) if part]
    if extras:
        return f"{location} ({', '.join(extras)})"
    return location


def get_forecast(city: str, days: int = 7) -> dict[str, Any]:
    place = find_city(city)
    daily = fetch_forecast(place, days=days)
    rows = []
    for index, day in enumerate(daily["time"]):
        rows.append(
            {
                "date": day,
                "description": describe_weather(_value(daily, "weather_code", index)),
                "t_min": _value(daily, "temperature_2m_min", index),
                "t_max": _value(daily, "temperature_2m_max", index),
                "precipitation": _value(daily, "precipitation_sum", index),
                "wind": _value(daily, "wind_speed_10m_max", index),
            }
        )
    return {"place": place, "location": location_label(place), "days": rows}


def get_forecast_text(city: str, days: int = 7) -> str:
    place = find_city(city)
    daily = fetch_forecast(place, days=days)
    return format_forecast(place, daily)


def _value(daily: dict[str, Any], key: str, index: int) -> Any:
    values = daily.get(key) or []
    if index >= len(values):
        return None
    return values[index]


def _format_number(value: Any, suffix: str) -> str:
    if value is None:
        return "brak"
    return f"{value:g}{suffix}"
