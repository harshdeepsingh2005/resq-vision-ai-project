"""Multi-satellite catalogue, GeoTIFF affine extraction, and raster processing algorithms."""

from __future__ import annotations

import hashlib
import json
import math
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import tifffile
from PIL import Image
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.models.entities import RasterProcessingJob, RasterProduct, SatelliteScene
from backend.app.services.geospatial.geo_service import bbox_intersects


def _parse_epsg_from_geokeys(geokeys: Any) -> int | None:
    """Parse GeographicTypeGeoKey (2048) from GeoKeyDirectoryTag (34735)."""
    if not geokeys or len(geokeys) < 4:
        return None
    num_keys = int(geokeys[3])
    for i in range(num_keys):
        base = 4 + i * 4
        if base + 3 >= len(geokeys):
            break
        key_id, tiff_loc, _, val = int(geokeys[base]), int(geokeys[base + 1]), int(geokeys[base + 2]), int(geokeys[base + 3])
        if key_id == 2048 and tiff_loc == 0:
            return val
    return None


def _has_rotation_or_shear(page: Any) -> bool:
    """Return True if ModelTransformationTag (34264) specifies non-zero rotation/shear."""
    xform = page.tags.get("ModelTransformationTag")
    if xform is None or not getattr(xform, "value", None) or len(xform.value) < 8:
        return False
    vals = [float(v) for v in xform.value]
    return abs(vals[1]) > 1e-9 or abs(vals[4]) > 1e-9


def _extract_georef(tif_path: Path) -> dict[str, Any]:
    """Validate GeoTIFF CRS GeoKeys and extract full north-up affine transform (accounting for tiepoint I, J)."""
    with tifffile.TiffFile(str(tif_path)) as tif:
        page = tif.pages[0]
        shape = page.shape
        height, width = (shape[1], shape[2]) if len(shape) == 3 else (shape[0], shape[1])
        scale_tag = page.tags.get("ModelPixelScaleTag")
        tie_tag = page.tags.get("ModelTiepointTag")
        xform_tag = page.tags.get("ModelTransformationTag")
        geokey_tag = page.tags.get("GeoKeyDirectoryTag")
        epsg = _parse_epsg_from_geokeys(geokey_tag.value if geokey_tag else None)

        if _has_rotation_or_shear(page):
            return {
                "valid": False,
                "width": width,
                "height": height,
                "crs": f"EPSG:{epsg}" if epsg else "Unknown",
                "error": "rotated_or_sheared_grid_unsupported",
            }
        if epsg != 4326:
            return {
                "valid": False,
                "width": width,
                "height": height,
                "crs": f"EPSG:{epsg}" if epsg else "Unknown",
                "error": "unsupported_or_unknown_crs",
            }

        if scale_tag and tie_tag and len(scale_tag.value) >= 2 and len(tie_tag.value) >= 5:
            sx, sy = float(scale_tag.value[0]), float(scale_tag.value[1])
            if sx <= 0 or sy <= 0:
                return {"valid": False, "width": width, "height": height, "crs": "Unknown", "error": "invalid_pixel_scale"}
            tie_i, tie_j = float(tie_tag.value[0]), float(tie_tag.value[1])
            tie_x, tie_y = float(tie_tag.value[3]), float(tie_tag.value[4])
            lon_min = tie_x - tie_i * sx
            lat_max = tie_y + tie_j * sy
            affine = (sx, 0.0, lon_min, 0.0, -sy, lat_max)
            return {
                "valid": True,
                "width": width,
                "height": height,
                "crs": "EPSG:4326",
                "sx": sx,
                "sy": sy,
                "lon_min": lon_min,
                "lat_max": lat_max,
                "affine": affine,
            }

        if xform_tag and getattr(xform_tag, "value", None) and len(xform_tag.value) >= 8:
            vals = [float(v) for v in xform_tag.value]
            sx, sy = vals[0], -vals[5]
            if sx <= 0 or sy <= 0:
                return {"valid": False, "width": width, "height": height, "crs": "Unknown", "error": "invalid_pixel_scale"}
            lon_min, lat_max = vals[3], vals[7]
            affine = (vals[0], vals[1], vals[3], vals[4], vals[5], vals[7])
            return {
                "valid": True,
                "width": width,
                "height": height,
                "crs": "EPSG:4326",
                "sx": sx,
                "sy": sy,
                "lon_min": lon_min,
                "lat_max": lat_max,
                "affine": affine,
            }

        return {"valid": False, "width": width, "height": height, "crs": "Unknown", "error": "missing_georef_tags"}


