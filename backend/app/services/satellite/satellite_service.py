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


def import_sen1floods11_scenes(db: Session, max_scenes: int = 80) -> int:
    """Index real Sen1Floods11 S1Hand GeoTIFFs with India scenes prioritized first."""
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

    from backend.app.services.geospatial.india_gis_service import query_india_spatial_context

    ordered_tifs = sorted(
        s1_dir.glob("*.tif"),
        key=lambda p: (0 if p.name.startswith("India_") else 1, p.name),
    )[:max_scenes]

    imported = 0
    for tif_path in ordered_tifs:
        scene_id = tif_path.stem
        if db.get(SatelliteScene, scene_id) is not None:
            continue

        event_name = scene_id.split("_")[0]
        ev = event_meta.get(event_name, {})
        geo = extract_geotiff_bounds(tif_path)
        acq = str(ev.get("s1_date", "2020-01-01")).replace("/", "-")
        digest = hashlib.sha256(tif_path.read_bytes()).hexdigest()[:16]

        india_meta: dict[str, Any] = {}
        if event_name == "India" and len(geo.get("bbox", [])) == 4:
            ctx = query_india_spatial_context(bbox=geo["bbox"])
            india_meta = {
                "india_states": ctx.get("states", []),
                "india_districts": ctx.get("districts", []),
                "india_rivers": [r["name"] for r in ctx.get("nearby_rivers", [])],
            }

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
                **india_meta,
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


def _extract_vh_band(arr: np.ndarray) -> np.ndarray:
    """Return 2D VH band from either (C, H, W), (H, W, C), or (H, W) array."""
    if arr.ndim == 2:
        return arr
    if arr.ndim == 3:
        if arr.shape[0] <= 8 and arr.shape[1] > 8 and arr.shape[2] > 8:
            return arr[1] if arr.shape[0] > 1 else arr[0]
        if arr.shape[2] <= 8 and arr.shape[0] > 8 and arr.shape[1] > 8:
            return arr[:, :, 1] if arr.shape[2] > 1 else arr[:, :, 0]
        return arr[1] if arr.shape[0] > 1 else arr[0]
    return arr


def resample_band_to_reference(
    src_path: Path,
    ref_path: Path,
    band_index: int = 2,
) -> np.ndarray:
    """Reproject and bilinear-resample a source raster band onto the exact reference GeoTIFF grid using rasterio."""
    import rasterio
    from rasterio.warp import Resampling, reproject

    with rasterio.open(ref_path) as ref:
        if ref.crs is None:
            raise ValueError("Reference raster has no CRS.")
        dst = np.full((ref.height, ref.width), np.nan, dtype=np.float32)
        with rasterio.open(src_path) as src:
            if src.crs is None:
                raise ValueError("Source raster has no CRS.")
            src_idx = min(band_index, src.count)
            src_arr = src.read(src_idx).astype(np.float32)
            reproject(
                source=src_arr,
                destination=dst,
                src_transform=src.transform,
                src_crs=src.crs,
                src_nodata=src.nodata,
                dst_transform=ref.transform,
                dst_crs=ref.crs,
                dst_nodata=np.nan,
                resampling=Resampling.bilinear,
            )
    return dst


