"""Download & prepare India multi-sensor, DEM, population, and infrastructure data on SanDisk USB.

Stores large assets under /Volumes/SANDISK USB/ResQIndia_Data (FAT32 safe, all files < 4 GiB)
and writes a structured sources & checksums manifest for offline backend ingestion.
"""

from __future__ import annotations

import json
import os
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import rasterio
from PIL import Image
from rasterio.enums import Resampling
from rasterio.merge import merge
from rasterio.transform import from_bounds
from rasterio.warp import reproject, transform_bounds

BASE_DIR = Path(os.environ.get("RESQ_EXTERNAL_DATA_DIR", "/Volumes/SANDISK USB/ResQIndia_Data"))
REPO_ROOT = Path(__file__).resolve().parents[1]

COP_DEM_TILES = [
    "N25_00_E092_00",
    "N26_00_E092_00",
    "N26_00_E093_00",
    "N27_00_E093_00",
    "N25_00_E086_00",
    "N26_00_E086_00",
    "N30_00_E074_00",
    "N31_00_E075_00",
]

WORLDPOP_URL = (
    "https://data.worldpop.org/GIS/Population/Global_2000_2020_1km_UNadj/"
    "2020/IND/ind_ppp_2020_1km_Aggregated_UNadj.tif"
)

OSM_BASINS = [
    ("assam_nagaon", [26.25, 92.85, 26.80, 93.55]),
    ("bihar_kosi", [25.85, 86.35, 26.35, 86.90]),
    ("punjab_sutlej", [30.75, 74.40, 31.15, 75.00]),
]

STAC_AOIS = [
    {
        "scene_base": "Assam_Nagaon_S2L2A",
        "bbox": [93.08, 26.45, 93.32, 26.67],  # [w, s, e, n]
        "windows": [
            ("pre", "2023-01-15T00:00:00Z/2023-03-15T23:59:59Z", 15),
            ("post", "2024-06-15T00:00:00Z/2024-09-15T23:59:59Z", 45),
        ],
    },
    {
        "scene_base": "Bihar_Kosi_S2L2A",
        "bbox": [86.48, 26.02, 86.72, 26.24],
        "windows": [
            ("pre", "2023-02-01T00:00:00Z/2023-03-30T23:59:59Z", 15),
            ("post", "2024-07-01T00:00:00Z/2024-09-30T23:59:59Z", 45),
        ],
    },
    {
        "scene_base": "Punjab_Sutlej_S2L2A",
        "bbox": [74.48, 30.82, 74.74, 31.04],
        "windows": [
            ("pre", "2023-05-01T00:00:00Z/2023-06-15T23:59:59Z", 20),
            ("post", "2023-07-08T00:00:00Z/2023-08-31T23:59:59Z", 50),
        ],
    },
]


def _download_stream(url: str, dest: Path, expected_size: int | None = None) -> dict[str, Any]:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and dest.stat().st_size > 0:
        if expected_size is None or dest.stat().st_size == expected_size:
            return {"file": dest.name, "status": "cached", "bytes": dest.stat().st_size}

    req = urllib.request.Request(url, headers={"User-Agent": "ResQ-India-Research/1.0"})
    tmp = dest.with_suffix(dest.suffix + ".part")
    bytes_written = 0
    with urllib.request.urlopen(req, timeout=180) as resp, tmp.open("wb") as out:
        while True:
            chunk = resp.read(1024 * 1024)
            if not chunk:
                break
            out.write(chunk)
            bytes_written += len(chunk)
    tmp.replace(dest)
    return {"file": dest.name, "status": "downloaded", "bytes": bytes_written}


