"""Phase 1 tests: Pan-India GIS intersections, Shapely exposure, Rasterio resampling, and India holdout manifest."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest
import rasterio
from fastapi.testclient import TestClient
from rasterio.transform import from_origin
from sqlalchemy import create_engine

import backend.app.db.session as db_session
import backend.app.main as app_main
from backend.app.db.session import Base, SessionLocal, engine
from backend.app.main import app
from backend.app.models.entities import SatelliteScene
from backend.app.services.geospatial.exposure_service import analyze_exposure
from backend.app.services.geospatial.india_gis_service import (
    list_india_states,
    query_india_spatial_context,
)
from backend.app.services.satellite.satellite_service import (
    compare_scenes_temporal,
    import_sen1floods11_scenes,
    resample_band_to_reference,
)
from ml.src.datasets.flood_dataset import validate_manifest


@pytest.fixture()
def isolated_phase1_db(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    test_engine = create_engine(
        f"sqlite:///{tmp_path / 'test_p1.db'}",
        connect_args={"check_same_thread": False},
        future=True,
    )
    monkeypatch.setattr(db_session, "engine", test_engine)
    monkeypatch.setattr(app_main, "engine", test_engine)
    SessionLocal.configure(bind=test_engine)
    Base.metadata.create_all(bind=test_engine)
    try:
        yield
    finally:
        SessionLocal.configure(bind=engine)
        test_engine.dispose()


def _write_epsg4326_s1_tif(path: Path, lon_min: float, lat_max: float, sx: float, sy: float, shape: tuple[int, int] = (32, 32), vh_val: float = -24.0) -> None:
    arr = np.full((2, shape[0], shape[1]), vh_val, dtype=np.float32)
    arr[0] = -12.0
    with rasterio.open(
        path,
        "w",
        driver="GTiff",
        height=shape[0],
        width=shape[1],
        count=2,
        dtype="float32",
        crs="EPSG:4326",
        transform=from_origin(lon_min, lat_max, sx, sy),
    ) as dst:
        dst.write(arr)


def test_india_states_and_assam_spatial_context():
    states = list_india_states()
    assert len(states) == 36
    assert any(s["name"] == "Assam" for s in states)

    ctx = query_india_spatial_context(latitude=26.55, longitude=93.20, river_buffer_km=50.0)
    assert ctx["status"] == "completed"
    assert ctx["in_india_admin"] is True
    assert "Assam" in ctx["states"]
    assert any(r["name"] == "Brahmaputra" for r in ctx["nearby_rivers"])

    outside = query_india_spatial_context(latitude=0.0, longitude=0.0)
    assert outside["in_india_admin"] is False
    assert outside["states"] == []


def test_shapely_polygon_vs_coarse_bbox_exposure(tmp_path: Path):
    geojson_path = tmp_path / "towns.geojson"
    geojson_path.write_text(
        json.dumps(
            {
                "type": "FeatureCollection",
                "features": [
                    {
                        "type": "Feature",
                        "properties": {"name": "NE Corner Town", "category": "settlement", "population": 1200},
                        "geometry": {"type": "Point", "coordinates": [93.45, 26.75]},
                    }
                ],
            }
        ),
        encoding="utf-8",
    )

    # L-shaped polygon inside [93.0, 26.0, 93.5, 26.8] whose bbox includes (93.45, 26.75),
    # while the true L-polygon stays strictly outside the NE corner.
    l_poly = {
        "type": "Polygon",
        "coordinates": [[[93.0, 26.0], [93.5, 26.0], [93.5, 26.3], [93.2, 26.3], [93.2, 26.8], [93.0, 26.8], [93.0, 26.0]]],
    }
    bbox_only = analyze_exposure([93.0, 26.0, 93.5, 26.8], geojson_path)
    exact_poly = analyze_exposure([93.0, 26.0, 93.5, 26.8], geojson_path, flood_geometry=l_poly)

    assert bbox_only["method"] == "coarse_bbox_screening"
    assert bbox_only["affected_count"] == 1
    assert exact_poly["method"] == "shapely_polygon_intersection"
    assert exact_poly["affected_count"] == 0


def test_rasterio_temporal_resampling_and_strict_default(tmp_path: Path):
    pre_path = tmp_path / "pre.tif"
    post_path = tmp_path / "post_shifted_coarse.tif"
    _write_epsg4326_s1_tif(pre_path, lon_min=93.0, lat_max=26.7, sx=0.0001, sy=0.0001, shape=(32, 32), vh_val=-15.0)
    _write_epsg4326_s1_tif(post_path, lon_min=93.00005, lat_max=26.69995, sx=0.0002, sy=0.0002, shape=(16, 16), vh_val=-24.0)

    resampled = resample_band_to_reference(post_path, pre_path, band_index=2)
    assert resampled.shape == (32, 32)
    assert np.isfinite(resampled).sum() > 0

    pre_scene = SatelliteScene(
        id="pre_t", dataset_id="sen1floods11", provider="ESA", platform="Sentinel-1", sensor="C-SAR",
        product_type="GRD_IW", acquisition_at="2016-08-01", bbox_json=[93.0, 26.6968, 93.0032, 26.7],
        crs="EPSG:4326", file_path=str(pre_path), metadata_json={"vh_thresh_db": -20.0},
    )
    post_scene = SatelliteScene(
        id="post_t", dataset_id="sen1floods11", provider="ESA", platform="Sentinel-1", sensor="C-SAR",
        product_type="GRD_IW", acquisition_at="2016-08-12", bbox_json=[93.00005, 26.69675, 93.00325, 26.69995],
        crs="EPSG:4326", file_path=str(post_path), metadata_json={"vh_thresh_db": -20.0},
    )

    try:
        compare_scenes_temporal(pre_scene, post_scene, auto_resample=False)
        raise AssertionError("Strict mode should reject pixel-scale/origin mismatch")
    except ValueError:
        pass

    res = compare_scenes_temporal(pre_scene, post_scene, auto_resample=True)
    assert res["grid_alignment"] == "rasterio_bilinear_reprojected_to_pre"
    assert res["new_water_km2"] > 0.0


def test_india_holdout_manifest_and_india_scene_indexing(isolated_phase1_db):
    manifest_path = Path("ml/data/manifests/sen1floods11_india_holdout_manifest.csv")
    report = validate_manifest(manifest_path)
    assert report["valid"] is True
    assert report["event_leakage_detected"] is False
    assert report["total_samples"] == 446

    with SessionLocal() as db:
        imported = import_sen1floods11_scenes(db, max_scenes=10)
        assert imported == 10
        india_scenes = db.query(SatelliteScene).filter(SatelliteScene.id.like("India_%")).all()
        assert len(india_scenes) == 10
        assert "Assam" in india_scenes[0].metadata_json.get("india_states", [])

    with TestClient(app) as client:
        ds_ver = client.get("/api/v1/datasets/sen1floods11_india_holdout/verify")
        assert ds_ver.status_code == 200
        assert ds_ver.json()["stage"] == "ready_for_training"
        assert ds_ver.json()["valid"] is True

        r_states = client.get("/api/v1/geospatial/india/states")
        assert r_states.status_code == 200
        assert r_states.json()["total"] == 36

        r_ctx = client.post("/api/v1/geospatial/india/context", json={"latitude": 26.55, "longitude": 93.20})
        assert r_ctx.status_code == 200
        assert "Assam" in r_ctx.json()["states"]

        r_exp = client.post("/api/v1/exposure/analyze", json={"bbox": [93.05, 26.40, 93.35, 26.70], "india_layer": "india_districts"})
        assert r_exp.status_code == 200
        assert r_exp.json()["status"] == "completed"
        assert r_exp.json()["affected_count"] >= 1
