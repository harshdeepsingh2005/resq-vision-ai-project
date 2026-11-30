"""Conservative geospatial calculations using only verified coordinates."""

from __future__ import annotations

import math
from typing import Any


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Compute great-circle distance in kilometres on WGS84 sphere approximation."""
    r_km = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lam = math.radians(lon2 - lon1)
    a = math.sin(d_phi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(d_lam / 2) ** 2
    return round(2 * r_km * math.atan2(math.sqrt(a), math.sqrt(1 - a)), 3)


def summarize_geospatial_context(
    latitude: float | None,
    longitude: float | None,
    verification_status: str,
    resources: list[dict[str, Any]],
) -> dict[str, Any]:
    """Compute straight-line distances only when coordinates are present and verified."""
    if latitude is None or longitude is None:
        return {
            "status": "skipped",
            "reason": "No coordinates supplied for incident.",
            "crs": "EPSG:4326",
            "distances_km": [],
            "limitations": ["Spatial analysis skipped; add verified coordinates to enable."],
        }

    if verification_status == "unverified":
        return {
            "status": "needs_review",
            "reason": "Coordinates are marked unverified; spatial outputs require confirmation.",
            "crs": "EPSG:4326",
            "incident_point": {"latitude": latitude, "longitude": longitude},
            "distances_km": [],
            "limitations": [
                "Straight-line distance omitted or provisional until location_verification_status is confirmed.",
                "No road-network passability or route safety is implied.",
            ],
        }

    distances = []
    for res in resources:
        if res.get("latitude") is not None and res.get("longitude") is not None:
            distances.append(
                {
                    "resource_id": res["id"],
                    "resource_name": res["name"],
                    "straight_line_km": haversine_km(
                        latitude, longitude, float(res["latitude"]), float(res["longitude"])
                    ),
                    "note": "Straight-line distance only; candidate route requires human verification.",
                }
            )

    return {
        "status": "completed",
        "crs": "EPSG:4326",
        "incident_point": {"latitude": latitude, "longitude": longitude},
        "distances_km": sorted(distances, key=lambda d: d["straight_line_km"]),
        "limitations": [
            "Straight-line WGS84 distances do not account for flooded roads, bridge damage, or terrain."
        ],
    }

