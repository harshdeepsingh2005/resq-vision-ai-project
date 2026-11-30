"""8-Agent Disaster Intelligence Orchestrator with typed state, Ollama verification, and safety gates."""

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
    EvidenceItemRecord,
    GeospatialLayer,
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

WORKFLOW_VERSION = "0.2.0"
PROMPT_VERSION = "0.2.0"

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
    flagged = any(pat.search(text) for pat in _INJECTION_PATTERNS)
    cleaned = text.replace("```", "").strip()
    return cleaned, flagged


def _check_ollama_model_installed(model_tag: str) -> bool:
    """Verify configured model tag exists in local Ollama before calling generate."""
    if settings.model_provider != "ollama" or settings.allow_remote_inference:
        return False
    try:
        with httpx.Client(timeout=2.0) as client:
            resp = client.get(f"{settings.ollama_base_url.rstrip('/')}/api/tags")
            if resp.status_code == 200:
                models = [m.get("name", "") for m in resp.json().get("models", [])]
                return any(m == model_tag or m.startswith(model_tag) for m in models)
    except Exception:
        return False
    return False


def _try_ollama_json(prompt: str) -> tuple[dict[str, Any] | None, dict[str, Any]]:
    """Attempt local Ollama JSON generation; returns (parsed_json, telemetry)."""
    telemetry: dict[str, Any] = {"ollama_used": False, "eval_count": 0, "prompt_eval_count": 0}
    if not _check_ollama_model_installed(settings.ollama_chat_model):
        return None, telemetry
    try:
        with httpx.Client(timeout=12.0) as client:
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
                telemetry["eval_count"] = int(body.get("eval_count") or 0)
                telemetry["prompt_eval_count"] = int(body.get("prompt_eval_count") or 0)
                parsed = json.loads(body.get("response", "{}"))
                telemetry["ollama_used"] = True
                return parsed, telemetry
    except Exception:
        return None, telemetry
    return None, telemetry