def compute_geodesic_pixel_area_m2(tif_path: Path) -> dict[str, Any]:
    """Compute approximate WGS84 ellipsoidal pixel area in m^2 from GeoTIFF GeoKeys, tiepoint (I,J), and scale (EPSG:4326)."""
    geo = _extract_georef(tif_path)
    if not geo["valid"]:
        err = geo["error"]
        method = {
            "missing_georef_tags": "unverified_no_georef",
            "invalid_pixel_scale": "unverified_invalid_pixel_scale",
        }.get(err, err)
        return {
            "verified": False,
            "crs": geo["crs"],
            "pixel_area_m2": None,
            "method": method,
            "sx": None,
            "sy": None,
            "tiepoint_origin": None,
            "affine": None,
        }

    sx, sy = geo["sx"], geo["sy"]
    lon_min, lat_max = geo["lon_min"], geo["lat_max"]
    lat_min = lat_max - geo["height"] * sy
    lat_mid = (lat_min + lat_max) / 2.0

    # WGS84 ellipsoidal meridional and prime-vertical radii at mean latitude (approximate)
    a = 6378137.0
    e2 = 0.00669437999014
    phi = math.radians(lat_mid)
    sin_phi = math.sin(phi)
    denom = 1.0 - e2 * sin_phi * sin_phi
    meridional_r = a * (1.0 - e2) / (denom ** 1.5)
    prime_vertical_r = a / math.sqrt(denom)
    dy_m = math.radians(sy) * meridional_r
    dx_m = math.radians(sx) * prime_vertical_r * math.cos(phi)

    return {
        "verified": True,
        "crs": "EPSG:4326",
        "pixel_area_m2": round(dx_m * dy_m, 4),
        "method": "approximate_geodesic_mean_lat_epsg4326",
        "sx": sx,
        "sy": sy,
        "tiepoint_origin": [lon_min, lat_max],
        "affine": geo["affine"],
        "width": geo["width"],
        "height": geo["height"],
    }


def extract_geotiff_bounds(tif_path: Path) -> dict[str, Any]:
    """Validate GeoTIFF CRS GeoKeys and extract WGS84 bounding box and GeoJSON Polygon."""
    geo = _extract_georef(tif_path)
    if not geo["valid"]:
        return {
            "width": geo["width"],
            "height": geo["height"],
            "bbox": [],
            "footprint": {},
            "crs": geo["crs"],
            "error": geo["error"],
        }
    lon_min, lat_max = geo["lon_min"], geo["lat_max"]
    lon_max = lon_min + geo["width"] * geo["sx"]
    lat_min = lat_max - geo["height"] * geo["sy"]
    bbox = [round(lon_min, 6), round(lat_min, 6), round(lon_max, 6), round(lat_max, 6)]
    footprint = {
        "type": "Polygon",
        "coordinates": [[
            [bbox[0], bbox[1]],
            [bbox[2], bbox[1]],
            [bbox[2], bbox[3]],
            [bbox[0], bbox[3]],
            [bbox[0], bbox[1]],
        ]],
    }
    return {"width": geo["width"], "height": geo["height"], "bbox": bbox, "footprint": footprint, "crs": "EPSG:4326"}


