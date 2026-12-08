"""Live flood-risk & river-discharge service using Open-Meteo GloFAS Flood + Weather APIs."""

from __future__ import annotations

import time
from datetime import datetime, timezone
from typing import Any

import httpx

_CACHE: dict[str, tuple[float, dict[str, Any]]] = {}
_CACHE_TTL_SECONDS = 600.0

INDIA_WATCHPOINTS: list[dict[str, Any]] = [
    {"id": "wp-assam-nagaon", "state": "Assam", "district": "Nagaon", "river": "Brahmaputra / Kopili", "lat": 26.35, "lon": 92.68},
    {"id": "wp-assam-dibrugarh", "state": "Assam", "district": "Dibrugarh", "river": "Brahmaputra", "lat": 27.47, "lon": 94.91},
    {"id": "wp-bihar-supaul", "state": "Bihar", "district": "Supaul", "river": "Kosi", "lat": 26.12, "lon": 86.60},
    {"id": "wp-bihar-patna", "state": "Bihar", "district": "Patna", "river": "Ganga / Gandak", "lat": 25.61, "lon": 85.14},
    {"id": "wp-punjab-firozpur", "state": "Punjab", "district": "Firozpur", "river": "Sutlej", "lat": 30.93, "lon": 74.61},
    {"id": "wp-haryana-karnal", "state": "Haryana", "district": "Karnal", "river": "Yamuna", "lat": 29.69, "lon": 76.99},
    {"id": "wp-up-gorakhpur", "state": "Uttar Pradesh", "district": "Gorakhpur", "river": "Rapti / Ghaghara", "lat": 26.76, "lon": 83.37},
    {"id": "wp-wb-malda", "state": "West Bengal", "district": "Malda", "river": "Ganga / Mahananda", "lat": 25.01, "lon": 88.14},
    {"id": "wp-kerala-kuttanad", "state": "Kerala", "district": "Alappuzha", "river": "Pamba", "lat": 9.45, "lon": 76.43},
    {"id": "wp-odisha-cuttack", "state": "Odisha", "district": "Cuttack", "river": "Mahanadi", "lat": 20.46, "lon": 85.88},
]


def _classify_risk(
    river_discharge_m3s: float | None,
    discharge_peak_7d_m3s: float | None,
    rain_24h_mm: float | None,
    rain_72h_mm: float | None,
) -> tuple[str, str]:
    """Classify flood risk from live river discharge and rainfall accumulation."""
    r24 = rain_24h_mm or 0.0
    r72 = rain_72h_mm or 0.0
    q_now = river_discharge_m3s or 0.0
    q_peak = discharge_peak_7d_m3s or q_now

    if r24 >= 115.0 or r72 >= 200.0 or q_now >= 3000.0 or q_peak >= 3500.0:
        return "High", "Heavy rainfall or high river discharge detected"
    if r24 >= 45.0 or r72 >= 90.0 or q_now >= 1200.0 or q_peak >= 1600.0:
        return "Elevated", "Moderate-to-heavy rain or rising river flow"
    return "Normal", "River flow and rainfall within normal range"


