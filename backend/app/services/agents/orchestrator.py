"""5-Agent Evidence-Grounded Disaster Intelligence Orchestrator with Arm A/B/C & Ablation Support."""

from __future__ import annotations

import time
from typing import Any

from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.models.entities import (
    AgentEvent,
    Assessment,
    ClaimRecord,
    CVAnalysis,
    CVReview,
    EvidenceItemRecord,
    GeospatialLayer,
    Incident,
    ResourceInventory,
    SatelliteScene,
)
from backend.app.schemas.contracts import ClaimContract, InvestigationArm
from backend.app.services.agents.evidence_extraction import run_evidence_extraction_agent
from backend.app.services.agents.evidence_verification import run_evidence_verification_agent
from backend.app.services.agents.geospatial_context import run_geospatial_context_agent
from backend.app.services.agents.impact_assessment import run_impact_assessment_agent
from backend.app.services.agents.llm_client import try_ollama_json, validate_safety_text
from backend.app.services.agents.report_synthesis import run_report_synthesis_agent
from backend.app.services.agents.types import (
    AblationFlags,
    EvidenceExtractionInput,
    GeospatialContextInput,
    ImpactAssessmentInput,
    ReportSynthesisInput,
    VerificationInput,
)
from backend.app.services.rag.knowledge_service import search_guidance

WORKFLOW_VERSION = "0.3.0-5agent"
PROMPT_VERSION = "0.3.0"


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


def _resolve_flags_for_arm(
    arm: InvestigationArm,
    include_guidance: bool,
    include_geospatial: bool,
    ablations: AblationFlags | None,
) -> AblationFlags:
    if ablations is not None:
        return ablations
    if arm == "arm_a_llm":
        return AblationFlags(use_rag=False, use_geospatial=False, use_verifier=False, single_agent_mode=True)
    if arm == "arm_b_llm_rag":
        return AblationFlags(use_rag=include_guidance, use_geospatial=False, use_verifier=False, single_agent_mode=True)
    return AblationFlags(use_rag=include_guidance, use_geospatial=include_geospatial, use_verifier=True, single_agent_mode=False)