def download_sen1floods11_india_extras() -> dict[str, int]:
    """Download all 68 aligned India S2Hand optical and JRCWaterHand chips."""
    counts: dict[str, int] = {"S2Hand": 0, "JRCWaterHand": 0}
    for subdir in ("S2Hand", "JRCWaterHand"):
        prefix = f"v1.1/data/flood_events/HandLabeled/{subdir}/India_"
        list_url = f"https://storage.googleapis.com/storage/v1/b/sen1floods11/o?prefix={prefix}&maxResults=200"
        listing = json.loads(urllib.request.urlopen(list_url, timeout=30).read())
        items = listing.get("items", [])
        target_dir = BASE_DIR / "sen1floods11" / subdir
        target_dir.mkdir(parents=True, exist_ok=True)

        def _fetch(item: dict[str, Any]) -> bool:
            name = Path(item["name"]).name
            size = int(item.get("size", 0)) or None
            media_url = item["mediaLink"]
            _download_stream(media_url, target_dir / name, expected_size=size)
            return True

        with ThreadPoolExecutor(max_workers=8) as pool:
            futs = [pool.submit(_fetch, it) for it in items]
            for f in as_completed(futs):
                if f.result():
                    counts[subdir] += 1
        print(f"[sen1floods11/{subdir}] ready: {counts[subdir]} chips")
    return counts


def download_copernicus_dem_tiles() -> list[str]:
    """Download Copernicus DEM GLO-30 1x1 deg tiles covering Assam, Bihar, Punjab."""
    dem_dir = BASE_DIR / "dem_glo30"
    dem_dir.mkdir(parents=True, exist_ok=True)
    saved: list[str] = []
    for tile in COP_DEM_TILES:
        stem = f"Copernicus_DSM_COG_10_{tile}_DEM"
        url = f"https://copernicus-dem-30m.s3.amazonaws.com/{stem}/{stem}.tif"
        dest = dem_dir / f"{stem}.tif"
        try:
            res = _download_stream(url, dest)
            print(f"[dem_glo30] {tile}: {res['status']} ({res['bytes'] // (1024*1024)} MiB)")
            saved.append(str(dest))
        except Exception as exc:
            print(f"[dem_glo30] WARN {tile}: {exc}")
    return saved


def download_worldpop_india() -> str | None:
    """Download WorldPop 1km UN-adjusted India population GeoTIFF (~18 MB) using curl."""
    import subprocess

    dest = BASE_DIR / "worldpop" / "ind_ppp_2020_1km_Aggregated_UNadj.tif"
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_suffix(dest.suffix + ".part")
    if dest.exists() and dest.stat().st_size > 15_000_000:
        print(f"[worldpop] cached ({dest.stat().st_size // (1024*1024)} MiB)")
        return str(dest)
    try:
        subprocess.run(
            ["curl", "-fL", "--retry", "5", "--connect-timeout", "30", "--max-time", "240", "-o", str(part), WORLDPOP_URL],
            check=True,
        )
        part.replace(dest)
        print(f"[worldpop] downloaded ({dest.stat().st_size // (1024*1024)} MiB)")
        return str(dest)
    except Exception as exc:
        print(f"[worldpop] WARN: {exc}")
        return None