def import_sen1floods11_scenes(db: Session, max_scenes: int = 40) -> int:
    """Index real Sen1Floods11 S1Hand GeoTIFFs with metadata from Sen1Floods11_Metadata.geojson."""
    s1_dir = Path("ml/data/raw/Sen1Floods11/v1.1/data/flood_events/HandLabeled/S1Hand")
    meta_path = Path("ml/data/raw/Sen1Floods11/Sen1Floods11_Metadata.geojson")
    if not s1_dir.exists():
        return 0

    event_meta: dict[str, dict[str, Any]] = {}
    if meta_path.exists():
        raw_meta = json.loads(meta_path.read_text(encoding="utf-8"))
        for feat in raw_meta.get("features", []):
            props = feat.get("properties", {})
            loc = str(props.get("location", "")).strip()
            if loc:
                event_meta[loc] = props

    imported = 0
    for tif_path in sorted(s1_dir.glob("*.tif"))[:max_scenes]:
        scene_id = tif_path.stem
        if db.get(SatelliteScene, scene_id) is not None:
            continue

        event_name = scene_id.split("_")[0]
        ev = event_meta.get(event_name, {})
        geo = extract_geotiff_bounds(tif_path)
        acq = str(ev.get("s1_date", "2020-01-01")).replace("/", "-")
        digest = hashlib.sha256(tif_path.read_bytes()).hexdigest()[:16]

        scene = SatelliteScene(
            id=scene_id,
            dataset_id="sen1floods11",
            provider="ESA Copernicus / Cloud to Street",
            platform="Sentinel-1",
            sensor="C-SAR",
            product_type="GRD_IW",
            acquisition_at=acq,
            footprint_json=geo["footprint"],
            bbox_json=geo["bbox"],
            crs=geo["crs"],
            resolution_m=10.0,
            bands_json=["VV", "VH"],
            cloud_cover=None,
            file_path=str(tif_path),
            file_format="GeoTIFF",
            processing_level="Level-1 GRD (dB)",
            licence="CC BY 4.0",
            checksum=digest,
            status="available_offline",
            qc_status="passed" if geo["bbox"] else "missing_georef",
            metadata_json={
                "event_location": event_name,
                "iso_cc": ev.get("ISO_CC", ""),
                "orbit": ev.get("orbit", ""),
                "rel_orbit_num": ev.get("rel_orbit_num"),
                "vh_thresh_db": ev.get("VH_thresh"),
                "width": geo["width"],
                "height": geo["height"],
            },
        )
        db.add(scene)
        imported += 1

    if imported:
        db.commit()
    return imported


def _stretch_u8(arr: np.ndarray, vmin: float, vmax: float, contrast: float = 1.0, brightness: float = 0.0) -> np.ndarray:
    clean = np.nan_to_num(arr.astype(np.float32), nan=vmin, posinf=vmax, neginf=vmin)
    norm = np.clip((clean - vmin) / max(vmax - vmin, 1e-6), 0.0, 1.0)
    adj = np.clip((norm - 0.5) * contrast + 0.5 + brightness, 0.0, 1.0)
    return (adj * 255.0).astype(np.uint8)


