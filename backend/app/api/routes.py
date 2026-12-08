"""FastAPI /api/v1 router for all 10 Disaster Intelligence Operations Centre modules."""

from __future__ import annotations

import os
import platform
import shutil
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

import httpx
import torch
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.app.api.investigation import investigation_router

from backend.app.core.config import settings
from backend.app.db.session import get_db
from backend.app.models.entities import (
    AgentEvent,
    Assessment,
    AuditEvent,
    ClaimRecord,
    CVAnalysis,
    CVReview,
    Dataset,
    Experiment,
    GeospatialLayer,
    HumanReviewDecision,
    Incident,
    KnowledgeSource,
    MapExport,
    Media,
    ModelVersion,
    RasterProcessingJob,
    RasterProduct,
    Report,
    ResourceInventory,
    SatelliteScene,
    TrainingRun,
    User,
)
from backend.app.schemas.contracts import (
    AssessmentCreate,
    AssessmentReviewCreate,
    ClaimReviewCreate,
    CVReviewCreate,
    IncidentCreate,
    IncidentUpdate,
    ReportApproval,
    ReportCreate,
)
from backend.app.services.agents.orchestrator import run_assessment_workflow
from backend.app.services.geospatial.exposure_service import analyze_exposure
from backend.app.services.geospatial.geo_service import (
    inspect_geopackage,
    inspect_tiff_metadata,
    parse_geojson_summary,
)
from backend.app.services.rag.knowledge_service import evaluate_retrieval, search_guidance
from backend.app.services.reports.report_service import (
    generate_markdown_report,
    render_simple_pdf,
    write_json_report,
)
from backend.app.services.satellite.providers import PROVIDER_REGISTRY
from backend.app.services.satellite.satellite_service import (
    compare_scenes_temporal,
    compute_geodesic_pixel_area_m2,
    compute_scene_dem_terrain,
    render_ground_truth_and_jrc_masks,
    render_s1_raster_product,
    render_s2_optical_product,
    save_georeferenced_mask_tif,
)
from ml.src.datasets.flood_dataset import validate_manifest
from backend.app.services.storage import MediaValidationError, validate_and_store_image
from ml.src.inference.predictor import MODEL_NAME, MODEL_VERSION, FloodSegmentationPredictor

router = APIRouter(prefix="/api/v1")
router.include_router(investigation_router)

_predictor: FloodSegmentationPredictor | None = None


def get_predictor() -> FloodSegmentationPredictor:
    global _predictor
    if _predictor is None:
        _predictor = FloodSegmentationPredictor(checkpoint_path=settings.ml_checkpoint_path)
    return _predictor


def get_current_user(db: Session = Depends(get_db)) -> User:
    user = db.query(User).filter(User.email == "analyst@resqvision.local").first()
    if user is None:
        user = User(
            id="user-local-analyst",
            email="analyst@resqvision.local",
            display_name="Lead Flood Analyst",
            role="analyst",
        )
        db.add(user)
        db.commit()
        db.refresh(user)
    return user


def _audit(
    db: Session,
    actor_id: str,
    action: str,
    entity_type: str,
    entity_id: str,
    incident_id: str | None = None,
    metadata: dict | None = None,
) -> None:
    db.add(
        AuditEvent(
            actor_id=actor_id,
            incident_id=incident_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            metadata_json=metadata or {},
        )
    )


