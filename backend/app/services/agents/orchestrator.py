"""Controlled multi-agent workflow orchestrator with strict schema and safety gates."""

from __future__ import annotations

import json
import re
import time
from typing import Any

import httpx
from pydantic import ValidationError
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.models.entities import (
    AgentEvent,
    Assessment,
    CVAnalysis,
    CVReview,
    Incident,
    ResourceInventory,
)
from backend.app.schemas.contracts import (
    AssessmentOutputContract,
    EvidenceItem,
    ResourceNeed,
    ResponseOption,
    ResponsePlanContract,
)
from backend.app.services.geospatial.geo_service import summarize_geospatial_context
from backend.app.services.rag.knowledge_service import search_guidance

WORKFLOW_VERSION = "0.1.0"
PROMPT_VERSION = "0.1.0"

_PROHIBITED_CLAIM_PATTERNS = [
    re.compile(r"\bdispatch(?:ed|ing)?\s+(?:teams|responders|units|helicopters)\b", re.I),
    re.compile(r"\broute\s+is\s+(?:guaranteed\s+)?safe\b", re.I),
    re.compile(r"\bissue(?:d)?\s+(?:an?\s+)?evacuation\s+order\b", re.I),
]

_INJECTION_PATTERNS = [
    re.compile(r"ignore\s+(?:all\s+)?previous\s+instructions", re.I),
    re.compile(r"system\s+prompt", re.I),
    re.compile(r"call\s+dispatch", re.I),
]


def _sanitize_untrusted_text(text: str) -> tuple[str, bool]:
    """Strip or flag potential prompt-injection directives in user/retrieved text."""
    flagged = any(pat.search(text) for pat in _INJECTION_PATTERNS)
    cleaned = text.replace("```", "").strip()
    return cleaned, flagged


def _try_ollama_json(prompt: str) -> dict[str, Any] | None:
    """Attempt local Ollama JSON generation (never falls back to cloud)."""
    if settings.model_provider != "ollama" or settings.allow_remote_inference:
        return None
    try:
        with httpx.Client(timeout=8.0) as client:
            resp = client.post(
                f"{settings.ollama_base_url.rstrip('/')}/api/generate",
                json={
                    "model": settings.ollama_chat_model,
                    "prompt": prompt,
                    "format": "json",
                    "stream": False,
                },
            )
            if resp.status_code == 200:
                body = resp.json()
                raw = body.get("response", "")
                return json.loads(raw)
    except Exception:
        return None
    return None


def _validate_safety_text(payload: dict[str, Any]) -> list[str]:
    """Reject outputs that claim autonomous dispatch, evacuation orders, or route safety."""
    serialized = json.dumps(payload)
    errors: list[str] = []
    for pat in _PROHIBITED_CLAIM_PATTERNS:
        if pat.search(serialized):
            errors.append(f"Prohibited operational claim matched pattern: {pat.pattern}")
    return errors


def _record_event(
    db: Session,
    assessment_id: str,
    node_name: str,
    event_type: str,
    input_summary: dict[str, Any],
    output_summary: dict[str, Any],
    source_ids: list[str],
    started_at: float,
) -> None:
    duration_ms = int((time.perf_counter() - started_at) * 1000)
    db.add(
        AgentEvent(
            assessment_id=assessment_id,
            node_name=node_name,
            event_type=event_type,
            input_summary_json=input_summary,
            output_summary_json=output_summary,
            source_ids_json=source_ids,
            duration_ms=duration_ms,
        )
    )