def run_assessment_workflow(
    db: Session,
    incident: Incident,
    analysis_ids: list[str],
    include_guidance: bool,
    include_geospatial: bool,
    include_resource_planning: bool,
    actor_id: str,
    arm: InvestigationArm = "arm_c_multi_agent",
    ablations: AblationFlags | None = None,
    scene_ids: list[str] | None = None,
) -> Assessment:
    """Execute the 5-agent workflow (or Arm A/B/ablation variant) sequentially and persist full trace & claims."""
    t_total = time.perf_counter()
    flags = _resolve_flags_for_arm(arm, include_guidance, include_geospatial, ablations)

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
    review_by_analysis = {r.analysis_id: r.review_status for r in reviews}

    scenes: list[SatelliteScene] = []
    if scene_ids:
        scenes = db.query(SatelliteScene).filter(SatelliteScene.id.in_(scene_ids)).all()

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
            "scene_ids": [s.id for s in scenes],
            "arm": arm,
            "ablations": flags.model_dump(),
        },
        created_by=actor_id,
    )
    db.add(assessment)
    db.flush()

    # 1. Agent 1: Evidence Extraction Agent
    t1 = time.perf_counter()
    extraction = run_evidence_extraction_agent(
        EvidenceExtractionInput(
            incident_id=incident.id,
            title=incident.title,
            hazard_type=incident.hazard_type,
            description=incident.description,
            reported_at=incident.reported_at.isoformat(),
            location_label=incident.location_label,
            latitude=incident.latitude,
            longitude=incident.longitude,
            location_verification_status=incident.location_verification_status,
            analyses=[
                {
                    "id": a.id,
                    "media_id": a.media_id,
                    "prediction_json": a.prediction_json,
                    "created_at": a.created_at.isoformat(),
                }
                for a in analyses
            ],
            reviews_by_analysis=review_by_analysis,
            scene_metadata=[
                {
                    "id": s.id,
                    "acquisition_at": s.acquisition_at,
                    "crs": s.crs,
                    "resolution_m": s.resolution_m,
                    "bbox": s.bbox_json,
                    "metadata": s.metadata_json,
                }
                for s in scenes
            ],
        )
    )
    _record_event(
        db,
        assessment.id,
        "evidence_extraction_agent",
        "completed",
        {"incident_id": incident.id, "analysis_count": len(analyses), "scene_count": len(scenes)},
        {"facts_count": len(extraction.facts), "missing_count": len(extraction.missing_information), "injection_flagged": extraction.injection_flagged},
        list(extraction.source_pool.keys()),
        t1,
    )

    # 2. Agent 2: Geospatial Context Agent (deterministic GIS tools)
    t2 = time.perf_counter()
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
    primary_bbox = scenes[0].bbox_json if scenes else []

    geospatial = run_geospatial_context_agent(
        GeospatialContextInput(
            latitude=incident.latitude,
            longitude=incident.longitude,
            verification_status=incident.location_verification_status,
            bbox=primary_bbox,
            resources=resource_dicts,
            layers=layer_dicts,
            enabled=flags.use_geospatial,
        )
    )
    _record_event(
        db,
        assessment.id,
        "geospatial_context_agent",
        geospatial.status if flags.use_geospatial else "skipped",
        {"has_coords": incident.latitude is not None, "layer_count": len(layer_dicts)},
        {"observed_count": len(geospatial.observed_spatial_facts), "inferred_count": len(geospatial.inferred_spatial_relationships)},
        list(geospatial.source_pool.keys()),
        t2,
    )

    # Retrieval context (when RAG enabled)
    retrieved_passages: list[dict[str, Any]] = []
    if flags.use_rag:
        query_text = f"{incident.hazard_type} {incident.location_label} {extraction.clean_description}"
        retrieved_passages = search_guidance(db, query_text, hazard_type=incident.hazard_type, region="India", top_k=3)

    source_pool: dict[str, dict[str, Any]] = {**extraction.source_pool, **geospatial.source_pool}
    for p in retrieved_passages:
        source_pool[p["source_id"]] = {"type": "rag_guidance", "timestamp": str(p.get("published_at", "unknown"))}

    # 3. Agent 3: Impact Assessment Agent (or Single-Agent Baseline A/B)
    t3 = time.perf_counter()
    if flags.single_agent_mode:
        prompt = (
            "You are a disaster impact analyst. Write 2 concise sentences summarising ONLY supplied facts as JSON {\"summary\": \"...\"}. "
            f"Hazard: {incident.hazard_type}. Location: {incident.location_label or 'unspecified'}. "
            f"Report: {extraction.clean_description[:300]}. "
            + (f"Guidance: {[p['text'][:160] for p in retrieved_passages]}" if retrieved_passages else "")
        )
        ollama_resp, llm_tel = try_ollama_json(prompt)
        summary_text = (
            ollama_resp["summary"].strip()
            if (ollama_resp and isinstance(ollama_resp.get("summary"), str) and not validate_safety_text(ollama_resp))
            else f"{arm}: '{incident.title}' ({incident.hazard_type}) at {incident.location_label or 'unspecified'}; human verification required."
        )
        baseline_claims: list[ClaimContract] = []
        if extraction.clean_description:
            baseline_claims.append(
                ClaimContract(
                    claim_id="CLM-001",
                    claim_text=f"Baseline ({arm}) narrative summary based on incident report.",
                    claim_category="incident_narrative",
                    source_references=[f"incident:{incident.id}"],
                    source_timestamps=[incident.reported_at.isoformat()],
                    geographic_reference=incident.location_label or None,
                    evidence_type="incident_report",
                    verification_status="UNVERIFIED",
                    uncertainty_note="Single-agent baseline output without independent verifier or GIS tools.",
                )
            )
        from backend.app.services.agents.types import ImpactAssessmentOutput

        impact = ImpactAssessmentOutput(
            draft_summary=summary_text,
            candidate_claims=baseline_claims,
            impact_summary={"arm": arm, "india_states": [], "india_districts": [], "missing_information": extraction.missing_information},
            llm_telemetry=llm_tel,
        )
    else:
        impact = run_impact_assessment_agent(
            ImpactAssessmentInput(
                incident_id=incident.id,
                title=incident.title,
                hazard_type=incident.hazard_type,
                location_label=incident.location_label,
                extraction=extraction,
                geospatial=geospatial,
                retrieved_passages=retrieved_passages,
                use_llm=True,
            )
        )

    _record_event(
        db,
        assessment.id,
        "impact_assessment_agent",
        "completed",
        {"facts": len(extraction.facts), "rag_passages": len(retrieved_passages), "arm": arm},
        {**impact.llm_telemetry, "candidate_claims": len(impact.candidate_claims), "offline_fallback": not impact.llm_telemetry.get("ollama_used", False)},
        [p["source_id"] for p in retrieved_passages],
        t3,
    )

    # 4. Agent 4: Evidence Verification Agent
    t4 = time.perf_counter()
    verification = run_evidence_verification_agent(
        VerificationInput(
            candidate_claims=impact.candidate_claims,
            source_pool=source_pool,
            extraction=extraction,
            geospatial=geospatial,
            enabled=flags.use_verifier,
        )
    )
    _record_event(
        db,
        assessment.id,
        "evidence_verification_agent",
        "completed" if flags.use_verifier else "skipped",
        {"candidate_claims": len(impact.candidate_claims)},
        verification.reliability_metrics,
        [],
        t4,
    )

    # 5. Agent 5: Report Synthesis Agent
    t5 = time.perf_counter()
    synthesis = run_report_synthesis_agent(
        ReportSynthesisInput(
            incident_id=incident.id,
            hazard_type=incident.hazard_type,
            summary_text=impact.draft_summary,
            verification=verification,
            extraction=extraction,
            geospatial=geospatial,
            retrieved_passages=retrieved_passages,
            resource_records=resource_dicts,
            include_resource_planning=include_resource_planning,
        )
    )
    _record_event(
        db,
        assessment.id,
        "report_synthesis_agent",
        "completed" if (synthesis.schema_valid and not synthesis.safety_errors) else "failed",
        {"verified_claims": len(verification.verified_claims)},
        {"schema_valid": synthesis.schema_valid, "safety_error_count": len(synthesis.safety_errors)},
        [],
        t5,
    )

    # Persist canonical ClaimRecord rows and legacy EvidenceItemRecord rows
    for c in verification.verified_claims:
        db.add(
            ClaimRecord(
                incident_id=incident.id,
                assessment_id=assessment.id,
                claim_code=c.claim_id,
                claim_text=c.claim_text,
                claim_category=c.claim_category,
                source_references_json=c.source_references,
                source_timestamps_json=c.source_timestamps,
                geographic_reference=c.geographic_reference,
                evidence_type=c.evidence_type,
                verification_status=c.verification_status,
                uncertainty_note=c.uncertainty_note,
                reviewer_decision=c.reviewer_decision,
            )
        )
    for item in synthesis.assessment_contract.evidence_items:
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

    total_latency_ms = int((time.perf_counter() - t_total) * 1000)
    combined_result = {
        "assessment": synthesis.assessment_contract.model_dump(),
        "grouped_claims": synthesis.grouped_claims,
        "vision_interpretation": extraction.vision_findings,
        "impact_assessment": impact.impact_summary,
        "retrieved_guidance": retrieved_passages,
        "geospatial_summary": geospatial.geo_summary,
        "response_plan": synthesis.response_plan.model_dump(),
        "verification_metrics": verification.reliability_metrics,
        "runtime_info": {
            **impact.llm_telemetry,
            "llm_status": "inference_successful" if impact.llm_telemetry.get("ollama_used") else "deterministic_fallback_used",
            "model_provider": settings.model_provider,
            "configured_model": settings.ollama_chat_model,
            "offline_mode": not settings.allow_remote_inference,
            "arm": arm,
            "ablations": flags.model_dump(),
            "latency_ms": total_latency_ms,
        },
    }

    validation_result = {"schema_valid": synthesis.schema_valid, "safety_errors": synthesis.safety_errors}
    assessment.result_json = combined_result
    assessment.validation_json = validation_result
    assessment.status = "needs_review" if (synthesis.schema_valid and not synthesis.safety_errors) else "failed"
    db.commit()
    db.refresh(assessment)
    return assessment