class ResourceCreatePayload(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    resource_type: str = Field(min_length=2, max_length=64)
    quantity_total: int = Field(ge=0)
    quantity_available: int = Field(ge=0)
    location_label: str = Field(min_length=2, max_length=255)
    latitude: float | None = Field(default=None, ge=-90.0, le=90.0)
    longitude: float | None = Field(default=None, ge=-180.0, le=180.0)
    status: Literal["verified", "unverified", "depleted"] = "unverified"


class ExperimentCreatePayload(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    hypothesis: str = ""
    notes: str = ""


class KnowledgeAskPayload(BaseModel):
    query: str = Field(min_length=1, max_length=1000)
    incident_id: str | None = None
    top_k: int = Field(default=5, ge=1, le=10)
    history: list[dict[str, str]] = Field(default_factory=list)


@router.get("/health")
def health_check() -> dict:
    return {
        "status": "ok",
        "offline_mode": not settings.allow_remote_inference,
        "model_provider": settings.model_provider,
        "configured_chat_model": settings.ollama_chat_model,
    }


@router.get("/system/status")
def system_status(db: Session = Depends(get_db)) -> dict:
    ollama_reachable = False
    installed_models: list[dict] = []
    if settings.model_provider == "ollama":
        try:
            with httpx.Client(timeout=2.0) as client:
                resp = client.get(f"{settings.ollama_base_url.rstrip('/')}/api/tags")
                if resp.status_code == 200:
                    ollama_reachable = True
                    installed_models = [
                        {"name": m.get("name"), "size": m.get("size", 0)}
                        for m in resp.json().get("models", [])
                    ]
        except Exception:
            pass

    disk = shutil.disk_usage(Path("."))
    predictor = get_predictor()
    return {
        "backend": "ok",
        "database": "ok",
        "offline_mode": not settings.allow_remote_inference,
        "hardware": {
            "platform": platform.platform(),
            "machine": platform.machine(),
            "python": platform.python_version(),
            "cpu_count": os.cpu_count(),
            "mps_available": bool(torch.backends.mps.is_available()),
            "disk_free_gb": round(disk.free / (1024**3), 2),
        },
        "ollama": {
            "reachable": ollama_reachable,
            "base_url": settings.ollama_base_url,
            "configured_chat_model": settings.ollama_chat_model,
            "configured_embed_model": settings.ollama_embed_model,
            "installed_models": installed_models,
        },
        "cv_model": {
            "name": MODEL_NAME,
            "version": MODEL_VERSION,
            "weights_loaded": predictor.weights_loaded,
            "maturity_state": predictor.maturity_state,
            "weights_digest": predictor.weights_digest,
            "checkpoint_path": str(settings.ml_checkpoint_path),
        },
        "counts": {
            "incidents": db.query(Incident).count(),
            "media": db.query(Media).count(),
            "cv_analyses": db.query(CVAnalysis).count(),
            "assessments": db.query(Assessment).count(),
            "reports": db.query(Report).count(),
            "knowledge_sources": db.query(KnowledgeSource).count(),
            "resources": db.query(ResourceInventory).count(),
            "geospatial_layers": db.query(GeospatialLayer).count(),
        },
    }


@router.get("/system/audit")
def list_system_audit(limit: int = Query(default=50, le=200), db: Session = Depends(get_db)) -> dict:
    rows = db.query(AuditEvent).order_by(AuditEvent.created_at.desc()).limit(limit).all()
    return {
        "items": [
            {
                "id": r.id,
                "actor_id": r.actor_id,
                "incident_id": r.incident_id,
                "action": r.action,
                "entity_type": r.entity_type,
                "entity_id": r.entity_id,
                "created_at": r.created_at.isoformat(),
            }
            for r in rows
        ]
    }


@router.post("/incidents", status_code=201)
def create_incident(
    payload: IncidentCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    incident = Incident(
        title=payload.title,
        hazard_type=payload.hazard_type,
        description=payload.description,
        source_type=payload.source_type,
        reported_at=payload.reported_at or datetime.now(timezone.utc),
        location_label=payload.location.label,
        latitude=payload.location.latitude,
        longitude=payload.location.longitude,
        location_verification_status=payload.location.verification_status,
        created_by=user.id,
    )
    db.add(incident)
    db.flush()
    _audit(db, user.id, "incident.create", "incident", incident.id, incident.id)
    db.commit()
    db.refresh(incident)
    return _serialize_incident(incident)


@router.get("/incidents")
def list_incidents(
    hazard_type: str | None = Query(default=None),
    status: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> dict:
    q = db.query(Incident)
    if hazard_type:
        q = q.filter(Incident.hazard_type == hazard_type)
    if status:
        q = q.filter(Incident.status == status)
    items = q.order_by(Incident.updated_at.desc()).all()
    return {"items": [_serialize_incident(i) for i in items], "total": len(items)}


@router.get("/incidents/{incident_id}")
def get_incident(incident_id: str, db: Session = Depends(get_db)) -> dict:
    incident = db.get(Incident, incident_id)
    if not incident:
        raise HTTPException(status_code=404, detail="Incident not found.")

    media = db.query(Media).filter_by(incident_id=incident_id).order_by(Media.created_at.desc()).all()
    analyses = db.query(CVAnalysis).filter_by(incident_id=incident_id).order_by(CVAnalysis.created_at.desc()).all()
    reviews = (
        db.query(CVReview).filter(CVReview.analysis_id.in_([a.id for a in analyses])).all()
        if analyses
        else []
    )
    assessments = db.query(Assessment).filter_by(incident_id=incident_id).order_by(Assessment.created_at.desc()).all()
    claims = db.query(ClaimRecord).filter_by(incident_id=incident_id).order_by(ClaimRecord.created_at.asc()).all()
    reports = db.query(Report).filter_by(incident_id=incident_id).order_by(Report.version.desc()).all()
    audits = db.query(AuditEvent).filter_by(incident_id=incident_id).order_by(AuditEvent.created_at.desc()).all()

    return {
        **_serialize_incident(incident),
        "media": [_serialize_media(m) for m in media],
        "analyses": [_serialize_analysis(a, [r for r in reviews if r.analysis_id == a.id]) for a in analyses],
        "assessments": [_serialize_assessment(db, a) for a in assessments],
        "claims": [_serialize_claim(c) for c in claims],
        "reports": [_serialize_report(r) for r in reports],
        "audit_events": [
            {
                "id": ev.id,
                "action": ev.action,
                "entity_type": ev.entity_type,
                "entity_id": ev.entity_id,
                "created_at": ev.created_at.isoformat(),
            }
            for ev in audits
        ],
    }


@router.patch("/incidents/{incident_id}")
def update_incident(
    incident_id: str,
    payload: IncidentUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    incident = db.get(Incident, incident_id)
    if not incident:
        raise HTTPException(status_code=404, detail="Incident not found.")

    if payload.title is not None:
        incident.title = payload.title
    if payload.hazard_type is not None:
        incident.hazard_type = payload.hazard_type
    if payload.description is not None:
        incident.description = payload.description
    if payload.status is not None:
        incident.status = payload.status
    if payload.location is not None:
        incident.location_label = payload.location.label
        incident.latitude = payload.location.latitude
        incident.longitude = payload.location.longitude
        incident.location_verification_status = payload.location.verification_status

    _audit(db, user.id, "incident.update", "incident", incident.id, incident.id)
    db.commit()
    db.refresh(incident)
    return _serialize_incident(incident)


@router.post("/incidents/{incident_id}/archive")
def archive_incident(
    incident_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    incident = db.get(Incident, incident_id)
    if not incident:
        raise HTTPException(status_code=404, detail="Incident not found.")
    incident.status = "archived"
    _audit(db, user.id, "incident.archive", "incident", incident.id, incident.id)
    db.commit()
    return _serialize_incident(incident)


@router.post("/incidents/{incident_id}/media", status_code=201)
async def upload_media(
    incident_id: str,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    incident = db.get(Incident, incident_id)
    if not incident:
        raise HTTPException(status_code=404, detail="Incident not found.")

    raw = await file.read()
    try:
        stored = validate_and_store_image(raw, file.content_type)
    except MediaValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    meta = inspect_tiff_metadata(stored.full_path) if stored.mime_type == "image/tiff" else {}
    media = Media(
        incident_id=incident_id,
        storage_key=stored.storage_key,
        original_filename=file.filename or "upload.png",
        mime_type=stored.mime_type,
        file_size=stored.file_size,
        width=stored.width,
        height=stored.height,
        metadata_json=meta,
        uploaded_by=user.id,
    )
    db.add(media)
    db.flush()
    _audit(db, user.id, "media.upload", "media", media.id, incident_id)
    db.commit()
    db.refresh(media)
    return _serialize_media(media)


@router.get("/media/{media_id}/preview")
def preview_media(media_id: str, db: Session = Depends(get_db)):
    media = db.get(Media, media_id)
    if not media:
        raise HTTPException(status_code=404, detail="Media not found.")
    path = settings.upload_dir / media.storage_key
    if not path.exists():
        raise HTTPException(status_code=404, detail="Stored media file missing.")
    return FileResponse(path, media_type=media.mime_type)


@router.post("/media/{media_id}/analyses", status_code=201)
def run_cv_analysis(
    media_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    media = db.get(Media, media_id)
    if not media:
        raise HTTPException(status_code=404, detail="Media not found.")

    image_path = settings.upload_dir / media.storage_key
    if not image_path.exists():
        raise HTTPException(status_code=404, detail="Media file missing on disk.")

    predictor = get_predictor()
    analysis_id = str(uuid.uuid4())
    overlay_key = f"overlay_{analysis_id}.png"
    overlay_path = settings.overlay_dir / overlay_key

    t0 = time.perf_counter()
    prediction = predictor.predict(
        image_path=image_path,
        overlay_path=overlay_path,
        analysis_id=analysis_id,
        incident_id=media.incident_id,
        media_id=media.id,
    )
    duration_ms = int((time.perf_counter() - t0) * 1000)

    mv = (
        db.query(ModelVersion)
        .filter_by(name=MODEL_NAME, version=MODEL_VERSION, weights_digest=predictor.weights_digest)
        .first()
    )
    if mv is None:
        mv = ModelVersion(
            name=MODEL_NAME,
            version=MODEL_VERSION,
            task="semantic_segmentation",
            weights_digest=predictor.weights_digest,
            maturity_state=predictor.maturity_state,
            dataset_version=predictor.dataset_provenance,
        )
        db.add(mv)
        db.flush()

    analysis = CVAnalysis(
        id=analysis_id,
        incident_id=media.incident_id,
        media_id=media.id,
        model_version_id=mv.id,
        status="completed",
        prediction_json=prediction,
        overlay_storage_key=overlay_key,
        duration_ms=duration_ms,
    )
    db.add(analysis)
    _audit(db, user.id, "cv.analyze", "cv_analysis", analysis.id, media.incident_id)
    db.commit()
    db.refresh(analysis)
    return _serialize_analysis(analysis, [])


@router.get("/analyses/{analysis_id}/overlay")
def get_analysis_overlay(analysis_id: str, db: Session = Depends(get_db)):
    analysis = db.get(CVAnalysis, analysis_id)
    if not analysis or not analysis.overlay_storage_key:
        raise HTTPException(status_code=404, detail="Overlay not found.")
    path = settings.overlay_dir / analysis.overlay_storage_key
    if not path.exists():
        raise HTTPException(status_code=404, detail="Overlay file missing.")
    return FileResponse(path, media_type="image/png")


@router.post("/analyses/{analysis_id}/review", status_code=201)
def review_cv_analysis(
    analysis_id: str,
    payload: CVReviewCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    analysis = db.get(CVAnalysis, analysis_id)
    if not analysis:
        raise HTTPException(status_code=404, detail="CV analysis not found.")

    review = CVReview(
        analysis_id=analysis.id,
        reviewer_id=user.id,
        review_status=payload.review_status,
        correction_json=payload.correction_json,
        notes=payload.notes,
    )
    db.add(review)
    db.add(
        HumanReviewDecision(
            entity_type="cv_analysis",
            entity_id=analysis.id,
            decision=payload.review_status,
            notes=payload.notes,
            reviewer_id=user.id,
        )
    )
    db.flush()
    _audit(db, user.id, f"cv.review.{payload.review_status}", "cv_review", review.id, analysis.incident_id)
    db.commit()
    db.refresh(review)
    return {
        "id": review.id,
        "analysis_id": review.analysis_id,
        "review_status": review.review_status,
        "notes": review.notes,
        "created_at": review.created_at.isoformat(),
    }


@router.post("/incidents/{incident_id}/assessments", status_code=201)
def start_assessment(
    incident_id: str,
    payload: AssessmentCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    incident = db.get(Incident, incident_id)
    if not incident:
        raise HTTPException(status_code=404, detail="Incident not found.")

    assessment = run_assessment_workflow(
        db=db,
        incident=incident,
        analysis_ids=payload.analysis_ids,
        include_guidance=payload.include_guidance,
        include_geospatial=payload.include_geospatial,
        include_resource_planning=payload.include_resource_planning,
        actor_id=user.id,
        arm=payload.arm,
        scene_ids=payload.scene_ids,
    )
    _audit(db, user.id, "assessment.run", "assessment", assessment.id, incident_id)
    db.commit()
    return _serialize_assessment(db, assessment)


@router.post("/assessments/{assessment_id}/review")
def review_assessment(
    assessment_id: str,
    payload: AssessmentReviewCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    assessment = db.get(Assessment, assessment_id)
    if not assessment:
        raise HTTPException(status_code=404, detail="Assessment not found.")

    assessment.human_review_status = payload.decision
    assessment.review_notes = payload.notes
    assessment.status = "completed" if payload.decision in {"approved", "edited"} else "rejected"
    if payload.edited_result is not None:
        assessment.result_json = payload.edited_result

    db.add(
        HumanReviewDecision(
            entity_type="assessment",
            entity_id=assessment.id,
            decision=payload.decision,
            notes=payload.notes,
            reviewer_id=user.id,
        )
    )
    _audit(db, user.id, f"assessment.review.{payload.decision}", "assessment", assessment.id, assessment.incident_id)
    db.commit()
    db.refresh(assessment)
    return _serialize_assessment(db, assessment)


@router.get("/guidance/search")
def guidance_search(
    q: str = Query(..., min_length=1),
    hazard_type: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> dict:
    results = search_guidance(db, query=q, hazard_type=hazard_type, top_k=6)
    sources = db.query(KnowledgeSource).all()
    return {
        "results": results,
        "sources": [
            {
                "id": s.id,
                "title": s.title,
                "publisher": s.publisher,
                "published_at": s.published_at,
                "hazard_type": s.hazard_type,
                "region": s.region,
                "licence": s.licence,
                "is_active": s.is_active,
            }
            for s in sources
        ],
    }


@router.get("/live/flood-check")
def live_flood_check(
    lat: float = Query(..., ge=-90.0, le=90.0),
    lon: float = Query(..., ge=-180.0, le=180.0),
    label: str | None = Query(default=None),
) -> dict:
    from backend.app.services.live_flood import check_live_flood_point

    return check_live_flood_point(lat=lat, lon=lon, label=label)


@router.get("/live/india-watch")
def live_india_watch(limit: int = Query(default=10, ge=1, le=10)) -> dict:
    from backend.app.services.live_flood import get_india_live_watch

    return get_india_live_watch(max_points=limit)


@router.post("/knowledge/ask")
def knowledge_ask(payload: KnowledgeAskPayload, db: Session = Depends(get_db)) -> dict:
    """Conversational RAG Q&A grounded in NDMA/CWC/NRSC guidance, live flood watch, and model predictions."""
    import json
    from pathlib import Path
    from backend.app.services.agents.llm_client import try_ollama_chat
    from backend.app.services.live_flood import check_live_flood_point, get_india_live_watch

    q_clean = payload.query.strip()
    q_lower = q_clean.lower()

    # 1. Natural greeting / capability conversation
    greeting_tokens = {"hi", "hello", "hey", "namaste", "hii", "hiii", "yo", "hola"}
    is_greeting = q_lower.rstrip("!?.") in greeting_tokens or any(
        phrase in q_lower
        for phrase in ("what can you", "who are you", "how can you help", "what do you do", "help me", "good morning", "good evening", "good afternoon")
    )
    if is_greeting:
        inc_count = db.query(Incident).count()
        scene_count = db.query(SatelliteScene).count()
        return {
            "query": payload.query,
            "answer": (
                "Hello! I'm ResQ AI, your disaster intelligence assistant for India.\n\n"
                "Here is what I can help you with:\n"
                f"• Live flood & weather watch: Check real-time river discharge and 24h/72h rainfall across Indian states (Assam, Bihar, Punjab, Haryana, Kerala, UP, West Bengal, Odisha).\n"
                f"• Active disaster projects ({inc_count} tracked): Ask where floods, landslides, forest fires, or seismic alerts are active.\n"
                f"• Satellite & AI predictions ({scene_count} scans): Check U-Net flood segmentation results, 7-day river peak forecasts, and model accuracy.\n"
                "• Official safety & rescue guidance: Ask about NDMA evacuation steps, CWC danger levels, relief camps, and rescue coordination.\n\n"
                "Try asking: \"Where are floods or elevated river levels right now?\" or \"What are the latest flood predictions and accuracy?\""
            ),
            "citations": [],
            "chunks": [],
            "live_watch": None,
            "model_used": "conversational-assistant",
            "grounded": True,
        }

    chunks = search_guidance(db, query=q_clean, top_k=payload.top_k)

    requested_hazard = next((h for h in ("earthquake", "landslide", "fire", "flood") if h in q_lower), None)
    all_incidents = db.query(Incident).order_by(Incident.created_at.desc()).limit(12).all()
    relevant_incidents = (
        [i for i in all_incidents if i.hazard_type == requested_hazard]
        if requested_hazard
        else all_incidents
    )
    incidents_lines = [
        f"- [{i.hazard_type.upper()}] {i.title} | Location: {i.location_label or 'Unknown'} | Status: {i.status}"
        + (f" ({i.latitude:.2f}, {i.longitude:.2f})" if i.latitude is not None and i.longitude is not None else "")
        + f" — {i.description}"
        for i in relevant_incidents
    ]
    incidents_block = "Tracked Disaster Projects in System:\n" + ("\n".join(incidents_lines) if incidents_lines else "None logged yet.")

    india_scenes = db.query(SatelliteScene).filter(
        SatelliteScene.id.ilike("%india%") | SatelliteScene.id.ilike("%assam%") | SatelliteScene.id.ilike("%bihar%") | SatelliteScene.id.ilike("%punjab%")
    ).limit(20).all()
    scene_regions = sorted({
        str((s.metadata_json or {}).get("location") or s.id.split("_")[0])
        for s in india_scenes
    })

    flood_or_river_intent = any(
        kw in q_lower
        for kw in (
            "where", "state", "district", "region", "river", "danger", "level", "above",
            "rising", "overflow", "rain", "weather", "status", "alert", "warning", "watch",
            "assam", "bihar", "punjab", "kerala", "haryana", "odisha", "bengal", "uttar",
            "live", "now", "current", "today", "flood", "immediate", "notice",
        )
    )
    location_intent = flood_or_river_intent or requested_hazard is not None
    fetch_live_rivers = flood_or_river_intent and requested_hazard not in ("earthquake", "landslide", "fire")
    prediction_intent = any(
        kw in q_lower
        for kw in ("predict", "forecast", "accuracy", "metric", "model", "unet", "u-net", "iou", "dice", "peak", "7-day", "7 day", "next", "confidence", "flooded", "area", "segmentation")
    )

    live_summary_lines: list[str] = []
    live_watch_data: dict | None = None
    if fetch_live_rivers or prediction_intent:
        live_watch_data = get_india_live_watch(max_points=10)
        for item in live_watch_data.get("items", []):
            if item.get("live_available"):
                live_summary_lines.append(
                    f"- {item['state']} ({item['district']}, {item['river']}): Risk={item['risk_level']}, "
                    f"Now={item.get('river_discharge_m3s')} m³/s, 7d Peak={item.get('river_discharge_peak_7d_m3s')} m³/s, "
                    f"Rain 24h={item.get('rain_24h_mm')} mm, 72h={item.get('rain_72h_mm')} mm"
                )

    # Prediction & CV model metrics context
    prediction_lines: list[str] = []
    if prediction_intent or payload.incident_id:
        recent_cv = db.query(CVAnalysis).order_by(CVAnalysis.created_at.desc()).limit(5).all()
        for cv in recent_cv:
            prediction_lines.append(
                f"- CV Segmentation ({cv.model_version}, scene={cv.scene_id or 'uploaded'}): "
                f"flood_area={cv.flood_area_pct:.1f}%, confidence={cv.confidence_score:.2f}"
            )
        train_path = Path("ml/reports/sen1floods11_training_summary.json")
        if train_path.exists():
            try:
                tr = json.loads(train_path.read_text(encoding="utf-8")).get("test_metrics", {})
                if tr:
                    prediction_lines.append(
                        f"- U-Net Sen1Floods11 Test (105 chips): Flood IoU={tr.get('class_1_iou')}, Dice/F1={tr.get('class_1_dice')}, "
                        f"Precision={tr.get('class_1_precision')}, Recall={tr.get('class_1_recall')}"
                    )
            except Exception:
                pass
        assam_path = Path("ml/reports/india_assam_evaluation.json")
        if assam_path.exists():
            try:
                ae = json.loads(assam_path.read_text(encoding="utf-8"))
                u28 = ae.get("india_unseen_28_chips", {})
                if u28:
                    prediction_lines.append(
                        f"- U-Net India Assam Unseen (28 chips): Flood IoU={u28.get('class_1_iou')}, Dice/F1={u28.get('class_1_dice')}, "
                        f"Precision={u28.get('class_1_precision')}, Recall={u28.get('class_1_recall')}"
                    )
            except Exception:
                pass

    incident_summary = ""
    if payload.incident_id:
        inc = db.query(Incident).filter_by(id=payload.incident_id).first()
        if inc:
            live_inc_txt = ""
            if inc.latitude is not None and inc.longitude is not None:
                pt = check_live_flood_point(inc.latitude, inc.longitude, label=inc.location_label or inc.title)
                if pt.get("live_available"):
                    live_inc_txt = (
                        f" | Live check: Risk={pt['risk_level']}, River={pt.get('river_discharge_m3s')} m³/s, "
                        f"7d Peak={pt.get('river_discharge_peak_7d_m3s')} m³/s, Rain 24h={pt.get('rain_24h_mm')} mm"
                    )
            incident_summary = f"Selected Project: [{inc.hazard_type}] {inc.title} ({inc.location_label or 'India'}, status={inc.status}{live_inc_txt}). {inc.description or ''}"

    history_block = ""
    if payload.history:
        turns = [
            f"{'User' if h.get('role') == 'user' else 'ResQ AI'}: {str(h.get('text', ''))[:260]}"
            for h in payload.history[-4:]
            if h.get("text")
        ]
        if turns:
            history_block = "Recent Conversation:\n" + "\n".join(turns) + "\n\n"

    context_block = "\n\n".join(
        f"[{c['source_id']} | {c['title']} - {c['section']}]\n{c['text']}"
        for c in chunks
    )
    live_block = "Live India State & River Watch:\n" + ("\n".join(live_summary_lines) if live_summary_lines else "Live feed offline.")
    pred_block = "Flood Segmentation & Forecast Predictions:\n" + ("\n".join(prediction_lines) if prediction_lines else "No segmentation runs recorded yet.")

    answer_text = ""
    model_used = "grounded-extractive-fallback"
    system_prompt = (
        "You are ResQ AI, a conversational, accurate disaster-intelligence assistant for India.\n"
        "Answer the user's specific question directly in natural, plain English using ONLY the verified data below.\n"
        "Rules:\n"
        "- Do NOT repeat previous answers verbatim; directly address what the user just asked.\n"
        "- If the user asks about a specific hazard (e.g. earthquake, landslide, fire), focus on that hazard's tracked projects and facts, and honestly note if live seismic/fire telemetry is not connected.\n"
        "- When reporting live river watch data, state exact m³/s discharge, rainfall mm, and GloFAS risk level (Normal/Elevated/High); never claim official CWC meter-level Danger Level is exceeded unless provided.\n"
        "- When citing guidance documents, include the source ID in brackets like [SRC-NDMA-FLOOD-2019].\n\n"
        f"{incident_summary}\n\n"
        f"{incidents_block}\n\n"
        f"Indexed Indian Satellite Flood Regions: {', '.join(scene_regions) if scene_regions else 'Assam, Bihar, Punjab'}\n\n"
        f"{live_block}\n\n"
        f"{pred_block}\n\n"
        f"Verified Guidance Excerpts:\n{context_block}"
    )
    chat_messages: list[dict[str, str]] = [{"role": "system", "content": system_prompt}]
    for h in payload.history[-6:]:
        role = "user" if h.get("role") == "user" else "assistant"
        txt = str(h.get("text") or "").strip()
        if txt:
            chat_messages.append({"role": role, "content": txt[:600]})
    chat_messages.append({"role": "user", "content": q_clean})

    ollama_reply, tel = try_ollama_chat(chat_messages, timeout_s=35.0)
    if ollama_reply:
        answer_text = ollama_reply
        model_used = str(tel.get("model") or settings.ollama_chat_model)

    if not answer_text:
        parts: list[str] = []
        if prediction_intent and prediction_lines:
            parts.append("Model & Segmentation Predictions:\n" + "\n".join(f"• {l[2:]}" for l in prediction_lines))
        if requested_hazard in ("earthquake", "landslide", "fire"):
            if relevant_incidents:
                inc_txt = "\n".join(
                    f"• {i.title} ({i.location_label or 'India'}, status={i.status}): {i.description}"
                    for i in relevant_incidents
                )
                parts.append(f"Tracked {requested_hazard.title()} Projects:\n{inc_txt}")
            parts.append(f"Note: Live {requested_hazard} sensor feeds are not streamed in this offline prototype; only local project records are shown.")
        elif location_intent:
            if live_watch_data and live_watch_data.get("items"):
                items = [it for it in live_watch_data["items"] if it.get("live_available")]
                high_items = [it for it in items if it.get("risk_level") == "High"]
                elev_items = [it for it in items if it.get("risk_level") == "Elevated"]
                if high_items or elev_items:
                    flagged = high_items + elev_items
                    lines = [
                        f"• {it['river']} ({it['district']}, {it['state']}): {it['risk_level']} — "
                        f"Now {it.get('river_discharge_m3s')} m³/s (7d peak {it.get('river_discharge_peak_7d_m3s')} m³/s, Rain 24h {it.get('rain_24h_mm')} mm)"
                        for it in flagged
                    ]
                    parts.append(
                        f"Live River Status ({len(high_items)} High, {len(elev_items)} Elevated out of {len(items)} monitored Indian rivers):\n"
                        + "\n".join(lines)
                        + "\n(Note: Live risk uses Open-Meteo GloFAS river discharge & rainfall; official CWC station Danger Level in meters is not streamed directly.)"
                    )
                elif items:
                    top_flows = sorted(items, key=lambda x: float(x.get("river_discharge_m3s") or 0.0), reverse=True)[:4]
                    lines = [
                        f"• {it['river']} ({it['district']}, {it['state']}): Normal — "
                        f"{it.get('river_discharge_m3s')} m³/s (7d peak {it.get('river_discharge_peak_7d_m3s')} m³/s, Rain 24h {it.get('rain_24h_mm')} mm)"
                        for it in top_flows
                    ]
                    parts.append(
                        f"Live River Status: All {len(items)} monitored Indian rivers are currently within Normal flow (none at High or Elevated).\n"
                        "Highest current flows:\n" + "\n".join(lines)
                        + "\n(Note: Live risk uses Open-Meteo GloFAS discharge & rainfall; official CWC station Danger Level in meters is not streamed directly.)"
                    )
            if relevant_incidents and not any(k in q_lower for k in ("river", "danger", "level")):
                inc_txt = "\n".join(f"• [{i.hazard_type.upper()}] {i.title} — {i.location_label or 'India'} ({i.status})" for i in relevant_incidents[:6])
                parts.append(f"Tracked Disaster Projects Across India:\n{inc_txt}")
        if chunks and not (location_intent and live_watch_data and live_watch_data.get("live_connected")):
            lead = chunks[0]
            supporting = "\n".join(
                f"• {c['text'].strip()[:220]}{'...' if len(c['text'].strip()) > 220 else ''} [{c['source_id']}]"
                for c in chunks[:2]
            )
            parts.append(f"Guidance from {lead['title']} ({lead['publisher']}):\n{supporting}")

        answer_text = "\n\n".join(parts) if parts else (
            "I couldn't find an exact match for that yet. You can ask me:\n"
            "• \"Hi, what can you help with?\"\n"
            "• \"Which rivers are at elevated or high risk right now?\"\n"
            "• \"What are the latest flood predictions and model accuracy?\""
        )

    citations = [
        {
            "source_id": c["source_id"],
            "title": c["title"],
            "publisher": c["publisher"],
            "section": c["section"],
            "score": c["score"],
        }
        for c in chunks
    ]
    return {
        "query": payload.query,
        "answer": answer_text,
        "citations": citations,
        "chunks": chunks,
        "live_watch": live_watch_data,
        "model_used": model_used,
        "grounded": bool(ollama_reply) or bool(parts),
    }


@router.get("/incidents/{incident_id}/claims")
def list_incident_claims(incident_id: str, db: Session = Depends(get_db)) -> dict:
    claims = db.query(ClaimRecord).filter_by(incident_id=incident_id).order_by(ClaimRecord.created_at.asc()).all()
    return {"items": [_serialize_claim(c) for c in claims], "total": len(claims)}


@router.post("/claims/{claim_id}/review")
def review_claim(
    claim_id: str,
    payload: ClaimReviewCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    claim = db.get(ClaimRecord, claim_id)
    if not claim:
        raise HTTPException(status_code=404, detail="Claim record not found.")

    claim.reviewer_decision = payload.decision
    claim.reviewer_notes = payload.notes
    claim.reviewed_by = user.id
    claim.reviewed_at = datetime.now(timezone.utc)
    if payload.edited_claim_text is not None and payload.decision == "edited":
        claim.claim_text = payload.edited_claim_text

    db.add(
        HumanReviewDecision(
            entity_type="claim",
            entity_id=claim.id,
            decision=payload.decision,
            notes=payload.notes,
            reviewer_id=user.id,
        )
    )
    _audit(db, user.id, f"claim.review.{payload.decision}", "claim", claim.id, claim.incident_id)
    db.commit()
    db.refresh(claim)
    return _serialize_claim(claim)


@router.post("/guidance/evaluate")
def evaluate_guidance_retrieval(payload: dict, db: Session = Depends(get_db)) -> dict:
    queries = payload.get("queries", [])
    top_k = int(payload.get("top_k", 5))
    return evaluate_retrieval(db, queries, top_k=top_k)


@router.get("/guidance/sources")
def list_guidance_sources(db: Session = Depends(get_db)) -> dict:
    sources = db.query(KnowledgeSource).all()
    return {
        "items": [
            {
                "id": s.id,
                "title": s.title,
                "publisher": s.publisher,
                "published_at": s.published_at,
                "source_url": s.source_url,
                "hazard_type": s.hazard_type,
                "region": s.region,
                "licence": s.licence,
                "is_active": s.is_active,
            }
            for s in sources
        ]
    }


@router.get("/datasets")
def list_datasets(db: Session = Depends(get_db)) -> dict:
    items = db.query(Dataset).all()
    return {
        "items": [
            {
                "id": d.id,
                "name": d.name,
                "version": d.version,
                "source_url": d.source_url,
                "licence": d.licence,
                "modality": d.modality,
                "classes": d.classes_json,
                "status": d.status,
                "notes": d.notes,
            }
            for d in items
        ]
    }


@router.get("/ml/overview")
def ml_overview(db: Session = Depends(get_db)) -> dict:
    predictor = get_predictor()
    models = db.query(ModelVersion).order_by(ModelVersion.created_at.desc()).all()
    runs = db.query(TrainingRun).order_by(TrainingRun.created_at.desc()).all()
    experiments = db.query(Experiment).order_by(Experiment.created_at.desc()).all()
    return {
        "active_model": {
            "name": MODEL_NAME,
            "version": MODEL_VERSION,
            "weights_loaded": predictor.weights_loaded,
            "maturity_state": predictor.maturity_state,
            "weights_digest": predictor.weights_digest,
            "device": str(predictor.device),
        },
        "models": [
            {
                "id": m.id,
                "name": m.name,
                "version": m.version,
                "task": m.task,
                "weights_digest": m.weights_digest,
                "maturity_state": m.maturity_state,
                "dataset_version": m.dataset_version,
                "created_at": m.created_at.isoformat(),
            }
            for m in models
        ],
        "training_runs": [
            {
                "id": r.id,
                "model_name": r.model_name,
                "status": r.status,
                "metrics": r.metrics_json,
                "created_at": r.created_at.isoformat(),
            }
            for r in runs
        ],
        "experiments": [
            {
                "id": e.id,
                "title": e.title,
                "hypothesis": e.hypothesis,
                "status": e.status,
                "notes": e.notes,
                "created_at": e.created_at.isoformat(),
            }
            for e in experiments
        ],
    }


@router.get("/ml/india-evaluation")
def get_india_ml_evaluation() -> dict:
    eval_path = Path("ml/reports/india_assam_evaluation.json")
    if not eval_path.exists():
        return {"available": False, "reason": "ml/reports/india_assam_evaluation.json not generated yet."}
    import json as _json

    return {"available": True, **_json.loads(eval_path.read_text(encoding="utf-8"))}


@router.post("/ml/experiments", status_code=201)
def create_experiment(
    payload: ExperimentCreatePayload,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    exp = Experiment(title=payload.title, hypothesis=payload.hypothesis, notes=payload.notes)
    db.add(exp)
    db.flush()
    _audit(db, user.id, "experiment.create", "experiment", exp.id)
    db.commit()
    return {"id": exp.id, "title": exp.title, "hypothesis": exp.hypothesis, "status": exp.status}


@router.get("/geospatial/layers")
def list_geospatial_layers(db: Session = Depends(get_db)) -> dict:
    layers = db.query(GeospatialLayer).order_by(GeospatialLayer.created_at.desc()).all()
    return {
        "items": [
            {
                "id": l.id,
                "incident_id": l.incident_id,
                "name": l.name,
                "layer_type": l.layer_type,
                "crs": l.crs,
                "source_name": l.source_name,
                "bbox": l.bbox_json,
                "metadata": l.metadata_json,
                "created_at": l.created_at.isoformat(),
            }
            for l in layers
        ]
    }


@router.post("/geospatial/layers", status_code=201)
async def upload_geospatial_layer(
    name: str = Form(...),
    incident_id: str | None = Form(default=None),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    settings.ensure_runtime_dirs()
    raw = await file.read()
    fname = (file.filename or "layer.geojson").lower()
    storage_key = f"geo_{uuid.uuid4().hex[:10]}_{Path(fname).name}"
    dest = settings.upload_dir / storage_key
    dest.write_bytes(raw)

    if fname.endswith((".geojson", ".json")):
        layer_type = "geojson"
        meta = parse_geojson_summary(raw.decode("utf-8"))
        bbox = meta.get("bbox", [])
        crs = meta.get("crs", "EPSG:4326")
    elif fname.endswith(".gpkg"):
        layer_type = "geopackage"
        meta = inspect_geopackage(dest)
        first = meta["layers"][0] if meta.get("layers") else {}
        bbox = first.get("bbox", [])
        crs = f"EPSG:{first.get('srs_id', 4326)}"
    else:
        layer_type = "geotiff"
        meta = inspect_tiff_metadata(dest)
        bbox = []
        crs = "Image Pixel Space"

    layer = GeospatialLayer(
        incident_id=incident_id or None,
        name=name,
        layer_type=layer_type,
        crs=crs,
        source_name=file.filename or "local_upload",
        storage_key=storage_key,
        bbox_json=bbox,
        metadata_json=meta,
    )
    db.add(layer)
    db.flush()
    _audit(db, user.id, "geospatial.upload", "geospatial_layer", layer.id, incident_id)
    db.commit()
    return {
        "id": layer.id,
        "name": layer.name,
        "layer_type": layer.layer_type,
        "crs": layer.crs,
        "bbox": layer.bbox_json,
        "metadata": layer.metadata_json,
    }


@router.get("/satellite/scenes")
def list_satellite_scenes(
    sensor: str | None = Query(default=None),
    location: str | None = Query(default=None),
    limit: int = Query(default=140, le=500),
    db: Session = Depends(get_db),
) -> dict:
    from sqlalchemy import case

    q = db.query(SatelliteScene)
    if sensor:
        q = q.filter(SatelliteScene.sensor == sensor)
    if location:
        q = q.filter(SatelliteScene.id.ilike(f"%{location}%"))
    items = (
        q.order_by(
            case(
                (SatelliteScene.id.ilike("Assam%"), 0),
                (SatelliteScene.id.ilike("Bihar%"), 0),
                (SatelliteScene.id.ilike("Punjab%"), 0),
                (SatelliteScene.id.ilike("India%"), 1),
                else_=2,
            ),
            SatelliteScene.acquisition_at.desc(),
            SatelliteScene.id.asc(),
        )
        .limit(limit)
        .all()
    )
    return {
        "items": [
            {
                "id": s.id,
                "dataset_id": s.dataset_id,
                "provider": s.provider,
                "platform": s.platform,
                "sensor": s.sensor,
                "product_type": s.product_type,
                "acquisition_at": s.acquisition_at,
                "bbox": s.bbox_json,
                "footprint": s.footprint_json,
                "crs": s.crs,
                "resolution_m": s.resolution_m,
                "bands": s.bands_json,
                "cloud_cover": s.cloud_cover,
                "processing_level": s.processing_level,
                "licence": s.licence,
                "checksum": s.checksum,
                "status": s.status,
                "qc_status": s.qc_status,
                "metadata": s.metadata_json,
            }
            for s in items
        ],
        "total": len(items),
    }


@router.get("/satellite/scenes/{scene_id}")
def get_satellite_scene(scene_id: str, db: Session = Depends(get_db)) -> dict:
    s = db.get(SatelliteScene, scene_id)
    if not s:
        raise HTTPException(status_code=404, detail="Satellite scene not found.")
    products = db.query(RasterProduct).filter_by(scene_id=scene_id).order_by(RasterProduct.created_at.desc()).all()
    jobs = db.query(RasterProcessingJob).filter_by(scene_id=scene_id).order_by(RasterProcessingJob.started_at.desc()).all()
    return {
        "id": s.id,
        "dataset_id": s.dataset_id,
        "provider": s.provider,
        "platform": s.platform,
        "sensor": s.sensor,
        "product_type": s.product_type,
        "acquisition_at": s.acquisition_at,
        "bbox": s.bbox_json,
        "footprint": s.footprint_json,
        "crs": s.crs,
        "resolution_m": s.resolution_m,
        "bands": s.bands_json,
        "processing_level": s.processing_level,
        "licence": s.licence,
        "checksum": s.checksum,
        "status": s.status,
        "qc_status": s.qc_status,
        "metadata": s.metadata_json,
        "products": [
            {
                "id": p.id,
                "product_type": p.product_type,
                "preset_name": p.preset_name,
                "image_url": f"/api/v1/satellite/products/{p.id}/image",
                "bbox": p.bbox_json,
                "crs": p.crs,
                "area_km2": p.area_km2,
                "created_at": p.created_at.isoformat(),
            }
            for p in products
        ],
        "jobs": [
            {
                "id": j.id,
                "algorithm": j.algorithm,
                "status": j.status,
                "started_at": j.started_at.isoformat(),
                "qc": j.qc_json,
            }
            for j in jobs
        ],
    }


@router.post("/satellite/scenes/{scene_id}/render", status_code=201)
def render_satellite_scene(
    scene_id: str,
    preset: str = Query(default="s1_vv"),
    contrast: float = Query(default=1.0, ge=0.2, le=3.0),
    brightness: float = Query(default=0.0, ge=-0.5, le=0.5),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    scene = db.get(SatelliteScene, scene_id)
    if not scene:
        raise HTTPException(status_code=404, detail="Satellite scene not found.")
    try:
        if preset.startswith("s2_"):
            product, job = render_s2_optical_product(db, scene, preset=preset, contrast=contrast, brightness=brightness)
        else:
            product, job = render_s1_raster_product(db, scene, preset=preset, contrast=contrast, brightness=brightness)
    except (FileNotFoundError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    _audit(db, user.id, f"satellite.render.{preset}", "raster_product", product.id)
    db.commit()
    return {
        "product": {
            "id": product.id,
            "scene_id": product.scene_id,
            "product_type": product.product_type,
            "preset_name": product.preset_name,
            "image_url": f"/api/v1/satellite/products/{product.id}/image",
            "bbox": product.bbox_json,
            "crs": product.crs,
            "area_km2": product.area_km2,
        },
        "job": {"id": job.id, "algorithm": job.algorithm, "status": job.status, "qc": job.qc_json},
    }


@router.get("/satellite/scenes/{scene_id}/comparison-layers")
def get_scene_comparison_layers(scene_id: str, db: Session = Depends(get_db)) -> dict:
    scene = db.get(SatelliteScene, scene_id)
    if not scene:
        raise HTTPException(status_code=404, detail="Satellite scene not found.")
    ref_masks = render_ground_truth_and_jrc_masks(db, scene)
    terrain = compute_scene_dem_terrain(db, scene)
    return {
        "scene_id": scene_id,
        "reference_layers": ref_masks.get("layers", []),
        "terrain": terrain,
        "external_usb_mounted": settings.has_external_data,
    }


@router.get("/satellite/mosaics")
def get_satellite_mosaics() -> dict:
    import json as _json

    manifest_path = settings.overlay_dir / "assam_mosaic_manifest.json"
    mosaics = _json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {}
    return {
        "mosaics": mosaics,
        "external_usb_mounted": settings.has_external_data,
    }


@router.get("/overlays/{filename}")
def get_overlay_asset(filename: str):
    safe_name = Path(filename).name
    path = (settings.overlay_dir / safe_name).resolve()
    if path.parent != settings.overlay_dir.resolve() or not path.exists():
        raise HTTPException(status_code=404, detail="Overlay file not found.")
    media = "image/png" if path.suffix.lower() == ".png" else "application/octet-stream"
    return FileResponse(path, media_type=media)


@router.post("/satellite/scenes/{scene_id}/segment", status_code=201)
def segment_satellite_scene(
    scene_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    scene = db.get(SatelliteScene, scene_id)
    if not scene:
        raise HTTPException(status_code=404, detail="Satellite scene not found.")
    tif_path = Path(scene.file_path)
    if not tif_path.exists():
        raise HTTPException(status_code=404, detail="Scene GeoTIFF missing on disk.")

    predictor = get_predictor()
    out_key = f"sat_unet_{scene.id}_{uuid.uuid4().hex[:6]}.png"
    out_path = settings.overlay_dir / out_key
    prediction = predictor.predict(
        image_path=tif_path,
        overlay_path=out_path,
        analysis_id=out_key,
        incident_id="satellite_catalogue",
        media_id=scene.id,
        transparent_only=True,
    )
    flood_cls = next((c for c in prediction["predictions"]["classes"] if c["label"] == "flood_water"), {})
    frac = float(flood_cls.get("pixel_fraction", 0.0))
    geo_px = compute_geodesic_pixel_area_m2(tif_path)
    pixel_area_m2 = geo_px["pixel_area_m2"]
    w = int(scene.metadata_json.get("width", 512))
    h = int(scene.metadata_json.get("height", 512))
    total_area_km2 = (w * h * pixel_area_m2) / 1_000_000.0 if pixel_area_m2 else None
    est_area_km2 = round(frac * total_area_km2, 4) if total_area_km2 is not None else None

    # Save companion georeferenced GeoTIFF binary mask preserving source affine tags
    tif_key = f"sat_unet_{scene.id}_{uuid.uuid4().hex[:6]}.tif"
    tif_out_path = settings.overlay_dir / tif_key
    import numpy as _np
    from PIL import Image as _Image
    from backend.app.services.satellite.satellite_service import compute_dem_flat_mask

    with _Image.open(out_path) as ov_im:
        ov_arr = _np.asarray(ov_im.convert("RGBA"))
        # Cyan overlay pixels have alpha > 0 and blue > 150
        bin_mask = ((ov_arr[:, :, 3] > 0) & (ov_arr[:, :, 2] > 150)).astype(_np.uint8)

    terrain_filtered = False
    pre_scene_filtered = False
    flat_mask = compute_dem_flat_mask(scene, bin_mask.shape, max_slope_deg=8.0)
    if flat_mask is not None:
        bin_mask = (bin_mask.astype(bool) & flat_mask).astype(_np.uint8)
        terrain_filtered = True

    if scene.id.endswith("_post"):
        pre_scene = db.get(SatelliteScene, f"{scene.id[:-5]}_pre")
        if pre_scene and Path(pre_scene.file_path).exists():
            try:
                import tifffile as _tif

                pre_arr = _tif.imread(pre_scene.file_path)
                if pre_arr.ndim == 3 and pre_arr.shape[2] <= 16 and pre_arr.shape[0] > 16:
                    pre_arr = _np.transpose(pre_arr, (2, 0, 1))
                if pre_arr.ndim == 3 and pre_arr.shape[0] >= 4:
                    g = pre_arr[1].astype(_np.float32)
                    n = pre_arr[7].astype(_np.float32) if pre_arr.shape[0] >= 8 else pre_arr[3].astype(_np.float32)
                    pre_ndwi = _np.where(_np.abs(g + n) > 1e-6, (g - n) / (g + n), 0.0)
                    pre_water = ((g + n) > 0) & (pre_ndwi > 0.05)
                else:
                    vh = pre_arr[1] if (pre_arr.ndim == 3 and pre_arr.shape[0] >= 2) else pre_arr
                    pre_water = _np.isfinite(vh) & (vh < -20.0)
                pre_img = _Image.fromarray(pre_water.astype(_np.uint8) * 255, mode="L").resize(
                    (bin_mask.shape[1], bin_mask.shape[0]), _Image.Resampling.NEAREST
                )
                pre_water_resized = _np.asarray(pre_img) > 127
                bin_mask = (bin_mask.astype(bool) & (~pre_water_resized)).astype(_np.uint8)
                pre_scene_filtered = True
            except Exception:
                pass

    if terrain_filtered or pre_scene_filtered:
        frac = float(_np.mean(bin_mask > 0))
        est_area_km2 = round(frac * total_area_km2, 4) if total_area_km2 is not None else None
        filtered_rgba = _np.zeros((bin_mask.shape[0], bin_mask.shape[1], 4), dtype=_np.uint8)
        filtered_rgba[bin_mask > 0] = [6, 182, 212, 185]
        _Image.fromarray(filtered_rgba, mode="RGBA").save(out_path, format="PNG")

    save_georeferenced_mask_tif(tif_path, bin_mask, tif_out_path)

    product = RasterProduct(
        scene_id=scene.id,
        product_type="unet_flood_segmentation",
        preset_name="unet_sar_mask",
        storage_key=out_key,
        bbox_json=scene.bbox_json,
        crs=scene.crs,
        area_km2=est_area_km2,
        metadata_json={
            "prediction": prediction,
            "geotiff_key": tif_key,
            "terrain_filtered": terrain_filtered,
            "pre_scene_filtered": pre_scene_filtered,
        },
    )
    db.add(product)
    db.flush()
    _audit(db, user.id, "satellite.segment.unet", "raster_product", product.id)
    db.commit()
    return {
        "product_id": product.id,
        "image_url": f"/api/v1/satellite/products/{product.id}/image",
        "geotiff_url": f"/api/v1/satellite/products/{product.id}/geotiff",
        "bbox": product.bbox_json,
        "crs": product.crs,
        "estimated_flood_area_km2": est_area_km2,
        "area_calculation_method": geo_px["method"],
        "pixel_area_m2": pixel_area_m2,
        "prediction": prediction,
    }


@router.get("/satellite/products/{product_id}/geotiff")
def get_satellite_product_geotiff(product_id: str, db: Session = Depends(get_db)):
    prod = db.get(RasterProduct, product_id)
    if not prod:
        raise HTTPException(status_code=404, detail="Raster product not found.")
    tif_key = prod.metadata_json.get("geotiff_key")
    if not tif_key:
        raise HTTPException(status_code=404, detail="No GeoTIFF export available for this product.")
    path = settings.overlay_dir / tif_key
    if not path.exists():
        raise HTTPException(status_code=404, detail="GeoTIFF file missing on disk.")
    return FileResponse(path, media_type="image/tiff", filename=tif_key)


@router.get("/satellite/providers")
def list_satellite_providers() -> dict:
    return {
        "items": [
            {
                "provider_id": p.capability().provider_id,
                "platform": p.capability().platform,
                "sensor": p.capability().sensor,
                "supported_presets": list(p.capability().supported_presets),
                "licence": p.capability().licence,
                "offline_ready": p.capability().offline_ready,
                "notes": p.capability().notes,
            }
            for p in PROVIDER_REGISTRY.values()
        ]
    }


@router.post("/satellite/compare")
def compare_satellite_scenes(
    payload: dict,
    db: Session = Depends(get_db),
) -> dict:
    pre = db.get(SatelliteScene, str(payload.get("pre_scene_id", "")))
    post = db.get(SatelliteScene, str(payload.get("post_scene_id", "")))
    if not pre or not post:
        raise HTTPException(status_code=404, detail="Both pre_scene_id and post_scene_id must exist.")
    try:
        return compare_scenes_temporal(pre, post, auto_resample=bool(payload.get("auto_resample", False)))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/datasets/{dataset_id}/verify")
def verify_dataset_integrity(dataset_id: str, db: Session = Depends(get_db)) -> dict:
    ds = db.get(Dataset, dataset_id)
    if not ds:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    if not ds.manifest_path or not Path(ds.manifest_path).exists():
        return {"dataset_id": dataset_id, "stage": "catalogue_only", "valid": False, "errors": ["No manifest on disk."]}
    report = validate_manifest(Path(ds.manifest_path))
    if report["valid"] is True:
        stage = "ready_for_training"
    elif any("missing" in e for e in report["errors"]):
        stage = "manifest_exists"
    else:
        stage = "validation_failed"
    return {"dataset_id": dataset_id, "stage": stage, **report}


@router.get("/ml/checkpoint/verify")
def verify_checkpoint_integrity() -> dict:
    import hashlib
    ckpt_path = settings.ml_checkpoint_path
    if not ckpt_path.exists():
        return {"exists": False, "valid": False, "maturity_state": "untrained", "reason": "Checkpoint file not found."}
    digest = hashlib.sha256(ckpt_path.read_bytes()).hexdigest()[:16]
    payload = torch.load(ckpt_path, map_location="cpu")
    has_weights = "model_state_dict" in payload
    has_eval = bool(payload.get("test_metrics") or payload.get("val_metrics"))
    return {
        "exists": True,
        "valid": has_weights,
        "checkpoint_path": str(ckpt_path),
        "weights_digest": digest,
        "maturity_state": "evaluated" if has_eval else ("trained" if has_weights else "untrained"),
        "dataset_provenance": payload.get("dataset_provenance", "unknown"),
        "test_metrics": payload.get("test_metrics", {}),
    }


@router.post("/exposure/analyze")
def run_exposure_analysis(payload: dict) -> dict:
    bbox = payload.get("bbox", [])
    flood_geometry = payload.get("geometry")
    india_layer = payload.get("india_layer")
    rel_name = payload.get("exposure_dataset_name") or payload.get("exposure_geojson_path")
    exp_path: Path | None = None
    if rel_name:
        base_dir = settings.exposure_dir.resolve()
        candidate = (base_dir / str(rel_name)).resolve()
        if base_dir not in candidate.parents and candidate != base_dir:
            raise HTTPException(status_code=400, detail="Invalid exposure dataset path; must reside inside approved exposure directory.")
        exp_path = candidate
    elif india_layer in {"india_settlements", "india_districts", "india_rivers", "india_osm_critical_infra"}:
        layer_files = {
            "india_settlements": "india_settlements.geojson",
            "india_districts": "india_districts_adm2.geojson",
            "india_rivers": "india_rivers.geojson",
            "india_osm_critical_infra": "india_osm_critical_infra.geojson",
        }
        exp_path = (settings.india_gis_dir / layer_files[india_layer]).resolve()
    return analyze_exposure(bbox, exp_path, flood_geometry=flood_geometry)


@router.get("/geospatial/india/states")
def get_india_states() -> dict:
    from backend.app.services.geospatial.india_gis_service import get_india_gis_manifest, list_india_states

    items = list_india_states()
    return {"items": items, "total": len(items), "provenance": get_india_gis_manifest()}


@router.post("/geospatial/india/context")
def get_india_spatial_context(payload: dict) -> dict:
    from backend.app.services.geospatial.india_gis_service import query_india_spatial_context

    return query_india_spatial_context(
        latitude=payload.get("latitude"),
        longitude=payload.get("longitude"),
        bbox=payload.get("bbox"),
        geojson_geometry=payload.get("geometry"),
        river_buffer_km=float(payload.get("river_buffer_km", 35.0)),
        settlement_buffer_km=float(payload.get("settlement_buffer_km", 35.0)),
    )


@router.get("/satellite/products/{product_id}/image")
def get_satellite_product_image(product_id: str, db: Session = Depends(get_db)):
    prod = db.get(RasterProduct, product_id)
    if not prod:
        raise HTTPException(status_code=404, detail="Raster product not found.")
    path = settings.overlay_dir / prod.storage_key
    if not path.exists():
        raise HTTPException(status_code=404, detail="Product image missing on disk.")
    return FileResponse(path, media_type="image/png")


@router.post("/map/export", status_code=201)
def export_map_geojson(
    payload: dict,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    settings.ensure_runtime_dirs()
    key = f"map_export_{uuid.uuid4().hex[:8]}.geojson"
    dest = settings.report_dir / key
    import json as _json
    dest.write_text(_json.dumps(payload, indent=2), encoding="utf-8")
    exp = MapExport(
        incident_id=payload.get("incident_id"),
        export_format="geojson",
        bbox_json=payload.get("bbox", []),
        storage_key=key,
    )
    db.add(exp)
    db.flush()
    _audit(db, user.id, "map.export.geojson", "map_export", exp.id)
    db.commit()
    return {"id": exp.id, "download_url": f"/api/v1/map/export/{exp.id}/download"}


@router.get("/map/export/{export_id}/download")
def download_map_export(export_id: str, db: Session = Depends(get_db)):
    exp = db.get(MapExport, export_id)
    if not exp:
        raise HTTPException(status_code=404, detail="Export not found.")
    path = settings.report_dir / exp.storage_key
    return FileResponse(path, media_type="application/geo+json", filename=exp.storage_key)


@router.get("/resources")
def list_resources(db: Session = Depends(get_db)) -> dict:
    items = db.query(ResourceInventory).order_by(ResourceInventory.verified_at.desc()).all()
    return {
        "items": [
            {
                "id": r.id,
                "name": r.name,
                "resource_type": r.resource_type,
                "quantity_total": r.quantity_total,
                "quantity_available": r.quantity_available,
                "location_label": r.location_label,
                "latitude": r.latitude,
                "longitude": r.longitude,
                "verified_at": r.verified_at.isoformat(),
                "verified_by": r.verified_by,
                "status": r.status,
            }
            for r in items
        ]
    }


@router.post("/resources", status_code=201)
def create_resource(
    payload: ResourceCreatePayload,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    res = ResourceInventory(
        name=payload.name,
        resource_type=payload.resource_type,
        quantity_total=payload.quantity_total,
        quantity_available=payload.quantity_available,
        location_label=payload.location_label,
        latitude=payload.latitude,
        longitude=payload.longitude,
        verified_by=user.display_name,
        status=payload.status,
    )
    db.add(res)
    db.flush()
    _audit(db, user.id, "resource.create", "resource_inventory", res.id)
    db.commit()
    db.refresh(res)
    return {"id": res.id, "name": res.name, "status": res.status, "verified_at": res.verified_at.isoformat()}


@router.post("/incidents/{incident_id}/reports", status_code=201)
def create_report(
    incident_id: str,
    payload: ReportCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    incident = db.get(Incident, incident_id)
    if not incident:
        raise HTTPException(status_code=404, detail="Incident not found.")

    assessment = db.get(Assessment, payload.assessment_id) if payload.assessment_id else None
    existing_count = db.query(Report).filter_by(incident_id=incident_id).count()
    version = existing_count + 1
    storage_key, _ = generate_markdown_report(incident, assessment, version=version)

    report = Report(
        incident_id=incident_id,
        assessment_id=assessment.id if assessment else None,
        version=version,
        status="draft",
        storage_key=storage_key,
    )
    db.add(report)
    db.flush()
    _audit(db, user.id, "report.generate", "report", report.id, incident_id)
    db.commit()
    db.refresh(report)
    return _serialize_report(report)


@router.post("/reports/{report_id}/approve")
def approve_report(
    report_id: str,
    payload: ReportApproval,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    report = db.get(Report, report_id)
    if not report:
        raise HTTPException(status_code=404, detail="Report not found.")
    report.status = payload.decision
    if payload.decision == "approved":
        report.approved_by = user.id
        report.approved_at = datetime.now(timezone.utc)
    db.add(
        HumanReviewDecision(
            entity_type="report",
            entity_id=report.id,
            decision=payload.decision,
            reviewer_id=user.id,
        )
    )
    _audit(db, user.id, f"report.{payload.decision}", "report", report.id, report.incident_id)
    db.commit()
    db.refresh(report)
    return _serialize_report(report)


@router.get("/reports/{report_id}/download")
def download_report(
    report_id: str,
    format: Literal["md", "pdf", "json"] = Query(default="md"),
    db: Session = Depends(get_db),
):
    report = db.get(Report, report_id)
    if not report:
        raise HTTPException(status_code=404, detail="Report not found.")
    path = settings.report_dir / report.storage_key
    if not path.exists():
        raise HTTPException(status_code=404, detail="Report file missing.")

    incident = db.get(Incident, report.incident_id)
    assessment = db.get(Assessment, report.assessment_id) if report.assessment_id else None

    if format == "json" and incident is not None:
        return Response(
            content=write_json_report(incident, assessment, report.version),
            media_type="application/json",
            headers={"Content-Disposition": f'attachment; filename="report_v{report.version}.json"'},
        )
    if format == "pdf":
        pdf_bytes = render_simple_pdf(path.read_text(encoding="utf-8"))
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="report_v{report.version}.pdf"'},
        )
    return FileResponse(path, media_type="text/markdown", filename=report.storage_key)


def _serialize_incident(i: Incident) -> dict:
    return {
        "id": i.id,
        "title": i.title,
        "hazard_type": i.hazard_type,
        "description": i.description,
        "source_type": i.source_type,
        "reported_at": i.reported_at.isoformat(),
        "location": {
            "label": i.location_label,
            "latitude": i.latitude,
            "longitude": i.longitude,
            "verification_status": i.location_verification_status,
        },
        "status": i.status,
        "created_at": i.created_at.isoformat(),
        "updated_at": i.updated_at.isoformat(),
    }


def _serialize_media(m: Media) -> dict:
    return {
        "id": m.id,
        "incident_id": m.incident_id,
        "original_filename": m.original_filename,
        "mime_type": m.mime_type,
        "file_size": m.file_size,
        "width": m.width,
        "height": m.height,
        "metadata": m.metadata_json,
        "preview_url": f"/api/v1/media/{m.id}/preview",
        "created_at": m.created_at.isoformat(),
    }


def _serialize_analysis(a: CVAnalysis, reviews: list[CVReview]) -> dict:
    return {
        "id": a.id,
        "incident_id": a.incident_id,
        "media_id": a.media_id,
        "status": a.status,
        "prediction": a.prediction_json,
        "overlay_url": f"/api/v1/analyses/{a.id}/overlay" if a.overlay_storage_key else None,
        "duration_ms": a.duration_ms,
        "reviews": [
            {
                "id": r.id,
                "review_status": r.review_status,
                "notes": r.notes,
                "created_at": r.created_at.isoformat(),
            }
            for r in reviews
        ],
        "created_at": a.created_at.isoformat(),
    }


def _serialize_claim(c: ClaimRecord) -> dict:
    return {
        "id": c.id,
        "claim_id": c.claim_code,
        "incident_id": c.incident_id,
        "assessment_id": c.assessment_id,
        "claim_text": c.claim_text,
        "claim_category": c.claim_category,
        "source_references": c.source_references_json,
        "source_timestamps": c.source_timestamps_json,
        "geographic_reference": c.geographic_reference,
        "evidence_type": c.evidence_type,
        "verification_status": c.verification_status,
        "uncertainty_note": c.uncertainty_note,
        "reviewer_decision": c.reviewer_decision,
        "reviewer_notes": c.reviewer_notes,
        "reviewed_by": c.reviewed_by,
        "reviewed_at": c.reviewed_at.isoformat() if c.reviewed_at else None,
        "created_at": c.created_at.isoformat(),
    }


def _serialize_assessment(db: Session, a: Assessment) -> dict:
    events = db.query(AgentEvent).filter_by(assessment_id=a.id).order_by(AgentEvent.created_at.asc()).all()
    claims = db.query(ClaimRecord).filter_by(assessment_id=a.id).order_by(ClaimRecord.created_at.asc()).all()
    return {
        "id": a.id,
        "incident_id": a.incident_id,
        "status": a.status,
        "workflow_version": a.workflow_version,
        "prompt_version": a.prompt_version,
        "human_review_status": a.human_review_status,
        "review_notes": a.review_notes,
        "result": a.result_json,
        "validation": a.validation_json,
        "claims": [_serialize_claim(c) for c in claims],
        "events": [
            {
                "id": e.id,
                "node_name": e.node_name,
                "event_type": e.event_type,
                "input_summary": e.input_summary_json,
                "output_summary": e.output_summary_json,
                "source_ids": e.source_ids_json,
                "duration_ms": e.duration_ms,
                "created_at": e.created_at.isoformat(),
            }
            for e in events
        ],
        "created_at": a.created_at.isoformat(),
        "updated_at": a.updated_at.isoformat(),
    }


def _serialize_report(r: Report) -> dict:
    content = ""
    path = settings.report_dir / r.storage_key
    if path.exists():
        content = path.read_text(encoding="utf-8")
    return {
        "id": r.id,
        "incident_id": r.incident_id,
        "assessment_id": r.assessment_id,
        "version": r.version,
        "status": r.status,
        "download_url": f"/api/v1/reports/{r.id}/download",
        "content_markdown": content,
        "approved_at": r.approved_at.isoformat() if r.approved_at else None,
        "created_at": r.created_at.isoformat(),
    }