def compare_scenes_temporal(
    pre_scene: SatelliteScene,
    post_scene: SatelliteScene,
    auto_resample: bool = False,
) -> dict[str, Any]:
    """Compare two Sentinel-1 scenes across distinct acquisition dates (strict alignment unless auto_resample=True)."""
    if pre_scene.id == post_scene.id:
        raise ValueError("Temporal comparison requires two distinct observations.")
    if pre_scene.acquisition_at == post_scene.acquisition_at:
        raise ValueError(f"Scenes share identical acquisition date ({pre_scene.acquisition_at}); select distinct dates.")
    if pre_scene.crs == "Unknown" or post_scene.crs == "Unknown":
        raise ValueError(f"Incompatible or unknown CRS ({pre_scene.crs} vs {post_scene.crs}).")
    if not auto_resample and pre_scene.crs != post_scene.crs:
        raise ValueError(f"Incompatible or unknown CRS ({pre_scene.crs} vs {post_scene.crs}).")
    if len(pre_scene.bbox_json) != 4 or len(post_scene.bbox_json) != 4:
        raise ValueError("Both scenes must have valid 4-element WGS84 bounding boxes.")
    if not bbox_intersects(pre_scene.bbox_json, post_scene.bbox_json):
        raise ValueError("Selected scenes do not spatially overlap; temporal comparison rejected.")

    pre_geo = compute_geodesic_pixel_area_m2(Path(pre_scene.file_path))
    post_geo = compute_geodesic_pixel_area_m2(Path(post_scene.file_path))

    if auto_resample:
        if not pre_geo["verified"]:
            raise ValueError(f"Reference scene must carry valid EPSG:4326 GeoKeys ({pre_geo['method']}).")
        pre_vh = _extract_vh_band(tifffile.imread(pre_scene.file_path))
        post_vh = resample_band_to_reference(Path(post_scene.file_path), Path(pre_scene.file_path), band_index=2)
        grid_alignment = "rasterio_bilinear_reprojected_to_pre"
    else:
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

        pre_vh = _extract_vh_band(tifffile.imread(pre_scene.file_path))
        post_vh = _extract_vh_band(tifffile.imread(post_scene.file_path))

        if pre_vh.shape != post_vh.shape:
            raise ValueError(f"Raster dimensions differ ({pre_vh.shape} vs {post_vh.shape}); align grids before comparing.")
        grid_alignment = "strict_native_affine_match"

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
        "grid_alignment": grid_alignment,
        "area_calculation_method": pre_geo["method"],
        "valid_pixels": valid_count,
        "pre_water_km2": round(pre_km2, 4),
        "post_water_km2": round(post_km2, 4),
        "delta_km2": round(post_km2 - pre_km2, 4),
        "new_water_km2": round(new_water_km2, 4),
        "receded_water_km2": round(receded_km2, 4),
        "caveat": "SAR threshold comparison only; verify against incidence angle, speckle, and permanent water.",
    }


def _find_s2_optical_path(scene: SatelliteScene) -> Path | None:
    """Resolve matching Sentinel-2 optical GeoTIFF (Sen1Floods11 S2Hand or STAC S2L2A)."""
    fp = Path(scene.file_path)
    if "S2L2A" in scene.id or scene.sensor == "MSI":
        return fp if fp.exists() else None
    if scene.id.endswith("_S1Hand") and settings.has_external_data:
        s2_name = scene.id.replace("_S1Hand", "_S2Hand") + ".tif"
        candidate = settings.external_data_dir / "sen1floods11" / "S2Hand" / s2_name
        if settings.safe_exists(candidate):
            return candidate
    return None


def _read_s2_optical_bands(s2_path: Path) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray | None]:
    """Return (blue, green, red, nir, swir) 2D float32 arrays for either 13-band S2Hand or 5-band STAC S2L2A."""
    import rasterio

    with rasterio.open(s2_path) as src:
        count = src.count
        if count >= 12:
            # Sen1Floods11 S2Hand 13-band order: B02=2, B03=3, B04=4, B08=8, B11=12
            blue = src.read(2).astype(np.float32)
            green = src.read(3).astype(np.float32)
            red = src.read(4).astype(np.float32)
            nir = src.read(8).astype(np.float32)
            swir = src.read(12).astype(np.float32)
            return blue, green, red, nir, swir
        # 5-band Earth Search stack: [blue, green, red, nir, swir16]
        blue = src.read(1).astype(np.float32)
        green = src.read(2).astype(np.float32)
        red = src.read(3).astype(np.float32)
        nir = src.read(4).astype(np.float32)
        swir = src.read(5).astype(np.float32) if count >= 5 else None
        return blue, green, red, nir, swir


