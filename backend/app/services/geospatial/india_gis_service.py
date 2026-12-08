"""Deterministic pan-India geospatial context queries (States, Districts, Rivers, Settlements)."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

import geopandas as gpd
from shapely.geometry import Point, box, shape
from shapely.geometry.base import BaseGeometry

from backend.app.core.config import settings

# India NSF LCC (EPSG:7755) for accurate planar distance / area across India
INDIA_METRIC_CRS = "EPSG:7755"


@lru_cache(maxsize=4)
def _load_gdf(path_str: str) -> gpd.GeoDataFrame | None:
    path = Path(path_str)
    if not path.exists():
        return None
    gdf = gpd.read_file(path)
    if gdf.crs is None:
        gdf = gdf.set_crs("EPSG:4326")
    return gdf


def clear_india_gis_cache() -> None:
    _load_gdf.cache_clear()


def get_india_gis_manifest(gis_dir: Path | None = None) -> dict[str, Any]:
    base = gis_dir or settings.india_gis_dir
    manifest_path = base / "sources_manifest.json"
    if manifest_path.exists():
        return json.loads(manifest_path.read_text(encoding="utf-8"))
    return {"crs": "EPSG:4326", "layers": []}


def list_india_states(gis_dir: Path | None = None) -> list[dict[str, Any]]:
    """Return sorted list of Indian States/UTs and their bounding boxes."""
    base = gis_dir or settings.india_gis_dir
    adm1 = _load_gdf(str(base / "india_states_adm1.geojson"))
    if adm1 is None or adm1.empty:
        return []
    items: list[dict[str, Any]] = []
    for _, row in adm1.iterrows():
        minx, miny, maxx, maxy = row.geometry.bounds
        items.append(
            {
                "name": str(row.get("shapeName", "")),
                "iso": str(row.get("shapeISO", "")),
                "shape_id": str(row.get("shapeID", "")),
                "bbox": [round(minx, 4), round(miny, 4), round(maxx, 4), round(maxy, 4)],
            }
        )
    return sorted(items, key=lambda x: x["name"])


def _geom_from_input(
    latitude: float | None = None,
    longitude: float | None = None,
    bbox: list[float] | None = None,
    geojson_geometry: dict[str, Any] | None = None,
) -> tuple[BaseGeometry | None, str]:
    if geojson_geometry:
        return shape(geojson_geometry), "shapely_polygon_intersection"
    if bbox and len(bbox) == 4:
        return box(bbox[0], bbox[1], bbox[2], bbox[3]), "shapely_bbox_intersection"
    if latitude is not None and longitude is not None:
        return Point(float(longitude), float(latitude)), "shapely_point_intersection"
    return None, "none"


def query_india_spatial_context(
    *,
    latitude: float | None = None,
    longitude: float | None = None,
    bbox: list[float] | None = None,
    geojson_geometry: dict[str, Any] | None = None,
    river_buffer_km: float = 35.0,
    settlement_buffer_km: float = 35.0,
    gis_dir: Path | None = None,
) -> dict[str, Any]:
    """Deterministically intersect coordinates/AOI against India States, Districts, Rivers, and Settlements."""
    geom, method = _geom_from_input(latitude, longitude, bbox, geojson_geometry)
    if geom is None or geom.is_empty:
        return {
            "status": "skipped",
            "method": method,
            "crs": "EPSG:4326",
            "states": [],
            "districts": [],
            "nearby_rivers": [],
            "nearby_settlements": [],
            "limitations": ["No valid coordinate, bounding box, or geometry provided."],
        }

    base = gis_dir or settings.india_gis_dir
    adm1 = _load_gdf(str(base / "india_states_adm1.geojson"))
    adm2 = _load_gdf(str(base / "india_districts_adm2.geojson"))
    rivers = _load_gdf(str(base / "india_rivers.geojson"))
    settlements = _load_gdf(str(base / "india_settlements.geojson"))

    if adm1 is None and adm2 is None and rivers is None:
        return {
            "status": "unavailable",
            "method": method,
            "crs": "EPSG:4326",
            "states": [],
            "districts": [],
            "nearby_rivers": [],
            "nearby_settlements": [],
            "limitations": ["India GIS layers are not present under ml/data/india_gis."],
        }

    query_gdf = gpd.GeoDataFrame(geometry=[geom], crs="EPSG:4326").to_crs(INDIA_METRIC_CRS)
    query_metric = query_gdf.geometry.iloc[0]

    states: list[str] = []
    if adm1 is not None and not adm1.empty:
        hits = adm1[adm1.geometry.intersects(geom)]
        states = sorted({str(n) for n in hits["shapeName"].dropna() if str(n).strip()})

    districts: list[str] = []
    if adm2 is not None and not adm2.empty:
        hits = adm2[adm2.geometry.intersects(geom)]
        districts = sorted({str(n) for n in hits["shapeName"].dropna() if str(n).strip()})

    nearby_rivers: list[dict[str, Any]] = []
    if rivers is not None and not rivers.empty:
        rivers_m = rivers.to_crs(INDIA_METRIC_CRS)
        dists_km = rivers_m.geometry.distance(query_metric) / 1000.0
        within = rivers[dists_km <= river_buffer_km].copy()
        within["distance_km"] = dists_km[dists_km <= river_buffer_km]
        for _, row in within.sort_values("distance_km").head(10).iterrows():
            r_name = row.get("name") or row.get("name_en") or "Unnamed river"
            nearby_rivers.append(
                {
                    "name": str(r_name),
                    "distance_km": round(float(row["distance_km"]), 2),
                    "intersects": bool(float(row["distance_km"]) == 0.0),
                    "source": "Natural Earth 1:10m Rivers",
                }
            )

    nearby_settlements: list[dict[str, Any]] = []
    if settlements is not None and not settlements.empty:
        sett_m = settlements.to_crs(INDIA_METRIC_CRS)
        dists_km = sett_m.geometry.distance(query_metric) / 1000.0
        within = settlements[dists_km <= settlement_buffer_km].copy()
        within["distance_km"] = dists_km[dists_km <= settlement_buffer_km]
        for _, row in within.sort_values("distance_km").head(15).iterrows():
            nearby_settlements.append(
                {
                    "name": str(row.get("name", "Unnamed settlement")),
                    "state_ref": str(row.get("adm1name", "")),
                    "distance_km": round(float(row["distance_km"]), 2),
                    "gazetteer_pop_max": int(row["pop_max"]) if row.get("pop_max") is not None else None,
                    "source": "Natural Earth 1:10m Populated Places (gazetteer point only)",
                }
            )

    return {
        "status": "completed",
        "method": method,
        "crs": "EPSG:4326",
        "metric_crs": INDIA_METRIC_CRS,
        "in_india_admin": bool(states or districts),
        "states": states,
        "districts": districts,
        "nearby_rivers": nearby_rivers,
        "nearby_settlements": nearby_settlements,
        "provenance": get_india_gis_manifest(base).get("layers", []),
        "limitations": [
            "District/State names derive from geoBoundaries IND ADM1/ADM2 (verify sensitive border alignments against Survey of India).",
            "Natural Earth 1:10m rivers/places omit minor tributaries and village-level settlements; gazetteer population is not exposed headcount.",
        ],
    }
