"""FastAPI application entrypoint with standard error envelope and local startup."""

from __future__ import annotations

import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from backend.app.api.routes import router as api_router
from backend.app.core.config import settings
from backend.app.db.session import Base, SessionLocal, engine
from backend.app.models.entities import Dataset
from backend.app.services.rag.knowledge_service import sync_knowledge_corpus


def _seed_dataset_catalogue(db) -> None:
    defaults = [
        Dataset(
            id="sen1floods11",
            name="Sen1Floods11",
            version="v1.1",
            source_url="https://github.com/cloudtostreet/Sen1Floods11",
            licence="CC BY 4.0 (verify before redistribution)",
            modality="sar_dual_pol",
            classes_json=["background", "flood_water"],
            status="not_downloaded",
            notes="Primary flood-extent segmentation dataset (Sentinel-1 SAR + Sentinel-2). Download locally to train.",
        ),
        Dataset(
            id="floodnet",
            name="FloodNet",
            version="2021",
            source_url="https://github.com/BinaLab/FloodNet-Supervised_v1.0",
            licence="Academic Research Licence (verify terms)",
            modality="rgb",
            classes_json=["background", "flooded_building", "flooded_road", "water"],
            status="not_downloaded",
            notes="Secondary high-resolution UAV post-flood imagery dataset.",
        ),
        Dataset(
            id="worldfloods",
            name="WorldFloods",
            version="v1.0",
            source_url="https://github.com/spaceml-org/ml4floods",
            licence="CC BY-NC 4.0 (verify terms)",
            modality="multispectral_rgb",
            classes_json=["land", "water", "cloud"],
            status="not_downloaded",
            notes="Optional external validation dataset for cross-region generalisation.",
        ),
    ]
    for ds in defaults:
        if db.get(Dataset, ds.id) is None:
            db.add(ds)
    db.commit()


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings.ensure_runtime_dirs()
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        sync_knowledge_corpus(db)
        _seed_dataset_catalogue(db)
    yield


app = FastAPI(
    title="ResQ-Vision AI API",
    version="0.2.0",
    description="Offline-capable disaster intelligence and decision-support prototype API.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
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