def render_s2_optical_product(
    db: Session,
    scene: SatelliteScene,
    preset: str = "s2_true_color",
    contrast: float = 1.0,
    brightness: float = 0.0,
) -> tuple[RasterProduct, RasterProcessingJob]:
    """Render Sentinel-2 optical RGB, False Color (NIR/R/G), NDWI, or MNDWI raster overlay."""
    s2_path = _find_s2_optical_path(scene)
    if s2_path is None:
        raise FileNotFoundError(
            f"No aligned Sentinel-2 optical GeoTIFF found for scene '{scene.id}' (mount SanDisk ResQIndia_Data for India S2Hand)."
        )

    blue, green, red, nir, swir = _read_s2_optical_bands(s2_path)
    settings.ensure_runtime_dirs()
    out_key = f"s2_{scene.id}_{preset}_{uuid.uuid4().hex[:6]}.png"
    out_path = settings.overlay_dir / out_key
    area_km2: float | None = None

    geo_px = compute_geodesic_pixel_area_m2(s2_path)
    px_m2 = geo_px["pixel_area_m2"] or (scene.resolution_m ** 2)

    if preset == "s2_true_color":
        scale_max = 3200.0
        rgb = np.stack(
            [
                _stretch_u8(red, 0.0, scale_max, contrast, brightness),
                _stretch_u8(green, 0.0, scale_max, contrast, brightness),
                _stretch_u8(blue, 0.0, scale_max, contrast, brightness),
            ],
            axis=2,
        )
        Image.fromarray(rgb, mode="RGB").save(out_path, format="PNG")
    elif preset == "s2_false_color":
        rgb = np.stack(
            [
                _stretch_u8(nir, 0.0, 4000.0, contrast, brightness),
                _stretch_u8(red, 0.0, 3200.0, contrast, brightness),
                _stretch_u8(green, 0.0, 3200.0, contrast, brightness),
            ],
            axis=2,
        )
        Image.fromarray(rgb, mode="RGB").save(out_path, format="PNG")
    elif preset in {"s2_ndwi", "s2_mndwi"}:
        if preset == "s2_mndwi" and swir is not None:
            idx = compute_mndwi(green, swir)
        else:
            idx = compute_ndwi(green, nir)
        water = np.isfinite(idx) & (idx > 0.05) & ((green + nir) > 0)
        rgba = np.zeros((idx.shape[0], idx.shape[1], 4), dtype=np.uint8)
        rgba[water] = [14, 165, 233, 185]
        Image.fromarray(rgba, mode="RGBA").save(out_path, format="PNG")
        area_km2 = round(float(np.sum(water)) * px_m2 / 1_000_000.0, 4)
    else:
        raise ValueError(f"Unsupported Sentinel-2 optical preset: {preset}")

    product = RasterProduct(
        scene_id=scene.id,
        product_type="optical_visualization" if preset in {"s2_true_color", "s2_false_color"} else "optical_water_index",
        preset_name=preset,
        storage_key=out_key,
        bbox_json=scene.bbox_json,
        crs=scene.crs,
        area_km2=area_km2,
        metadata_json={"source_tif": s2_path.name, "area_calculation_method": geo_px["method"], "pixel_area_m2": px_m2},
    )
    db.add(product)
    db.flush()
    job = RasterProcessingJob(
        scene_id=scene.id,
        algorithm=preset,
        algorithm_version="0.2.0",
        parameters_json={"contrast": contrast, "brightness": brightness},
        status="completed",
        output_product_id=product.id,
        qc_json={"source_file": s2_path.name},
    )
    db.add(job)
    db.commit()
    db.refresh(product)
    db.refresh(job)
    return product, job


