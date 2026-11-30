"""Population and infrastructure exposure intersection service (never fabricates counts)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from backend.app.services.geospatial.geo_service import bbox_intersects


def analyze_exposure(
    flood_bbox: list[float],
    exposure_geojson_path: Path | None = None,
) -> dict[str, Any]:
    """Intersect flood bounding box with an optional local GeoJSON exposure dataset."""
    if len(flood_bbox) != 4:
        return {
            "status": "invalid_aoi",
            "method": "geojson_bbox_intersection",
            "dataset_provenance": None,
            "reason": "A valid 4-element [minLon, minLat, maxLon, maxLat] scene bbox or drawn AOI is required.",
            "affected_features": [],
            "affected_count": None,
            "population_field_available": False,
            "population_estimate": None,
            "limitations": [
                "Select a satellite scene or draw a multi-vertex AOI polygon on the map before running exposure analysis."
            ],
        }

    if exposure_geojson_path is None or not exposure_geojson_path.exists():
        return {
            "status": "unavailable_no_dataset",
            "method": "geojson_bbox_intersection",
            "dataset_provenance": None,
            "reason": "No local population, building, road, or critical-infrastructure GeoJSON dataset is loaded.",
            "affected_features": [],
            "affected_count": None,
            "population_field_available": False,
            "population_estimate": None,
            "limitations": [
                "Exposure counts are omitted when supporting spatial datasets are absent.",
                "Never estimate casualties or population exposure from flood area alone.",
            ],
        }

    data = json.loads(exposure_geojson_path.read_text(encoding="utf-8"))
    features = data.get("features", [])
    affected: list[dict[str, Any]] = []
    pop_sum = 0
    has_pop_field = False

    for feat in features:
        geom = feat.get("geometry") or {}
        coords = geom.get("coordinates")
        if not coords:
            continue
        xs: list[float] = []
        ys: list[float] = []

        def _walk(c: Any) -> None:
            if isinstance(c, list) and c:
                if isinstance(c[0], (int, float)):
                    xs.append(float(c[0]))
                    ys.append(float(c[1]))
                else:
                    for sub in c:
                        _walk(sub)

        _walk(coords)
        if not xs or not ys:
            continue
        feat_bbox = [min(xs), min(ys), max(xs), max(ys)]
        if bbox_intersects(flood_bbox, feat_bbox):
            props = feat.get("properties") or {}
            if "population" in props and isinstance(props["population"], (int, float)):
                pop_sum += int(props["population"])
                has_pop_field = True
            affected.append({
                "name": props.get("name", "Unnamed feature"),
                "category": props.get("category", geom.get("type", "feature")),
                "bbox": feat_bbox,
            })

    return {
        "status": "completed",
        "method": "geojson_bbox_intersection",
        "dataset_provenance": str(exposure_geojson_path),
        "affected_count": len(affected),
        "population_field_available": has_pop_field,
        "population_estimate": pop_sum if has_pop_field else None,
        "affected_features": affected[:50],
        "limitations": [
            "Bounding-box intersection is a coarse screening check; verify individual structures on high-resolution imagery.",
            "Do not treat intersecting roads as safe or passable.",
        ],
    }

