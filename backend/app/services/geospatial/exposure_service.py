"""Population and infrastructure exposure intersection service (Shapely polygon/bbox, never fabricates counts)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from shapely.geometry import box, mapping, shape
from shapely.geometry.base import BaseGeometry

from backend.app.core.config import settings


def _estimate_worldpop_population(aoi_geom: BaseGeometry) -> dict[str, Any]:
    """Sum WorldPop India population raster inside AOI polygon if mounted."""
    wp_dir = settings.external_data_dir / "worldpop"
    wp_path = next(
        (
            p
            for p in (
                wp_dir / "ind_ppp_2020_constrained.tif",
                wp_dir / "ind_ppp_2020_1km_Aggregated_UNadj.tif",
            )
            if settings.safe_exists(p)
        ),
        None,
    )
    if wp_path is None:
        return {"available": False, "population_estimate": None, "method": None}
    try:
        import numpy as np
        import rasterio
        from rasterio.mask import mask as rio_mask

        with rasterio.open(wp_path) as src:
            geom_geojson = [mapping(aoi_geom)]
            out_img, _ = rio_mask(src, geom_geojson, crop=True, filled=False)
            band = out_img[0]
            if np.ma.isMaskedArray(band):
                valid = band.compressed()
            else:
                valid = band.ravel()
            valid = valid[np.isfinite(valid) & (valid >= 0.0) & (valid < 1e6)]
            pop_total = int(round(float(np.sum(valid)))) if valid.size > 0 else 0
            method_name = (
                "worldpop_2020_constrained_100m_raster"
                if "constrained" in wp_path.name
                else "worldpop_2020_unadj_1km_raster"
            )
            return {
                "available": True,
                "population_estimate": pop_total,
                "method": method_name,
                "dataset": wp_path.name,
            }
    except Exception:
        return {"available": False, "population_estimate": None, "method": None}


def analyze_exposure(
    flood_bbox: list[float],
    exposure_geojson_path: Path | None = None,
    flood_geometry: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Intersect flood polygon or bounding box with an optional local GeoJSON exposure dataset."""
    aoi_geom: BaseGeometry | None = None
    method = "coarse_bbox_screening"
    if flood_geometry:
        aoi_geom = shape(flood_geometry)
        method = "shapely_polygon_intersection"
    elif len(flood_bbox) == 4:
        aoi_geom = box(float(flood_bbox[0]), float(flood_bbox[1]), float(flood_bbox[2]), float(flood_bbox[3]))
        method = "coarse_bbox_screening"

    if aoi_geom is None or aoi_geom.is_empty:
        return {
            "status": "invalid_aoi",
            "method": method,
            "dataset_provenance": None,
            "reason": "A valid 4-element [minLon, minLat, maxLon, maxLat] scene bbox or drawn AOI polygon is required.",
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
            "method": method,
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
        geom_raw = feat.get("geometry")
        if not geom_raw:
            continue
        try:
            feat_geom = shape(geom_raw)
        except Exception:
            continue
        if feat_geom.is_empty:
            continue

        if aoi_geom.intersects(feat_geom):
            props = feat.get("properties") or {}
            if "population" in props and isinstance(props["population"], (int, float)):
                pop_sum += int(props["population"])
                has_pop_field = True
            minx, miny, maxx, maxy = feat_geom.bounds
            affected.append(
                {
                    "name": props.get("name") or props.get("shapeName") or "Unnamed feature",
                    "category": props.get("category") or props.get("featurecla") or feat_geom.geom_type,
                    "bbox": [round(minx, 6), round(miny, 6), round(maxx, 6), round(maxy, 6)],
                }
            )

    wp = _estimate_worldpop_population(aoi_geom)
    final_pop = pop_sum if has_pop_field else wp["population_estimate"]
    pop_available = has_pop_field or wp["available"]

    limitations = [
        "Do not treat intersecting roads or settlements as verified damage or road passability.",
    ]
    if wp["available"] and not has_pop_field:
        limitations.append("Population sum derived from WorldPop 2020 constrained 100m India raster within AOI bounds; reflects baseline residents, not verified casualties.")
    if method == "coarse_bbox_screening":
        limitations.insert(
            0,
            "Bounding-box screening only (not exact polygon intersection); verify structures on high-resolution imagery.",
        )
    else:
        limitations.insert(
            0,
            "Exact Shapely geometry intersection on AOI polygon; verify affected features against ground reports.",
        )

    return {
        "status": "completed",
        "method": method,
        "dataset_provenance": str(exposure_geojson_path.name),
        "affected_count": len(affected),
        "population_field_available": pop_available,
        "population_method": wp["method"] if (wp["available"] and not has_pop_field) else ("geojson_attribute" if has_pop_field else None),
        "population_estimate": final_pop,
        "affected_features": affected[:50],
        "limitations": limitations,
    }