def render_ground_truth_and_jrc_masks(db: Session, scene: SatelliteScene) -> dict[str, Any]:
    """Render aligned Sen1Floods11 LabelHand ground-truth & JRC permanent-water comparison PNGs."""
    settings.ensure_runtime_dirs()
    out: dict[str, Any] = {"scene_id": scene.id, "layers": []}
    if not scene.id.endswith("_S1Hand"):
        return out

    label_path = Path("ml/data/raw/Sen1Floods11/v1.1/data/flood_events/HandLabeled/LabelHand") / (
        scene.id.replace("_S1Hand", "_LabelHand") + ".tif"
    )
    jrc_path = settings.external_data_dir / "sen1floods11" / "JRCWaterHand" / (
        scene.id.replace("_S1Hand", "_JRCWaterHand") + ".tif"
    )
    geo_px = compute_geodesic_pixel_area_m2(Path(scene.file_path))
    px_km2 = (geo_px["pixel_area_m2"] or (scene.resolution_m ** 2)) / 1_000_000.0

    for kind, tif_p, color_rgba, label_text in [
        ("ground_truth_label", label_path, [245, 158, 11, 175], "Ground Truth Flood (LabelHand)"),
        ("jrc_permanent_water", jrc_path, [59, 130, 246, 175], "JRC Permanent Water"),
    ]:
        if not settings.safe_exists(tif_p):
            continue
        arr = tifffile.imread(str(tif_p))
        if arr.ndim == 3:
            arr = arr[0]
        water = arr == 1
        rgba = np.zeros((arr.shape[0], arr.shape[1], 4), dtype=np.uint8)
        rgba[water] = color_rgba
        key = f"ref_{scene.id}_{kind}_{uuid.uuid4().hex[:6]}.png"
        Image.fromarray(rgba, mode="RGBA").save(settings.overlay_dir / key, format="PNG")
        area_km2 = round(float(np.sum(water)) * px_km2, 4)

        prod = RasterProduct(
            scene_id=scene.id,
            product_type=kind,
            preset_name=kind,
            storage_key=key,
            bbox_json=scene.bbox_json,
            crs=scene.crs,
            area_km2=area_km2,
            metadata_json={"source_tif": tif_p.name},
        )
        db.add(prod)
        db.flush()
        out["layers"].append(
            {
                "kind": kind,
                "label": label_text,
                "product_id": prod.id,
                "image_url": f"/api/v1/satellite/products/{prod.id}/image",
                "bbox": scene.bbox_json,
                "area_km2": area_km2,
            }
        )
    db.commit()
    return out


def compute_dem_flat_mask(
    scene: SatelliteScene,
    target_shape: tuple[int, int],
    max_slope_deg: float = 8.0,
) -> np.ndarray | None:
    """Return boolean mask (H, W) where terrain slope <= max_slope_deg, or None if DEM unavailable."""
    dem_dir = settings.external_data_dir / "dem_glo30"
    if not settings.safe_exists(dem_dir) or len(scene.bbox_json) != 4:
        return None
    try:
        import rasterio
        from rasterio.windows import from_bounds

        lon_min, lat_min, lon_max, lat_max = [float(v) for v in scene.bbox_json]
        lat_deg = int(math.floor(lat_min))
        lon_deg = int(math.floor(lon_min))
        tile_path = dem_dir / f"Copernicus_DSM_COG_10_N{lat_deg:02d}_00_E{lon_deg:03d}_00_DEM.tif"
        if not settings.safe_exists(tile_path):
            return None
        with rasterio.open(tile_path) as src:
            win = from_bounds(lon_min, lat_min, lon_max, lat_max, transform=src.transform)
            elev = src.read(1, window=win, boundless=True, fill_value=np.nan).astype(np.float32)
        if not np.any(np.isfinite(elev)):
            return None
        slope_deg, _ = compute_dem_slope_hillshade(
            np.nan_to_num(elev, nan=float(np.nanmedian(elev))),
            cell_size_m=30.0,
        )
        h, w = target_shape
        slope_img = Image.fromarray(slope_deg.astype(np.float32), mode="F").resize((w, h), Image.Resampling.BILINEAR)
        return np.asarray(slope_img, dtype=np.float32) <= max_slope_deg
    except Exception:
        return None


