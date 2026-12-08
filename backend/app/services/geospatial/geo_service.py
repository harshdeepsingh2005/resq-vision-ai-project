"""Offline geospatial inspection: GeoJSON, GeoPackage, GeoTIFF IFD, CRS, and intersections."""

from __future__ import annotations

import json
import math
import sqlite3
from pathlib import Path
from typing import Any

from PIL import Image


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Compute great-circle distance in kilometres on WGS84 sphere approximation."""
    r_km = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lam = math.radians(lon2 - lon1)
    a = math.sin(d_phi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(d_lam / 2) ** 2
    return round(2 * r_km * math.atan2(math.sqrt(a), math.sqrt(1 - a)), 3)


def bbox_intersects(a: list[float], b: list[float]) -> bool:
    """Return True if two [minx, miny, maxx, maxy] bounding boxes overlap."""
    if len(a) != 4 or len(b) != 4:
        return False
    return not (a[2] < b[0] or a[0] > b[2] or a[3] < b[1] or a[1] > b[3])


def _ring_area_km2(ring: list[list[float]]) -> float:
    """Approximate polygon ring area in km^2 using local equirectangular projection."""
    if len(ring) < 3:
        return 0.0
    mean_lat = sum(pt[1] for pt in ring) / len(ring)
    km_per_deg_lat = 111.32
    km_per_deg_lon = 111.32 * math.cos(math.radians(mean_lat))
    pts = [(pt[0] * km_per_deg_lon, pt[1] * km_per_deg_lat) for pt in ring]
    area = 0.0
    for i in range(len(pts)):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % len(pts)]
        area += x1 * y2 - x2 * y1
    return abs(area) / 2.0


def parse_geojson_summary(raw_text: str) -> dict[str, Any]:
    """Parse GeoJSON and compute feature count, geometry types, bbox, and total polygon area."""
    data = json.loads(raw_text)
    features = data.get("features", []) if data.get("type") == "FeatureCollection" else [data]
    geom_types: set[str] = set()
    xs: list[float] = []
    ys: list[float] = []
    total_area_km2 = 0.0

    def _collect_coords(coords: Any) -> None:
        if isinstance(coords, list) and coords:
            if isinstance(coords[0], (int, float)):
                xs.append(float(coords[0]))
                ys.append(float(coords[1]))
            else:
                for sub in coords:
                    _collect_coords(sub)

    for feat in features:
        geom = feat.get("geometry") if feat.get("type") == "Feature" else feat
        if not geom:
            continue
        gtype = geom.get("type", "Unknown")
        geom_types.add(gtype)
        coords = geom.get("coordinates", [])
        _collect_coords(coords)
        if gtype == "Polygon" and coords:
            total_area_km2 += _ring_area_km2(coords[0])
        elif gtype == "MultiPolygon" and coords:
            for poly in coords:
                if poly:
                    total_area_km2 += _ring_area_km2(poly[0])

    bbox = [min(xs), min(ys), max(xs), max(ys)] if xs and ys else []
    return {
        "feature_count": len(features),
        "geometry_types": sorted(geom_types),
        "bbox": [round(v, 6) for v in bbox],
        "approx_polygon_area_km2": round(total_area_km2, 4),
        "crs": "EPSG:4326",
    }


def inspect_geopackage(gpkg_path: Path) -> dict[str, Any]:
    """Read OGC GeoPackage tables and SRS metadata via standard sqlite3."""
    conn = sqlite3.connect(str(gpkg_path))
    try:
        cur = conn.cursor()
        cur.execute("SELECT table_name, data_type, srs_id, min_x, min_y, max_x, max_y FROM gpkg_contents")
        rows = cur.fetchall()
        layers = [
            {
                "table_name": r[0],
                "data_type": r[1],
                "srs_id": r[2],
                "bbox": [r[3], r[4], r[5], r[6]] if r[3] is not None else [],
            }
            for r in rows
        ]
        return {"layer_count": len(layers), "layers": layers}
    except sqlite3.Error as exc:
        return {"error": str(exc), "layer_count": 0, "layers": []}
    finally:
        conn.close()


def inspect_tiff_metadata(image_path: Path) -> dict[str, Any]:
    """Inspect GeoTIFF IFD tags (ModelPixelScale, ModelTiepoint, GeoKeyDirectory) if present."""
    with Image.open(image_path) as img:
        tags = getattr(img, "tag_v2", {}) or {}
        pixel_scale = tags.get(33550)
        tiepoint = tags.get(33922)
        geokeys = tags.get(34735)
        is_georeferenced = any(v is not None for v in (pixel_scale, tiepoint, geokeys))
        return {
            "format": img.format,
            "width": img.width,
            "height": img.height,
            "is_georeferenced": is_georeferenced,
            "pixel_scale": list(pixel_scale) if pixel_scale else None,
            "tiepoint": list(tiepoint) if tiepoint else None,
        }


def summarize_geospatial_context(
    latitude: float | None,
    longitude: float | None,
    verification_status: str,
    resources: list[dict[str, Any]],
    layers: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Compute straight-line distances and layer intersections for verified coordinates."""
    if latitude is None or longitude is None:
        return {
            "status": "skipped",
            "reason": "No coordinates supplied for incident.",
            "crs": "EPSG:4326",
            "distances_km": [],
            "intersecting_layers": [],
            "limitations": ["Spatial analysis skipped; add verified coordinates to enable."],
        }

    if verification_status == "unverified":
        return {
            "status": "needs_review",
            "reason": "Coordinates are marked unverified; spatial outputs require confirmation.",
            "crs": "EPSG:4326",
            "incident_point": {"latitude": latitude, "longitude": longitude},
            "distances_km": [],
            "intersecting_layers": [],
            "limitations": [
                "Straight-line distance omitted until location_verification_status is confirmed.",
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
                    "status": res.get("status", "unverified"),
                    "straight_line_km": haversine_km(
                        latitude, longitude, float(res["latitude"]), float(res["longitude"])
                    ),
                    "note": "Straight-line distance only; candidate route requires human verification.",
                }
            )

    point_bbox = [longitude, latitude, longitude, latitude]
    intersecting = []
    for layer in layers or []:
        bbox = layer.get("bbox", [])
        if bbox_intersects(point_bbox, bbox):
            intersecting.append({"layer_id": layer["id"], "name": layer["name"], "crs": layer.get("crs", "EPSG:4326")})

    from backend.app.services.geospatial.india_gis_service import query_india_spatial_context

    india_context = query_india_spatial_context(latitude=latitude, longitude=longitude)

    return {
        "status": "completed",
        "crs": "EPSG:4326",
        "incident_point": {"latitude": latitude, "longitude": longitude},
        "distances_km": sorted(distances, key=lambda d: d["straight_line_km"]),
        "intersecting_layers": intersecting,
        "india_context": india_context,
        "limitations": [
            "Straight-line WGS84 distances do not account for flooded roads, bridge damage, or terrain."
        ],
    }
