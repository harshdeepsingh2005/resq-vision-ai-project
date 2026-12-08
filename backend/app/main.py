"""FastAPI application entrypoint with standard error envelope and local startup."""

from __future__ import annotations

import json
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from backend.app.api.routes import router as api_router
from backend.app.core.config import settings
from backend.app.db.session import Base, SessionLocal, engine
from backend.app.models.entities import Dataset, TrainingRun
from backend.app.services.rag.knowledge_service import sync_knowledge_corpus
from backend.app.services.satellite.satellite_service import (
    import_external_india_scenes,
    import_sen1floods11_scenes,
)


def _seed_dataset_catalogue(db) -> None:
    stale = db.get(Dataset, "worldfloods")
    if stale is not None:
        db.delete(stale)

    sen1_ready = Path("ml/data/manifests/sen1floods11_manifest.csv").exists()
    holdout_ready = Path("ml/data/manifests/sen1floods11_india_holdout_manifest.csv").exists()
    defaults = [
        Dataset(
            id="sen1floods11",
            name="Sen1Floods11",
            version="v1.1",
            source_url="https://github.com/cloudtostreet/Sen1Floods11",
            licence="CC BY 4.0 (verify before redistribution)",
            modality="sar_dual_pol",
            classes_json=["background", "flood_water"],
            manifest_path="ml/data/manifests/sen1floods11_manifest.csv" if sen1_ready else "",
            status="ready" if sen1_ready else "not_downloaded",
            notes="Must download (Primary MVP): Flood segmentation using satellite imagery (446 HandLabeled S1 SAR chips).",
        ),
        Dataset(
            id="sen1floods11_india_holdout",
            name="Sen1Floods11 (India Holdout)",
            version="v1.1",
            source_url="https://github.com/cloudtostreet/Sen1Floods11",
            licence="CC BY 4.0 (verify before redistribution)",
            modality="sar_dual_pol",
            classes_json=["background", "flood_water"],
            manifest_path="ml/data/manifests/sen1floods11_india_holdout_manifest.csv" if holdout_ready else "",
            status="ready" if holdout_ready else "not_downloaded",
            notes="Event-disjoint India Assam holdout evaluation split (68 Assam S1Hand test chips, zero split leakage).",
        ),
        Dataset(
            id="floodnet",
            name="FloodNet",
            version="v1.0",
            source_url="https://github.com/BinaLab/FloodNet-Supervised_v1.0",
            licence="Academic Research Licence (verify terms)",
            modality="rgb",
            classes_json=[
                "background",
                "building_flooded",
                "building_non_flooded",
                "road_flooded",
                "road_non_flooded",
                "water",
                "tree",
                "vehicle",
                "pool",
                "grass",
            ],
            manifest_path="",
            status="not_downloaded",
            notes="Second priority: Drone imagery for flooded buildings, roads and water (2,343 images, 10 semantic classes).",
        ),
        Dataset(
            id="landslide4sense",
            name="Landslide4Sense",
            version="v1.0",
            source_url="https://zenodo.org/records/10463239",
            licence="CC BY 4.0 (verify Zenodo terms)",
            modality="multispectral_sar_dem",
            classes_json=["background", "landslide"],
            manifest_path="",
            status="not_downloaded",
            notes="Optional expansion: Landslide segmentation using multispectral imagery (~3.1 GB compressed).",
        ),
    ]
    for ds in defaults:
        existing = db.get(Dataset, ds.id)
        if existing is None:
            db.add(ds)
        else:
            existing.notes = ds.notes
            existing.classes_json = ds.classes_json
            existing.source_url = ds.source_url
            existing.modality = ds.modality
            existing.status = ds.status
            existing.manifest_path = ds.manifest_path

    summary_path = Path("ml/reports/sen1floods11_training_summary.json")
    if summary_path.exists() and db.query(TrainingRun).count() == 0:
        summary = json.loads(summary_path.read_text(encoding="utf-8"))
        db.add(
            TrainingRun(
                dataset_id="sen1floods11",
                model_name="unet_flood_baseline",
                status="evaluated",
                metrics_json=summary.get("test_metrics", {}),
                history_json=summary.get("history", []),
                checkpoint_path=summary.get("checkpoint_path", ""),
            )
        )
    db.commit()


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings.ensure_runtime_dirs()
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        sync_knowledge_corpus(db)
        _seed_dataset_catalogue(db)
        import_sen1floods11_scenes(db, max_scenes=80)
        import_external_india_scenes(db)
    yield


app = FastAPI(
    title="ResQ-Vision AI API",
    version="0.2.0",
    description="Offline-capable disaster intelligence and decision-support prototype API.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:5174", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": {
                "code": f"HTTP_{exc.status_code}",
                "message": str(exc.detail),
                "request_id": request.headers.get("x-request-id", str(uuid.uuid4())),
                "details": {},
            }
        },
    )


app.include_router(api_router)
