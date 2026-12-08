"""Modular AI Investigation & Controlled Baseline Arm A/B/C endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.app.db.session import get_db
from backend.app.models.entities import (
    AgentEvent,
    AuditEvent,
    ClaimRecord,
    Incident,
    ResearchRunRecord,
    User,
)
from backend.app.schemas.contracts import InvestigationArm
from backend.app.services.agents.orchestrator import run_assessment_workflow
from backend.app.services.agents.types import AblationFlags

investigation_router = APIRouter(tags=["investigation"])


def _actor_id(db: Session) -> str:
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
    return user.id


class InvestigationRunRequest(BaseModel):
    incident_id: str
    arm: InvestigationArm = "arm_c_multi_agent"
    analysis_ids: list[str] = Field(default_factory=list)
    scene_ids: list[str] = Field(default_factory=list)
    ablations: AblationFlags | None = None
    benchmark_name: str = "interactive_investigation"


class CompareArmsRequest(BaseModel):
    incident_id: str
    analysis_ids: list[str] = Field(default_factory=list)
    scene_ids: list[str] = Field(default_factory=list)
    benchmark_name: str = "arm_abc_comparison"


@investigation_router.post("/investigation/run", status_code=201)
def run_investigation(payload: InvestigationRunRequest, db: Session = Depends(get_db)) -> dict:
    incident = db.get(Incident, payload.incident_id)
    if not incident:
        raise HTTPException(status_code=404, detail="Incident not found.")
    actor = _actor_id(db)
    assessment = run_assessment_workflow(
        db=db,
        incident=incident,
        analysis_ids=payload.analysis_ids,
        include_guidance=True,
        include_geospatial=True,
        include_resource_planning=True,
        actor_id=actor,
        arm=payload.arm,
        ablations=payload.ablations,
        scene_ids=payload.scene_ids,
    )
    runtime = assessment.result_json.get("runtime_info", {})
    metrics = assessment.result_json.get("verification_metrics", {})
    claims = db.query(ClaimRecord).filter_by(assessment_id=assessment.id).order_by(ClaimRecord.created_at.asc()).all()
    events = db.query(AgentEvent).filter_by(assessment_id=assessment.id).order_by(AgentEvent.created_at.asc()).all()

    run_rec = ResearchRunRecord(
        benchmark_name=payload.benchmark_name,
        arm_name=payload.arm,
        ablation_flags_json=runtime.get("ablations", {}),
        incident_id=incident.id,
        model_name=str(runtime.get("configured_model", "deterministic_fallback"))
        if runtime.get("ollama_used")
        else "deterministic_fallback",
        metrics_json=metrics,
        claims_json=[
            {
                "claim_id": c.claim_code,
                "claim_text": c.claim_text,
                "verification_status": c.verification_status,
                "source_references": c.source_references_json,
            }
            for c in claims
        ],
        token_stats_json={
            "prompt_eval_count": runtime.get("prompt_eval_count", 0),
            "eval_count": runtime.get("eval_count", 0),
            "ollama_used": bool(runtime.get("ollama_used", False)),
        },
        latency_ms=int(runtime.get("latency_ms", 0)),
    )
    db.add(run_rec)
    db.add(
        AuditEvent(
            actor_id=actor,
            incident_id=incident.id,
            action=f"investigation.run.{payload.arm}",
            entity_type="assessment",
            entity_id=assessment.id,
            metadata_json={"research_run_id": run_rec.id},
        )
    )
    db.commit()
    return {
        "assessment_id": assessment.id,
        "research_run_id": run_rec.id,
        "arm": payload.arm,
        "status": assessment.status,
        "result": assessment.result_json,
        "events": [
            {
                "node_name": ev.node_name,
                "event_type": ev.event_type,
                "duration_ms": ev.duration_ms,
                "output_summary": ev.output_summary_json,
            }
            for ev in events
        ],
    }


@investigation_router.post("/investigation/compare-arms", status_code=201)
def compare_investigation_arms(payload: CompareArmsRequest, db: Session = Depends(get_db)) -> dict:
    results = []
    for arm in ("arm_a_llm", "arm_b_llm_rag", "arm_c_multi_agent"):
        res = run_investigation(
            InvestigationRunRequest(
                incident_id=payload.incident_id,
                arm=arm,  # type: ignore[arg-type]
                analysis_ids=payload.analysis_ids,
                scene_ids=payload.scene_ids,
                benchmark_name=payload.benchmark_name,
            ),
            db=db,
        )
        results.append(res)
    return {"incident_id": payload.incident_id, "arms": results}


@investigation_router.get("/research/runs")
def list_research_runs(limit: int = 50, db: Session = Depends(get_db)) -> dict:
    rows = db.query(ResearchRunRecord).order_by(ResearchRunRecord.created_at.desc()).limit(limit).all()
    return {
        "items": [
            {
                "id": r.id,
                "benchmark_name": r.benchmark_name,
                "arm_name": r.arm_name,
                "ablation_flags": r.ablation_flags_json,
                "incident_id": r.incident_id,
                "model_name": r.model_name,
                "metrics": r.metrics_json,
                "claims_count": len(r.claims_json),
                "token_stats": r.token_stats_json,
                "latency_ms": r.latency_ms,
                "created_at": r.created_at.isoformat(),
            }
            for r in rows
        ],
        "total": len(rows),
    }


@investigation_router.get("/research/benchmark-summary")
def get_persisted_benchmark_summary() -> dict:
    import json
    from pathlib import Path

    summary_path = Path("experiments/results/benchmark_summary.json")
    if not summary_path.exists():
        return {"available": False}
    payload = json.loads(summary_path.read_text(encoding="utf-8"))
    return {"available": True, **payload}