def render_s1_raster_product(
    db: Session,
    scene: SatelliteScene,
    preset: str = "s1_vv",
    contrast: float = 1.0,
    brightness: float = 0.0,
) -> tuple[RasterProduct, RasterProcessingJob]:
    """Render Sentinel-1 VV, VH, SAR ratio, or documented VH-threshold water mask to PNG."""
    tif_path = Path(scene.file_path)
    if not tif_path.exists():
        raise FileNotFoundError(f"Scene asset missing on disk: {tif_path}")

    arr = tifffile.imread(str(tif_path))
    vv = arr[0] if arr.ndim == 3 else arr
    vh = arr[1] if (arr.ndim == 3 and arr.shape[0] > 1) else vv

    settings.ensure_runtime_dirs()
    out_key = f"sat_{scene.id}_{preset}_{uuid.uuid4().hex[:6]}.png"
    out_path = settings.overlay_dir / out_key

    area_km2: float | None = None
    if preset == "s1_vv":
        u8 = _stretch_u8(vv, -30.0, 0.0, contrast=contrast, brightness=brightness)
        Image.fromarray(u8, mode="L").save(out_path, format="PNG")
    elif preset == "s1_vh":
        u8 = _stretch_u8(vh, -35.0, -5.0, contrast=contrast, brightness=brightness)
        Image.fromarray(u8, mode="L").save(out_path, format="PNG")
    elif preset == "s1_pol_diff":
        ratio = np.nan_to_num(vv - vh, nan=0.0)
        r_u8 = _stretch_u8(vv, -30.0, 0.0, contrast, brightness)
        g_u8 = _stretch_u8(vh, -35.0, -5.0, contrast, brightness)
        b_u8 = _stretch_u8(ratio, -5.0, 15.0, contrast, brightness)
        Image.fromarray(np.stack([r_u8, g_u8, b_u8], axis=2), mode="RGB").save(out_path, format="PNG")
    elif preset == "s1_water_thresh":
        thresh = float(scene.metadata_json.get("vh_thresh_db") or -20.0)
        valid = ~np.isnan(vh)
        water = valid & (vh <= thresh)
        rgba = np.zeros((vh.shape[0], vh.shape[1], 4), dtype=np.uint8)
        rgba[water] = [6, 182, 212, 180]
        Image.fromarray(rgba, mode="RGBA").save(out_path, format="PNG")
        area_km2 = round(float(np.sum(water)) * (scene.resolution_m ** 2) / 1_000_000.0, 4)
    else:
        raise ValueError(f"Unsupported Sentinel-1 preset: {preset}")

    geo_px = compute_geodesic_pixel_area_m2(tif_path)
    pixel_area_m2 = geo_px["pixel_area_m2"]
    total_px = int(vv.size)
    valid_px = int(np.sum(~np.isnan(vv)))
    nodata_px = total_px - valid_px
    total_mapped_km2 = round(valid_px * pixel_area_m2 / 1_000_000.0, 4) if pixel_area_m2 else None

    if preset == "s1_water_thresh" and pixel_area_m2 is not None:
        thresh = float(scene.metadata_json.get("vh_thresh_db") or -20.0)
        valid = ~np.isnan(vh)
        water = valid & (vh <= thresh)
        area_km2 = round(float(np.sum(water)) * pixel_area_m2 / 1_000_000.0, 4)

    product = RasterProduct(
        scene_id=scene.id,
        product_type="sar_visualization" if preset != "s1_water_thresh" else "candidate_water_mask",
        preset_name=preset,
        storage_key=out_key,
        bbox_json=scene.bbox_json,
        crs=scene.crs,
        area_km2=area_km2,
        metadata_json={
            "contrast": contrast,
            "brightness": brightness,
            "area_calculation_method": geo_px["method"],
            "pixel_area_m2": pixel_area_m2,
            "total_mapped_area_km2": total_mapped_km2,
            "valid_coverage_pct": round(100.0 * valid_px / max(total_px, 1), 2),
            "nodata_pct": round(100.0 * nodata_px / max(total_px, 1), 2),
        },
    )
    db.add(product)
    db.flush()

    job = RasterProcessingJob(
        scene_id=scene.id,
        algorithm=preset,
        algorithm_version="0.1.0",
        parameters_json={"contrast": contrast, "brightness": brightness},
        status="completed",
        output_product_id=product.id,
        qc_json={"valid_pixels": int(np.sum(~np.isnan(vv)))},
    )
    db.add(job)
    db.commit()
    db.refresh(product)
    db.refresh(job)
    return product, job


# --- Scientific Multi-Satellite Processing Algorithms ---

def compute_ndwi(green: np.ndarray, nir: np.ndarray) -> np.ndarray:
    """McFeeters NDWI = (Green - NIR) / (Green + NIR), safe against divide-by-zero."""
    g = green.astype(np.float32)
    n = nir.astype(np.float32)
    denom = g + n
    return np.where(np.abs(denom) > 1e-6, (g - n) / denom, 0.0)