def compute_scene_dem_terrain(db: Session, scene: SatelliteScene) -> dict[str, Any]:
    """Extract Copernicus DEM GLO-30 elevation, slope, and hillshade overlay for a scene bbox."""
    dem_dir = settings.external_data_dir / "dem_glo30"
    if not settings.safe_exists(dem_dir) or len(scene.bbox_json) != 4:
        return {"available": False, "reason": "Copernicus DEM tiles not mounted or scene has no bbox."}

    import rasterio
    from rasterio.windows import from_bounds

    lon_min, lat_min, lon_max, lat_max = [float(v) for v in scene.bbox_json]
    lat_deg = int(math.floor(lat_min))
    lon_deg = int(math.floor(lon_min))
    tile_path = dem_dir / f"Copernicus_DSM_COG_10_N{lat_deg:02d}_00_E{lon_deg:03d}_00_DEM.tif"
    if not settings.safe_exists(tile_path):
        return {"available": False, "reason": f"DEM tile missing for N{lat_deg:02d} E{lon_deg:03d}."}

    with rasterio.open(tile_path) as src:
        win = from_bounds(lon_min, lat_min, lon_max, lat_max, transform=src.transform)
        elev = src.read(1, window=win, boundless=True, fill_value=np.nan).astype(np.float32)

    valid = np.isfinite(elev)
    if not np.any(valid):
        return {"available": False, "reason": "DEM read returned empty elevation."}

    slope_deg, hillshade = compute_dem_slope_hillshade(np.nan_to_num(elev, nan=float(np.nanmedian(elev))), cell_size_m=30.0)
    settings.ensure_runtime_dirs()
    hs_key = f"dem_hs_{scene.id}_{uuid.uuid4().hex[:6]}.png"
    hs_rgba = np.zeros((hillshade.shape[0], hillshade.shape[1], 4), dtype=np.uint8)
    hs_rgba[..., 0] = hillshade
    hs_rgba[..., 1] = hillshade
    hs_rgba[..., 2] = hillshade
    hs_rgba[..., 3] = 175
    Image.fromarray(hs_rgba, mode="RGBA").save(settings.overlay_dir / hs_key, format="PNG")

    prod = RasterProduct(
        scene_id=scene.id,
        product_type="dem_hillshade",
        preset_name="copernicus_dem_glo30",
        storage_key=hs_key,
        bbox_json=scene.bbox_json,
        crs="EPSG:4326",
        area_km2=None,
        metadata_json={"tile": tile_path.name},
    )
    db.add(prod)
    db.commit()
    return {
        "available": True,
        "dataset": "Copernicus DEM GLO-30 (30m)",
        "tile": tile_path.name,
        "elevation_min_m": round(float(np.nanmin(elev)), 1),
        "elevation_mean_m": round(float(np.nanmean(elev)), 1),
        "elevation_max_m": round(float(np.nanmax(elev)), 1),
        "slope_mean_deg": round(float(np.nanmean(slope_deg)), 2),
        "slope_max_deg": round(float(np.nanmax(slope_deg)), 2),
        "hillshade_product_id": prod.id,
        "hillshade_url": f"/api/v1/satellite/products/{prod.id}/image",
        "bbox": scene.bbox_json,
    }


def import_external_india_scenes(db: Session) -> int:
    """Index clipped multi-date Sentinel-2 L2A GeoTIFFs (Assam/Bihar/Punjab) from SanDisk USB."""
    ext_dir = settings.external_data_dir / "india_multi_date"
    if not settings.safe_exists(ext_dir):
        return 0
    import rasterio

    imported = 0
    for tif_path in sorted(ext_dir.glob("*.tif")):
        if tif_path.name.startswith("."):
            continue
        scene_id = tif_path.stem
        if db.get(SatelliteScene, scene_id) is not None:
            continue
        with rasterio.open(tif_path) as src:
            b = src.bounds
            tags = src.tags()
            bbox = [round(b.left, 6), round(b.bottom, 6), round(b.right, 6), round(b.top, 6)]
            footprint = {
                "type": "Polygon",
                "coordinates": [[[bbox[0], bbox[1]], [bbox[2], bbox[1]], [bbox[2], bbox[3]], [bbox[0], bbox[3]], [bbox[0], bbox[1]]]],
            }
            acq = str(tags.get("acquisition_datetime", "2024-01-01"))[:10]
            cloud = tags.get("cloud_cover")
            scene = SatelliteScene(
                id=scene_id,
                dataset_id="india_sentinel2_multidate",
                provider="ESA Copernicus / AWS Earth Search STAC",
                platform="Sentinel-2",
                sensor="MSI",
                product_type="L2A_COG_CLIP",
                acquisition_at=acq,
                footprint_json=footprint,
                bbox_json=bbox,
                crs="EPSG:4326",
                resolution_m=20.0,
                bands_json=["B02", "B03", "B04", "B08", "B11"][: src.count],
                cloud_cover=float(cloud) if cloud else None,
                file_path=str(tif_path),
                file_format="GeoTIFF",
                processing_level="Level-2A BOA Reflectance",
                licence="Copernicus Open Access",
                checksum=hashlib.sha256(tif_path.read_bytes()).hexdigest()[:16],
                status="available_external_usb",
                qc_status="passed",
                metadata_json={"stac_id": tags.get("stac_id", ""), "location": "India", "width": src.width, "height": src.height},
            )
            db.add(scene)
            imported += 1
    if imported:
        db.commit()
    return imported