def _validate_safety_text(payload: dict[str, Any]) -> list[str]:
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
    """Execute the 8-agent workflow sequentially for 16 GB memory safety and persist full trace."""
    analyses = (
        db.query(CVAnalysis)
        .filter(CVAnalysis.incident_id == incident.id)
        .filter(CVAnalysis.id.in_(analysis_ids) if analysis_ids else True)
        .all()
    )
    reviews = (
        db.query(CVReview).filter(CVReview.analysis_id.in_([a.id for a in analyses])).all()
        if analyses
        else []
    )
    review_by_analysis = {r.analysis_id: r for r in reviews}

    assessment = Assessment(
        incident_id=incident.id,
        status="running",
        workflow_version=WORKFLOW_VERSION,
        prompt_version=PROMPT_VERSION,
        input_snapshot_json={
            "incident_id": incident.id,
            "hazard_type": incident.hazard_type,
            "location_verification_status": incident.location_verification_status,
            "analysis_ids": [a.id for a in analyses],
        },
        created_by=actor_id,
    )
    db.add(assessment)
    db.flush()

    # Agent 1: Input Validation Agent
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
        db, assessment.id, "input_validation_agent", "completed",
        {"incident_id": incident.id, "analysis_count": len(analyses)},
        {"missing_count": len(missing_info), "injection_flagged": injection_flagged},
        [], t0,
    )

    # Agent 2: Vision Interpretation Agent
    t1 = time.perf_counter()
    vision_findings: list[dict[str, Any]] = []
    untrained_present = False
    for analysis in analyses:
        model_info = analysis.prediction_json.get("model", {})
        classes = analysis.prediction_json.get("predictions", {}).get("classes", [])
        flood_cls = next((c for c in classes if c.get("label") == "flood_water"), {})
        maturity = model_info.get("maturity_state", "untrained" if not model_info.get("weights_loaded") else "trained")
        if maturity == "untrained":
            untrained_present = True
        vision_findings.append({
            "analysis_id": analysis.id,
            "media_id": analysis.media_id,
            "model_name": model_info.get("name", "unet_flood_baseline"),
            "maturity_state": maturity,
            "flood_pixel_fraction": flood_cls.get("pixel_fraction", 0.0),
            "mean_score": flood_cls.get("mean_score", 0.0),
            "human_review": review_by_analysis[analysis.id].review_status if analysis.id in review_by_analysis else "pending",
        })
    if untrained_present:
        conflicts.append("Attached CV output comes from an untrained baseline initialization; treat visual mask as uncalibrated.")
    _record_event(
        db, assessment.id, "vision_interpretation_agent", "completed" if analyses else "skipped",
        {"analysis_count": len(analyses)},
        {"findings_count": len(vision_findings), "untrained_present": untrained_present},
        [f"cv_analysis:{a.id}" for a in analyses], t1,
    )

    # Agent 3: Evidence Analysis Agent
    t2 = time.perf_counter()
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
    for vf in vision_findings:
        rev_status = vf["human_review"]
        prov = "human_verified" if rev_status == "confirmed" else "model_predicted"
        if rev_status == "incorrect":
            conflicts.append(f"CV analysis {vf['analysis_id']} was marked 'incorrect' by human reviewer.")
        evidence_items.append(
            EvidenceItem(
                claim=(
                    f"CV segmentation ({vf['model_name']}, state={vf['maturity_state']}) "
                    f"estimated {round(vf['flood_pixel_fraction'] * 100, 1)}% flood_water pixel fraction."
                ),
                provenance=prov,
                evidence_id=f"cv_analysis:{vf['analysis_id']}",
                confidence_note=f"Human review: {rev_status}. Uncalibrated softmax score.",
            )
        )

    for item in evidence_items:
        db.add(
            EvidenceItemRecord(
                incident_id=incident.id,
                assessment_id=assessment.id,
                claim=item.claim,
                provenance=item.provenance,
                reference_id=item.evidence_id,
                confidence_note=item.confidence_note,
            )
        )

    ollama_prompt = (
        "You are the Evidence Analysis Agent in ResQ-Vision AI. "
        "Summarise ONLY supplied facts in 2 concise sentences as JSON {\"summary\": \"...\"}. "
        "Never invent casualties, depth, or dispatch orders. "
        f"Hazard: {incident.hazard_type}. Location: {incident.location_label}. "
        f"Evidence: {[e.model_dump() for e in evidence_items]}"
    )
    ollama_resp, ollama_tel = _try_ollama_json(ollama_prompt)
    if ollama_resp and isinstance(ollama_resp.get("summary"), str) and not _validate_safety_text(ollama_resp):
        summary_text = ollama_resp["summary"].strip()
    else:
        summary_text = (
            f"Incident '{incident.title}' ({incident.hazard_type}) at "
            f"{incident.location_label or 'unspecified location'} consolidates {len(evidence_items)} "
            f"evidence item(s) and {len(missing_info)} missing information item(s). "
            "All findings require qualified human review before operational use."
        )

    assessment_contract = AssessmentOutputContract(
        summary=summary_text,
        hazard_type=incident.hazard_type if incident.hazard_type in {"flood", "earthquake", "landslide", "fire"} else "unknown",
        evidence_items=evidence_items,
        uncertainties=[
            "Single-image segmentation cannot measure water depth, velocity, structural damage, or casualties."
        ],
        conflicts=conflicts,
        missing_information=missing_info,
        requires_human_review=True,
    )
    _record_event(
        db, assessment.id, "evidence_analysis_agent", "completed",
        {"evidence_count": len(evidence_items)},
        {**ollama_tel, "offline_fallback": not ollama_tel["ollama_used"]},
        [e.evidence_id for e in evidence_items], t2,
    )

    # Agent 4: RAG Research Agent
    t3 = time.perf_counter()
    retrieved_passages: list[dict[str, Any]] = []
    if include_guidance:
        query_text = f"{incident.hazard_type} {incident.location_label} {clean_desc}"
        retrieved_passages = search_guidance(db, query_text, hazard_type=incident.hazard_type, top_k=3)
        _record_event(
            db, assessment.id, "rag_research_agent",
            "completed" if retrieved_passages else "needs_review",
            {"query_length": len(query_text)},
            {"passage_count": len(retrieved_passages)},
            [p["source_id"] for p in retrieved_passages], t3,
        )
    else:
        _record_event(db, assessment.id, "rag_research_agent", "skipped", {}, {"reason": "disabled_by_request"}, [], t3)

    # Agent 5: Geospatial Analysis Agent
    t4 = time.perf_counter()
    resources = db.query(ResourceInventory).all()
    resource_dicts = [
        {
            "id": r.id,
            "name": r.name,
            "resource_type": r.resource_type,
            "quantity_available": r.quantity_available,
            "latitude": r.latitude,
            "longitude": r.longitude,
            "status": r.status,
            "verified_at": r.verified_at.isoformat(),
        }
        for r in resources
    ]
    layers = db.query(GeospatialLayer).all()
    layer_dicts = [{"id": l.id, "name": l.name, "crs": l.crs, "bbox": l.bbox_json} for l in layers]

    if include_geospatial:
        geo_summary = summarize_geospatial_context(
            incident.latitude, incident.longitude, incident.location_verification_status,
            resource_dicts, layer_dicts,
        )
        _record_event(
            db, assessment.id, "geospatial_analysis_agent", geo_summary["status"],
            {"has_coords": incident.latitude is not None, "layer_count": len(layer_dicts)},
            {"distances_count": len(geo_summary.get("distances_km", [])), "intersections": len(geo_summary.get("intersecting_layers", []))},
            [], t4,
        )
    else:
        geo_summary = {"status": "skipped", "reason": "Disabled by request.", "distances_km": [], "intersecting_layers": []}
        _record_event(db, assessment.id, "geospatial_analysis_agent", "skipped", {}, {"reason": "disabled_by_request"}, [], t4)

    # Agent 6: Impact Assessment Agent
    t5 = time.perf_counter()
    impact_summary = {
        "flood_extent_observations": [
            {
                "analysis_id": vf["analysis_id"],
                "flood_pixel_fraction": vf["flood_pixel_fraction"],
                "maturity_state": vf["maturity_state"],
            }
            for vf in vision_findings
        ],
        "intersecting_layers": geo_summary.get("intersecting_layers", []),
        "uncertainties": assessment_contract.uncertainties,
        "missing_information": missing_info,
        "non_inferred_metrics_notice": "Depth, velocity, structural damage, and casualties are not inferred from masks.",
    }
    _record_event(
        db, assessment.id, "impact_assessment_agent", "completed",
        {"vision_findings": len(vision_findings)},
        {"intersecting_layers": len(impact_summary["intersecting_layers"])},
        [e.evidence_id for e in evidence_items], t5,
    )

    # Agent 7: Response Planning Agent
    t6 = time.perf_counter()
    resource_needs: list[ResourceNeed] = []
    if include_resource_planning and resource_dicts:
        for res in resource_dicts[:3]:
            avail = "verified_available" if (res["status"] == "verified" and res["quantity_available"] > 0) else "unknown"
            resource_needs.append(
                ResourceNeed(resource_type=res["resource_type"], quantity=res["quantity_available"], availability_status=avail)
            )
    else:
        resource_needs.append(ResourceNeed(resource_type="Field verification & rapid needs kit", quantity=None, availability_status="unknown"))

    guidance_ids = list({p["source_id"] for p in retrieved_passages})
    evidence_ids = [e.evidence_id for e in evidence_items]
    options = [
        ResponseOption(
            title="Verify flood extent and critical access corridors",
            purpose="Confirm whether observed/predicted surface water affects key roads or facilities.",
            priority="high" if analyses else "undetermined",
            recommended_information_checks=[
                "Confirm exact coordinates and timestamp of uploaded imagery.",
                "Cross-check candidate access routes with authorised field personnel.",
            ],
            resource_needs=resource_needs,
            evidence_ids=evidence_ids,
            guidance_source_ids=guidance_ids,
            assumptions=["Imagery represents a single timestamp and may not reflect current water levels."],
            risks_and_limitations=[
                "Candidate routes are not verified passable or safe.",
                "No autonomous dispatch or public alert has been triggered.",
            ],
        )
    ]
    plan_contract = ResponsePlanContract(options=options)
    _record_event(
        db, assessment.id, "response_planning_agent", "completed",
        {"resource_records": len(resource_dicts)},
        {"option_count": len(options)},
        guidance_ids + evidence_ids, t6,
    )

    # Agent 8: Safety and Validation Agent
    t7 = time.perf_counter()
    combined_result = {
        "assessment": assessment_contract.model_dump(),
        "vision_interpretation": vision_findings,
        "impact_assessment": impact_summary,
        "retrieved_guidance": retrieved_passages,
        "geospatial_summary": geo_summary,
        "response_plan": plan_contract.model_dump(),
    "runtime_info": {
        **ollama_tel,
        "llm_status": "inference_successful" if ollama_tel["ollama_used"] else "deterministic_fallback_used",
        "model_provider": settings.model_provider,
        "configured_model": settings.ollama_chat_model,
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

    validation_result = {"schema_valid": schema_valid, "safety_errors": safety_errors}
    _record_event(
        db, assessment.id, "safety_validation_agent",
        "completed" if (schema_valid and not safety_errors) else "failed",
        {}, validation_result, [], t7,
    )

    assessment.result_json = combined_result
    assessment.validation_json = validation_result
    assessment.status = "needs_review" if (schema_valid and not safety_errors) else "failed"
    db.commit()
    db.refresh(assessment)
    return assessment