def compute_mndwi(green: np.ndarray, swir: np.ndarray) -> np.ndarray:
    """Xu MNDWI = (Green - SWIR) / (Green + SWIR), safe against divide-by-zero."""
    g = green.astype(np.float32)
    s = swir.astype(np.float32)
    denom = g + s
    return np.where(np.abs(denom) > 1e-6, (g - s) / denom, 0.0)


def compute_cloud_mask(blue: np.ndarray, cirrus: np.ndarray, blue_thresh: float = 0.25, cirrus_thresh: float = 0.03) -> np.ndarray:
    """Boolean cloud mask where reflectance exceeds documented thresholds."""
    return (blue >= blue_thresh) | (cirrus >= cirrus_thresh)


def compute_dem_slope_hillshade(
    dem: np.ndarray,
    cell_size_m: float = 30.0,
    azimuth_deg: float = 315.0,
    altitude_deg: float = 45.0,
) -> tuple[np.ndarray, np.ndarray]:
    """Compute terrain slope (degrees) and hillshade (0..255 uint8) from elevation array."""
    elev = dem.astype(np.float32)
    dy, dx = np.gradient(elev, cell_size_m)
    slope_rad = np.arctan(np.sqrt(dx * dx + dy * dy))
    slope_deg = np.degrees(slope_rad)

    aspect = np.arctan2(-dy, dx)
    zenith = math.radians(90.0 - altitude_deg)
    az = math.radians(azimuth_deg)
    hs = np.cos(zenith) * np.cos(slope_rad) + np.sin(zenith) * np.sin(slope_rad) * np.cos(az - aspect)
    hillshade = np.clip(hs * 255.0, 0, 255).astype(np.uint8)
    return slope_deg, hillshade


def compute_gpm_accumulation(rates_mm_hr: np.ndarray, hours_per_step: float = 0.5) -> dict[str, float]:
    """Compute total accumulation (mm) and peak rate (mm/hr) for GPM IMERG half-hourly series."""
    clean = np.nan_to_num(rates_mm_hr.astype(np.float32), nan=0.0)
    total_mm = float(np.sum(clean) * hours_per_step)
    peak_mm_hr = float(np.max(clean)) if clean.size > 0 else 0.0
    return {
        "total_accumulation_mm": round(total_mm, 3),
        "peak_rate_mm_hr": round(peak_mm_hr, 3),
        "unit_note": "Contextual precipitation estimate only; not a direct measurement of local flood depth.",
    }


def save_georeferenced_mask_tif(source_tif: Path, binary_mask: np.ndarray, out_tif: Path) -> None:
    """Write binary flood mask (0/1 uint8) preserving source GeoTIFF pixel scale & tiepoint tags."""
    extratags: list[tuple[int, int, int, Any, bool]] = []
    with tifffile.TiffFile(str(source_tif)) as src:
        page = src.pages[0]
        for code in (33550, 33922, 34735):
            tag = page.tags.get(code)
            if tag is not None:
                extratags.append((code, tag.dtype, tag.count, tag.value, True))
    out_tif.parent.mkdir(parents=True, exist_ok=True)
    tifffile.imwrite(str(out_tif), binary_mask.astype(np.uint8), extratags=extratags)