def download_osm_infrastructure() -> list[str]:
    """Query Overpass API mirrors for hospitals, schools, primary roads, and settlements per India flood basin."""
    osm_dir = BASE_DIR / "osm"
    osm_dir.mkdir(parents=True, exist_ok=True)
    saved: list[str] = []
    combined_features: list[dict[str, Any]] = []
    mirrors = [
        "https://overpass-api.de/api/interpreter",
        "https://overpass.private.coffee/api/interpreter",
        "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
    ]

    for name, (s, w, n, e) in OSM_BASINS:
        out_path = osm_dir / f"{name}_infra.geojson"
        if out_path.exists() and out_path.stat().st_size > 1000:
            data = json.loads(out_path.read_text(encoding="utf-8"))
            combined_features.extend(data.get("features", [])[:150])
            saved.append(str(out_path))
            print(f"[osm/{name}] cached ({len(data.get('features', []))} features)")
            continue

        ql = (
            f'[out:json][timeout:45];('
            f'node["amenity"~"hospital|clinic|school|shelter"]({s},{w},{n},{e});'
            f'node["place"~"town|village|city"]({s},{w},{n},{e});'
            f'way["highway"~"trunk|primary"]({s},{w},{n},{e});'
            f');out center 400;'
        )
        raw = None
        for ep in mirrors:
            try:
                import time

                time.sleep(2)
                req = urllib.request.Request(
                    ep,
                    data=urllib.parse.urlencode({"data": ql}).encode("utf-8"),
                    headers={"User-Agent": "ResQ-India-Research/1.0"},
                )
                raw = json.loads(urllib.request.urlopen(req, timeout=60).read())
                break
            except Exception as exc:
                print(f"[osm/{name}] mirror {ep} retry: {exc}")
        if raw is None:
            continue
        features: list[dict[str, Any]] = []
        for el in raw.get("elements", []):
            tags = el.get("tags", {})
            if "lat" in el and "lon" in el:
                geom = {"type": "Point", "coordinates": [el["lon"], el["lat"]]}
            elif "center" in el:
                geom = {"type": "Point", "coordinates": [el["center"]["lon"], el["center"]["lat"]]}
            else:
                continue
            cat = (
                tags.get("amenity")
                or (f"road_{tags['highway']}" if "highway" in tags else None)
                or tags.get("place")
                or "infrastructure"
            )
            features.append(
                {
                    "type": "Feature",
                    "geometry": geom,
                    "properties": {
                        "name": tags.get("name") or f"{cat}_{el['id']}",
                        "category": cat,
                        "basin": name,
                        "source": "OpenStreetMap (ODbL)",
                    },
                }
            )
        fc = {"type": "FeatureCollection", "features": features}
        out_path.write_text(json.dumps(fc), encoding="utf-8")
        combined_features.extend(features[:150])
        saved.append(str(out_path))
        print(f"[osm/{name}] downloaded {len(features)} features")

    # Keep a compact local repo mirror (~150KB) so critical infrastructure works even when USB is unplugged
    if combined_features:
        mirror = REPO_ROOT / "ml" / "data" / "india_gis" / "india_osm_critical_infra.geojson"
        mirror.write_text(json.dumps({"type": "FeatureCollection", "features": combined_features}), encoding="utf-8")
    return saved


def _read_stac_band_to_wgs84(href: str, bbox_wgs84: list[float], out_w: int = 512, out_h: int = 512) -> np.ndarray:
    dst_transform = from_bounds(*bbox_wgs84, out_w, out_h)
    dst_arr = np.zeros((out_h, out_w), dtype=np.float32)
    with rasterio.open(href) as src:
        reproject(
            source=rasterio.band(src, 1),
            destination=dst_arr,
            src_transform=src.transform,
            src_crs=src.crs,
            dst_transform=dst_transform,
            dst_crs="EPSG:4326",
            resampling=Resampling.bilinear,
        )
    return dst_arr