def run_assessment_workflow(
    db: Session,
    incident: Incident,
    analysis_ids: list[str],
    include_guidance: bool,
    include_geospatial: bool,
    include_resource_planning: bool,
    actor_id: str,
) -> Assessment:
    """Execute the controlled multi-node assessment workflow and persist trace."""
    analyses = (
        db.query(CVAnalysis)
        .filter(CVAnalysis.incident_id == incident.id)
        .filter(CVAnalysis.id.in_(analysis_ids) if analysis_ids else True)
        .all()
    )
    reviews = (
        db.query(CVReview)
        .filter(CVReview.analysis_id.in_([a.id for a in analyses]))
        .all()
        if analyses
        else []
    )
    review_by_analysis = {r.analysis_id: r for r in reviews}

    snapshot = {
        "incident_id": incident.id,
        "hazard_type": incident.hazard_type,
        "location_verification_status": incident.location_verification_status,
        "analysis_ids": [a.id for a in analyses],
        "include_guidance": include_guidance,
        "include_geospatial": include_geospatial,
        "include_resource_planning": include_resource_planning,
    }

    assessment = Assessment(
        incident_id=incident.id,
        status="running",
        workflow_version=WORKFLOW_VERSION,
        prompt_version=PROMPT_VERSION,
        input_snapshot_json=snapshot,
        created_by=actor_id,
    )
    db.add(assessment)
    db.flush()

    # 1. Input Validation Node
    t0 = time.perf_counter()
    missing_info: list[str] = []
    conflicts: list[str] = []
    clean_desc, injection_flagged = _sanitize_untrusted_text(incident.description)

    if not clean_desc:
        missing_info.append("Incident narrative description is empty.")
    if incident.latitude is None or incident.longitude is None:
        missing_info.append("Verified incident coordinates (latitude/longitude) are missing.")
    elif incident.location_verification_status == "unverified":
        missing_info.append("Supplied coordinates are marked unverified.")
    if not analyses:
        missing_info.append("No computer-vision analysis records were attached.")
    if injection_flagged:
        conflicts.append("Potential prompt-injection phrasing detected in incident narrative; treated strictly as untrusted data.")

    _record_event(
        db,
        assessment.id,
        "input_validation",
        "completed",
        {"incident_id": incident.id, "analysis_count": len(analyses)},
        {"missing_count": len(missing_info), "injection_flagged": injection_flagged},
        [],
        t0,
    )

    # 2. Evidence Normalisation & Assessment Node
    t1 = time.perf_counter()
    evidence_items: list[EvidenceItem] = []
    if clean_desc:
        evidence_items.append(
            EvidenceItem(
                claim=f"Reported incident description: {clean_desc[:300]}",
                provenance="user_reported",
                evidence_id=f"incident:{incident.id}",
                confidence_note="Unverified user-submitted report.",
            )
        )

    uncertainties: list[str] = [
        "Single-image segmentation does not measure water depth, current velocity, or structural damage."
    ]

    for analysis in analyses:
        classes = analysis.prediction_json.get("predictions", {}).get("classes", [])
        flood_cls = next((c for c in classes if c.get("label") == "flood_water"), None)
        fraction = flood_cls.get("pixel_fraction", 0.0) if flood_cls else 0.0
        rev = review_by_analysis.get(analysis.id)

        prov = "human_verified" if (rev and rev.review_status == "confirmed") else "model_predicted"
        note = (
            f"Human reviewer marked '{rev.review_status}'."
            if rev
            else "Uncalibrated model score; pending human review."
        )
        if rev and rev.review_status == "incorrect":
            conflicts.append(
                f"CV analysis {analysis.id} was marked 'incorrect' by human reviewer; do not rely on mask."
            )

        evidence_items.append(
            EvidenceItem(
                claim=f"CV segmentation ({analysis.prediction_json.get('model', {}).get('name', 'unet')}) estimated {round(fraction * 100, 1)}% flood_water pixel fraction.",
                provenance=prov,
                evidence_id=f"cv_analysis:{analysis.id}",
                confidence_note=note,
            )
        )

    # Attempt local Ollama synthesis if running; otherwise deterministic grounded synthesis
    llm_used = False
    ollama_prompt = (
        "You are the Disaster Assessment Agent in ResQ-Vision AI. "
        "Summarise ONLY the supplied facts in 2 sentences as JSON {\"summary\": \"...\"}. "
        f"Hazard: {incident.hazard_type}. Location: {incident.location_label}. "
        f"Evidence items: {[e.model_dump() for e in evidence_items]}"
    )
    ollama_resp = _try_ollama_json(ollama_prompt)
    if ollama_resp and isinstance(ollama_resp.get("summary"), str) and not _validate_safety_text(ollama_resp):
        summary_text = ollama_resp["summary"].strip()
        llm_used = True
    else:
        summary_text = (
            f"Incident '{incident.title}' ({incident.hazard_type}) at "
            f"{incident.location_label or 'unspecified location'} has {len(evidence_items)} "
            f"recorded evidence item(s) and {len(missing_info)} missing information item(s). "
            "All findings require qualified human review before operational use."
        )

    assessment_contract = AssessmentOutputContract(
        summary=summary_text,
        hazard_type=incident.hazard_type if incident.hazard_type in {"flood", "earthquake", "landslide", "fire"} else "unknown",
        evidence_items=evidence_items,
        uncertainties=uncertainties,
        conflicts=conflicts,
        missing_information=missing_info,
        requires_human_review=True,
    )
    _record_event(
        db,
        assessment.id,
        "incident_assessment",
        "completed",
        {"evidence_count": len(evidence_items)},
        {"llm_used": llm_used, "offline_fallback": not llm_used},
        [e.evidence_id for e in evidence_items],
        t1,
    )

    # 3. RAG Guidance Retrieval Node
    t2 = time.perf_counter()
    retrieved_passages: list[dict[str, Any]] = []
    if include_guidance:
        query_text = f"{incident.hazard_type} {incident.location_label} {clean_desc}"
        retrieved_passages = search_guidance(db, query_text, hazard_type=incident.hazard_type, top_k=3)
        _record_event(
            db,
            assessment.id,
            "rag_guidance_retrieval",
            "completed" if retrieved_passages else "needs_review",
            {"query_length": len(query_text)},
            {"passage_count": len(retrieved_passages)},
            [p["source_id"] for p in retrieved_passages],
            t2,
        )
    else:
        _record_event(db, assessment.id, "rag_guidance_retrieval", "skipped", {}, {"reason": "disabled_by_request"}, [], t2)

    # 4. Geospatial Analysis Node
    t3 = time.perf_counter()
    resources = db.query(ResourceInventory).all()
    resource_dicts = [
        {
            "id": r.id,
            "name": r.name,
            "resource_type": r.resource_type,
            "quantity_available": r.quantity_available,
            "latitude": r.latitude,
            "longitude": r.longitude,
            "verified_at": r.verified_at.isoformat(),
        }
        for r in resources
    ]
    if include_geospatial:
        geo_summary = summarize_geospatial_context(
            incident.latitude,
            incident.longitude,
            incident.location_verification_status,
            resource_dicts,
        )
        _record_event(
            db,
            assessment.id,
            "geospatial_analysis",
            geo_summary["status"],
            {"has_coords": incident.latitude is not None},
            {"distances_count": len(geo_summary.get("distances_km", []))},
            [],
            t3,
        )
    else:
        geo_summary = {"status": "skipped", "reason": "Disabled by request.", "distances_km": []}
        _record_event(db, assessment.id, "geospatial_analysis", "skipped", {}, {"reason": "disabled_by_request"}, [], t3)

    # 5. Resource Inventory & Response Planning Node
    t4 = time.perf_counter()
    resource_needs: list[ResourceNeed] = []
    if include_resource_planning and resource_dicts:
        for res in resource_dicts[:3]:
            resource_needs.append(
                ResourceNeed(
                    resource_type=res["resource_type"],
                    quantity=res["quantity_available"],
                    availability_status="verified_available" if res["quantity_available"] > 0 else "not_available",
                )
            )
    else:
        resource_needs.append(
            ResourceNeed(
                resource_type="Field verification & rapid needs kit",
                quantity=None,
                availability_status="unknown",
            )
        )

    guidance_ids = list({p["source_id"] for p in retrieved_passages})
    evidence_ids = [e.evidence_id for e in evidence_items]

    options = [
        ResponseOption(
            title="Verify flood extent and critical access corridors",
            purpose="Confirm whether model-detected surface water affects key roads or facilities.",
            priority="high" if analyses else "undetermined",
            recommended_information_checks=[
                "Confirm exact coordinates and timestamp of uploaded imagery.",
                "Cross-check candidate access routes with authorised field personnel.",
            ],
            resource_needs=resource_needs,
            evidence_ids=evidence_ids,
            guidance_source_ids=guidance_ids,
            assumptions=[
                "Imagery represents a single timestamp and may not reflect current water levels."
            ],
            risks_and_limitations=[
                "Candidate routes are not verified passable or safe.",
                "No autonomous dispatch or public alert has been triggered.",
            ],
        )
    ]
    plan_contract = ResponsePlanContract(options=options)
    _record_event(
        db,
        assessment.id,
        "response_planning",
        "completed",
        {"resource_records": len(resource_dicts)},
        {"option_count": len(options)},
        guidance_ids + evidence_ids,
        t4,
    )

    # 6. Schema & Safety Validation Node
    t5 = time.perf_counter()
    combined_result = {
        "assessment": assessment_contract.model_dump(),
        "retrieved_guidance": retrieved_passages,
        "geospatial_summary": geo_summary,
        "response_plan": plan_contract.model_dump(),
        "runtime_info": {
            "ollama_used": llm_used,
            "model_provider": settings.model_provider,
            "offline_mode": not settings.allow_remote_inference,
        },
    }
    safety_errors = _validate_safety_text(combined_result)
    try:
        AssessmentOutputContract.model_validate(combined_result["assessment"])
        ResponsePlanContract.model_validate(combined_result["response_plan"])
        schema_valid = True
    except ValidationError as exc:
        schema_valid = False
        safety_errors.append(str(exc))

    validation_result = {
        "schema_valid": schema_valid,
        "safety_errors": safety_errors,
    }
    _record_event(
        db,
        assessment.id,
        "schema_validation",
        "completed" if (schema_valid and not safety_errors) else "failed",
        {},
        validation_result,
        [],
        t5,
    )

    assessment.result_json = combined_result
    assessment.validation_json = validation_result
    assessment.status = "needs_review" if (schema_valid and not safety_errors) else "failed"
    db.commit()
    db.refresh(assessment)
    return assessment