def compare_scenes_temporal(pre_scene: SatelliteScene, post_scene: SatelliteScene) -> dict[str, Any]:
    """Compare two spatially aligned Sentinel-1 scenes across distinct acquisition dates."""
    if pre_scene.id == post_scene.id:
        raise ValueError("Temporal comparison requires two distinct observations.")
    if pre_scene.acquisition_at == post_scene.acquisition_at:
        raise ValueError(f"Scenes share identical acquisition date ({pre_scene.acquisition_at}); select distinct dates.")
    if pre_scene.crs != post_scene.crs or pre_scene.crs == "Unknown":
        raise ValueError(f"Incompatible or unknown CRS ({pre_scene.crs} vs {post_scene.crs}).")
    if len(pre_scene.bbox_json) != 4 or len(post_scene.bbox_json) != 4:
        raise ValueError("Both scenes must have valid 4-element WGS84 bounding boxes.")
    if not bbox_intersects(pre_scene.bbox_json, post_scene.bbox_json):
        raise ValueError("Selected scenes do not spatially overlap; temporal comparison rejected.")

    pre_geo = compute_geodesic_pixel_area_m2(Path(pre_scene.file_path))
    post_geo = compute_geodesic_pixel_area_m2(Path(post_scene.file_path))
    if not pre_geo["verified"] or not post_geo["verified"]:
        raise ValueError(f"Both scenes must carry valid unrotated EPSG:4326 GeoKeys and affine tags ({pre_geo['method']}, {post_geo['method']}).")
    if pre_geo["width"] != post_geo["width"] or pre_geo["height"] != post_geo["height"]:
        raise ValueError("Raster dimensions differ; grids are misaligned.")
    if abs(pre_geo["sx"] - post_geo["sx"]) > 1e-9 or abs(pre_geo["sy"] - post_geo["sy"]) > 1e-9:
        raise ValueError("Pixel scales differ between scenes; resample/align before comparing.")
    pre_aff = pre_geo["affine"]
    post_aff = post_geo["affine"]
    if abs(pre_aff[1] - post_aff[1]) > 1e-9 or abs(pre_aff[3] - post_aff[3]) > 1e-9:
        raise ValueError("Affine rotation/shear terms differ; grids are misaligned.")
    tol_x = max(pre_geo["sx"] * 1e-4, 1e-9)
    tol_y = max(pre_geo["sy"] * 1e-4, 1e-9)
    if abs(pre_aff[2] - post_aff[2]) > tol_x or abs(pre_aff[5] - post_aff[5]) > tol_y:
        raise ValueError("Affine tiepoint origins differ; grids are misaligned.")

    pre_arr = tifffile.imread(pre_scene.file_path)
    post_arr = tifffile.imread(post_scene.file_path)
    pre_vh = pre_arr[1] if (pre_arr.ndim == 3 and pre_arr.shape[0] > 1) else pre_arr
    post_vh = post_arr[1] if (post_arr.ndim == 3 and post_arr.shape[0] > 1) else post_arr

    if pre_vh.shape != post_vh.shape:
        raise ValueError(f"Raster dimensions differ ({pre_vh.shape} vs {post_vh.shape}); align grids before comparing.")

    pre_thresh = float(pre_scene.metadata_json.get("vh_thresh_db") or -20.0)
    post_thresh = float(post_scene.metadata_json.get("vh_thresh_db") or -20.0)

    valid = (~np.isnan(pre_vh)) & (~np.isnan(post_vh))
    valid_count = int(np.sum(valid))
    if valid_count == 0:
        raise ValueError("No valid overlapping pixels between scenes (100% NoData).")

    pre_water = valid & (pre_vh <= pre_thresh)
    post_water = valid & (post_vh <= post_thresh)

    px_km2 = float(pre_geo["pixel_area_m2"]) / 1_000_000.0
    pre_km2 = float(np.sum(pre_water)) * px_km2
    post_km2 = float(np.sum(post_water)) * px_km2
    new_water_km2 = float(np.sum(post_water & ~pre_water)) * px_km2
    receded_km2 = float(np.sum(pre_water & ~post_water)) * px_km2

    return {
        "pre_scene_id": pre_scene.id,
        "pre_acquisition_at": pre_scene.acquisition_at,
        "post_scene_id": post_scene.id,
        "post_acquisition_at": post_scene.acquisition_at,
        "crs": pre_scene.crs,
        "area_calculation_method": pre_geo["method"],
        "valid_pixels": valid_count,
        "pre_water_km2": round(pre_km2, 4),
        "post_water_km2": round(post_km2, 4),
        "delta_km2": round(post_km2 - pre_km2, 4),
        "new_water_km2": round(new_water_km2, 4),
        "receded_water_km2": round(receded_km2, 4),
        "caveat": "SAR threshold comparison only; verify against incidence angle, speckle, and permanent water.",
    }