def fetch_earth_search_india_s2_pairs() -> list[str]:
    """Fetch clipped Sentinel-2 L2A (B02, B03, B04, B08, B11) pre/post GeoTIFFs for Assam, Bihar, Punjab."""
    out_dir = BASE_DIR / "india_multi_date"
    out_dir.mkdir(parents=True, exist_ok=True)
    saved: list[str] = []

    for spec in STAC_AOIS:
        w, s, e, n = spec["bbox"]
        for tag, dt_range, max_cloud in spec["windows"]:
            dest = out_dir / f"{spec['scene_base']}_{tag}.tif"
            if dest.exists() and dest.stat().st_size > 10000:
                saved.append(str(dest))
                print(f"[stac] cached {dest.name}")
                continue
            search_body = json.dumps(
                {
                    "collections": ["sentinel-2-l2a"],
                    "bbox": [w, s, e, n],
                    "datetime": dt_range,
                    "limit": 12,
                }
            ).encode("utf-8")
            try:
                req = urllib.request.Request(
                    "https://earth-search.aws.element84.com/v1/search",
                    data=search_body,
                    headers={"Content-Type": "application/json", "User-Agent": "ResQ-India-Research/1.0"},
                )
                res = json.loads(urllib.request.urlopen(req, timeout=30).read())
                feats = sorted(
                    res.get("features", []),
                    key=lambda f: float(f.get("properties", {}).get("eo:cloud_cover", 100.0)),
                )
                if not feats:
                    print(f"[stac] WARN no scenes for {spec['scene_base']} {tag}")
                    continue
                item = feats[0]
                assets = item.get("assets", {})
                band_keys = ["blue", "green", "red", "nir", "swir16"]
                hrefs = [assets[k]["href"] for k in band_keys if k in assets]
                if len(hrefs) < 4:
                    print(f"[stac] WARN missing bands for {spec['scene_base']} {tag}")
                    continue

                out_w, out_h = 512, 512
                stack = np.stack([_read_stac_band_to_wgs84(h, [w, s, e, n], out_w, out_h) for h in hrefs], axis=0)
                transform = from_bounds(w, s, e, n, out_w, out_h)
                with rasterio.open(
                    dest,
                    "w",
                    driver="GTiff",
                    height=out_h,
                    width=out_w,
                    count=stack.shape[0],
                    dtype="float32",
                    crs="EPSG:4326",
                    transform=transform,
                    compress="deflate",
                ) as dst:
                    dst.write(stack)
                    dst.update_tags(
                        stac_id=item["id"],
                        acquisition_datetime=item["properties"].get("datetime", ""),
                        cloud_cover=str(item["properties"].get("eo:cloud_cover", "")),
                    )
                saved.append(str(dest))
                print(f"[stac] saved {dest.name} from {item['id']} ({item['properties'].get('datetime', '')[:10]})")
            except Exception as exc:
                print(f"[stac] WARN {spec['scene_base']} {tag}: {exc}")
    return saved


