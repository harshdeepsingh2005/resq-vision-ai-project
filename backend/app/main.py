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
from backend.app.services.rag.knowledge_service import sync_knowledge_corpus


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings.ensure_runtime_dirs()
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        sync_knowledge_corpus(db)
    yield


app = FastAPI(
    title="ResQ-Vision AI API",
    version="0.1.0",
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

