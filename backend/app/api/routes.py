"""FastAPI /api/v1 router implementing incidents, media, CV, assessments, guidance, and reports."""

from __future__ import annotations

import time
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.db.session import get_db
from backend.app.models.entities import (
    AgentEvent,
    Assessment,
    AuditEvent,
    CVAnalysis,
    CVReview,
    Incident,
    KnowledgeSource,
    Media,
    ModelVersion,
    Report,
    ResourceInventory,
    User,
)
from backend.app.schemas.contracts import (
    AssessmentCreate,
    AssessmentReviewCreate,
    CVReviewCreate,
    IncidentCreate,
    IncidentUpdate,
    ReportApproval,
    ReportCreate,
)
from backend.app.services.agents.orchestrator import run_assessment_workflow
from backend.app.services.rag.knowledge_service import search_guidance
from backend.app.services.reports.report_service import generate_markdown_report
from backend.app.services.storage import MediaValidationError, validate_and_store_image
from ml.src.inference.predictor import MODEL_NAME, MODEL_VERSION, FloodSegmentationPredictor

router = APIRouter(prefix="/api/v1")

_predictor: FloodSegmentationPredictor | None = None


def get_predictor() -> FloodSegmentationPredictor:
    global _predictor
    if _predictor is None:
        _predictor = FloodSegmentationPredictor(checkpoint_path=settings.ml_checkpoint_path)
    return _predictor


def get_current_user(db: Session = Depends(get_db)) -> User:
    """Return local prototype analyst user (seeded at startup)."""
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


@router.get("/health")
def health_check() -> dict:
    return {
        "status": "ok",
        "offline_mode": not settings.allow_remote_inference,
        "model_provider": settings.model_provider,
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
    reports = db.query(Report).filter_by(incident_id=incident_id).order_by(Report.version.desc()).all()
    audits = db.query(AuditEvent).filter_by(incident_id=incident_id).order_by(AuditEvent.created_at.desc()).all()

    return {
        **_serialize_incident(incident),
        "media": [_serialize_media(m) for m in media],
        "analyses": [_serialize_analysis(a, [r for r in reviews if r.analysis_id == a.id]) for a in analyses],
        "assessments": [_serialize_assessment(db, a) for a in assessments],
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

    media = Media(
        incident_id=incident_id,
        storage_key=stored.storage_key,
        original_filename=file.filename or "upload.png",
        mime_type=stored.mime_type,
        file_size=stored.file_size,
        width=stored.width,
        height=stored.height,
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
    if payload.decision in {"approved", "edited"}:
        assessment.status = "completed"
    else:
        assessment.status = "rejected"
    if payload.edited_result is not None:
        assessment.result_json = payload.edited_result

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
    _audit(db, user.id, f"report.{payload.decision}", "report", report.id, report.incident_id)
    db.commit()
    db.refresh(report)
    return _serialize_report(report)


@router.get("/reports/{report_id}/download")
def download_report(report_id: str, db: Session = Depends(get_db)):
    report = db.get(Report, report_id)
    if not report:
        raise HTTPException(status_code=404, detail="Report not found.")
    path = settings.report_dir / report.storage_key
    if not path.exists():
        raise HTTPException(status_code=404, detail="Report file missing.")
    return FileResponse(path, media_type="text/markdown", filename=report.storage_key)


@router.get("/resources")
def list_resources(db: Session = Depends(get_db)) -> dict:
    items = db.query(ResourceInventory).all()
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
                "status": r.status,
            }
            for r in items
        ]
    }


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


def _serialize_assessment(db: Session, a: Assessment) -> dict:
    events = db.query(AgentEvent).filter_by(assessment_id=a.id).order_by(AgentEvent.created_at.asc()).all()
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