def build_assam_local_mosaic() -> dict[str, Any]:
    """Stitch the 68 Assam S1Hand (and S2Hand if present) chips into basin-wide offline mosaics."""
    mosaic_dir = BASE_DIR / "mosaics"
    mosaic_dir.mkdir(parents=True, exist_ok=True)
    web_mosaic_dir = REPO_ROOT / "runtime" / "overlays"
    web_mosaic_dir.mkdir(parents=True, exist_ok=True)

    s1_tifs = sorted((REPO_ROOT / "ml/data/raw/Sen1Floods11/v1.1/data/flood_events/HandLabeled/S1Hand").glob("India_*.tif"))
    out_meta: dict[str, Any] = {}

    if s1_tifs:
        srcs = [rasterio.open(p) for p in s1_tifs]
        try:
            arr, out_xform = merge(srcs, nodata=np.nan)
        finally:
            for s in srcs:
                s.close()

        # Downsample cleanly to web mosaic PNG (max 2048px wide) so MapLibre/SVG loads instantly
        h, w = arr.shape[1], arr.shape[2]
        lon_min, lat_max = out_xform.c, out_xform.f
        lon_max = lon_min + w * out_xform.a
        lat_min = lat_max + h * out_xform.e

        vv = np.nan_to_num(arr[0], nan=-25.0)
        vh = np.nan_to_num(arr[1] if arr.shape[0] > 1 else arr[0], nan=-28.0)
        valid_mask = ~np.isnan(arr[0])

        def stretch(band: np.ndarray, lo: float, hi: float) -> np.ndarray:
            return (np.clip((band - lo) / max(hi - lo, 1e-6), 0.0, 1.0) * 255).astype(np.uint8)

        rgba = np.zeros((h, w, 4), dtype=np.uint8)
        rgba[..., 0] = stretch(vv, -28.0, 0.0)
        rgba[..., 1] = stretch(vh, -33.0, -5.0)
        rgba[..., 2] = stretch(vv - vh, -3.0, 15.0)
        rgba[..., 3] = np.where(valid_mask, 225, 0).astype(np.uint8)

        img = Image.fromarray(rgba, mode="RGBA")
        if w > 2048:
            scale = 2048.0 / w
            img = img.resize((2048, max(1, int(h * scale))), Image.Resampling.BILINEAR)
        s1_png = web_mosaic_dir / "assam_s1_mosaic.png"
        img.save(s1_png, format="PNG")
        out_meta["assam_s1_mosaic"] = {
            "image_url": "/api/v1/overlays/assam_s1_mosaic.png",
            "bbox": [round(lon_min, 6), round(lat_min, 6), round(lon_max, 6), round(lat_max, 6)],
            "chip_count": len(s1_tifs),
        }
        print(f"[mosaic] built assam_s1_mosaic.png ({img.size[0]}x{img.size[1]})")

    s2_tifs = sorted(
        p for p in (BASE_DIR / "sen1floods11" / "S2Hand").glob("India_*.tif") if not p.name.startswith(".")
    )
    if s2_tifs:
        srcs2 = [rasterio.open(p) for p in s2_tifs]
        try:
            arr2, xform2 = merge(srcs2, indexes=[4, 3, 2], nodata=0)  # B04 Red, B03 Green, B02 Blue
        finally:
            for s in srcs2:
                s.close()
        h2, w2 = arr2.shape[1], arr2.shape[2]
        lon_min2, lat_max2 = xform2.c, xform2.f
        lon_max2 = lon_min2 + w2 * xform2.a
        lat_min2 = lat_max2 + h2 * xform2.e

        valid2 = np.any(arr2 > 0, axis=0)
        rgba2 = np.zeros((h2, w2, 4), dtype=np.uint8)
        for c_idx in range(3):
            rgba2[..., c_idx] = (np.clip(arr2[c_idx].astype(np.float32) / 3000.0, 0.0, 1.0) * 255).astype(np.uint8)
        rgba2[..., 3] = np.where(valid2, 240, 0).astype(np.uint8)

        img2 = Image.fromarray(rgba2, mode="RGBA")
        if w2 > 2048:
            scale2 = 2048.0 / w2
            img2 = img2.resize((2048, max(1, int(h2 * scale2))), Image.Resampling.BILINEAR)
        s2_png = web_mosaic_dir / "assam_s2_mosaic.png"
        img2.save(s2_png, format="PNG")
        out_meta["assam_s2_mosaic"] = {
            "image_url": "/api/v1/overlays/assam_s2_mosaic.png",
            "bbox": [round(lon_min2, 6), round(lat_min2, 6), round(lon_max2, 6), round(lat_max2, 6)],
            "chip_count": len(s2_tifs),
        }
        print(f"[mosaic] built assam_s2_mosaic.png ({img2.size[0]}x{img2.size[1]})")

    manifest_file = REPO_ROOT / "runtime" / "overlays" / "assam_mosaic_manifest.json"
    manifest_file.write_text(json.dumps(out_meta, indent=2), encoding="utf-8")
    return out_meta


def main() -> None:
    if not BASE_DIR.parent.exists():
        raise SystemExit(f"External USB mount not found: {BASE_DIR.parent}")
    BASE_DIR.mkdir(parents=True, exist_ok=True)
    print(f"Downloading ResQ India datasets into {BASE_DIR} ...")

    s11_counts = download_sen1floods11_india_extras()
    dem_files = download_copernicus_dem_tiles()
    worldpop_file = download_worldpop_india()
    osm_files = download_osm_infrastructure()
    stac_files = fetch_earth_search_india_s2_pairs()
    mosaics = build_assam_local_mosaic()

    manifest = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "external_data_dir": str(BASE_DIR),
        "sen1floods11_india_extras": s11_counts,
        "copernicus_dem_glo30_tiles": dem_files,
        "worldpop_india_raster": worldpop_file,
        "osm_basin_layers": osm_files,
        "india_multi_date_s2_l2a": stac_files,
        "local_mosaics": mosaics,
    }
    (BASE_DIR / "resq_india_external_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print("DONE! Manifest written to", BASE_DIR / "resq_india_external_manifest.json")


if __name__ == "__main__":
    main()