def check_live_flood_point(
    lat: float,
    lon: float,
    label: str | None = None,
    timeout_s: float = 6.0,
) -> dict[str, Any]:
    """Fetch live GloFAS river discharge and rainfall for a coordinate with 10-min cache."""
    cache_key = f"{lat:.2f},{lon:.2f}"
    now = time.time()
    cached = _CACHE.get(cache_key)
    if cached and (now - cached[0]) < _CACHE_TTL_SECONDS:
        result = dict(cached[1])
        if label:
            result["label"] = label
        result["cached"] = True
        return result

    fetched_at = datetime.now(timezone.utc).isoformat()
    river_discharge: float | None = None
    discharge_mean: float | None = None
    discharge_peak_7d: float | None = None
    rain_24h: float | None = None
    rain_72h: float | None = None
    live_reachable = False
    errors: list[str] = []

    try:
        with httpx.Client(timeout=timeout_s) as client:
            flood_resp = client.get(
                "https://flood-api.open-meteo.com/v1/flood",
                params={
                    "latitude": round(lat, 4),
                    "longitude": round(lon, 4),
                    "daily": "river_discharge,river_discharge_mean,river_discharge_max",
                    "forecast_days": 7,
                },
            )
            if flood_resp.status_code == 200:
                daily = flood_resp.json().get("daily") or {}
                q_vals = [v for v in (daily.get("river_discharge") or []) if isinstance(v, (int, float))]
                q_means = [v for v in (daily.get("river_discharge_mean") or []) if isinstance(v, (int, float))]
                q_maxs = [v for v in (daily.get("river_discharge_max") or []) if isinstance(v, (int, float))]
                if q_vals:
                    river_discharge = round(float(q_vals[0]), 2)
                    discharge_peak_7d = round(float(max(q_maxs or q_vals)), 2)
                if q_means:
                    discharge_mean = round(float(q_means[0]), 2)
                live_reachable = True
            else:
                errors.append(f"flood_api_status_{flood_resp.status_code}")

            wx_resp = client.get(
                "https://api.open-meteo.com/v1/forecast",
                params={
                    "latitude": round(lat, 4),
                    "longitude": round(lon, 4),
                    "daily": "precipitation_sum",
                    "forecast_days": 3,
                    "timezone": "Asia/Kolkata",
                },
            )
            if wx_resp.status_code == 200:
                wx_daily = wx_resp.json().get("daily") or {}
                p_vals = [float(v) for v in (wx_daily.get("precipitation_sum") or []) if isinstance(v, (int, float))]
                if p_vals:
                    rain_24h = round(p_vals[0], 1)
                    rain_72h = round(sum(p_vals[:3]), 1)
                live_reachable = True
            else:
                errors.append(f"weather_api_status_{wx_resp.status_code}")
    except Exception as exc:
        errors.append(str(exc)[:140])

    risk_level, risk_reason = _classify_risk(river_discharge, discharge_peak_7d, rain_24h, rain_72h)
    payload: dict[str, Any] = {
        "label": label or f"{lat:.3f}, {lon:.3f}",
        "latitude": round(lat, 4),
        "longitude": round(lon, 4),
        "live_available": live_reachable,
        "source": "Open-Meteo GloFAS + Weather" if live_reachable else "Offline (live feed unreachable)",
        "fetched_at": fetched_at,
        "river_discharge_m3s": river_discharge,
        "river_discharge_mean_m3s": discharge_mean,
        "river_discharge_peak_7d_m3s": discharge_peak_7d,
        "rain_24h_mm": rain_24h,
        "rain_72h_mm": rain_72h,
        "risk_level": risk_level if live_reachable else "Unknown",
        "risk_reason": risk_reason if live_reachable else "Could not reach live weather/river feed",
        "errors": errors,
        "cached": False,
    }
    if live_reachable:
        _CACHE[cache_key] = (now, payload)
    return payload


def get_india_live_watch(max_points: int = 10) -> dict[str, Any]:
    """Query live flood status across key Indian flood-prone states/basins."""
    items: list[dict[str, Any]] = []
    for wp in INDIA_WATCHPOINTS[:max_points]:
        res = check_live_flood_point(
            lat=wp["lat"],
            lon=wp["lon"],
            label=f"{wp['district']}, {wp['state']}",
            timeout_s=4.5,
        )
        items.append({**wp, **res})
    live_count = sum(1 for it in items if it.get("live_available"))
    elevated_or_high = [it for it in items if it.get("risk_level") in ("Elevated", "High")]
    return {
        "items": items,
        "total": len(items),
        "live_connected": live_count > 0,
        "elevated_count": len(elevated_or_high),
        "fetched_at": datetime.now(timezone.utc).isoformat(),
    }
