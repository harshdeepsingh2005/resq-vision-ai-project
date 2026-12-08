"""Agent 5: Report Synthesis Agent — organizes verified/inferred/conflicting/unknown findings for human review."""

from __future__ import annotations

from pydantic import ValidationError

from backend.app.schemas.contracts import (
    AssessmentOutputContract,
    EvidenceItem,
    ResourceNeed,
    ResponseOption,
    ResponsePlanContract,
)
from backend.app.services.agents.llm_client import validate_safety_text
from backend.app.services.agents.types import ReportSynthesisInput, ReportSynthesisOutput


def run_report_synthesis_agent(inp: ReportSynthesisInput) -> ReportSynthesisOutput:
    """Group claims by verification status, build draft human-reviewed options, and run schema/safety checks."""
    claims = inp.verification.verified_claims
    grouped: dict[str, list[dict]] = {
        "VERIFIED": [],
        "INFERRED": [],
        "CONFLICTING": [],
        "UNVERIFIED": [],
        "UNKNOWN": [],
    }
    legacy_evidence_items: list[EvidenceItem] = []

    for c in claims:
        grouped.setdefault(c.verification_status, []).append(c.model_dump())
        if c.verification_status != "UNKNOWN":
            prov = (
                "human_verified"
                if c.verification_status == "VERIFIED" and c.evidence_type == "sar_segmentation"
                else (
                    "system_calculated"
                    if c.evidence_type == "gis_intersection"
                    else (
                        "externally_sourced"
                        if c.evidence_type == "rag_guidance"
                        else ("user_reported" if c.evidence_type == "incident_report" else "model_predicted")
                    )
                )
            )
            legacy_evidence_items.append(
                EvidenceItem(
                    claim=c.claim_text,
                    provenance=prov,  # type: ignore[arg-type]
                    evidence_id=c.source_references[0] if c.source_references else c.claim_id,
                    confidence_note=f"[{c.verification_status}] {c.uncertainty_note}".strip(),
                )
            )

    resource_needs: list[ResourceNeed] = []
    if inp.include_resource_planning and inp.resource_records:
        for res in inp.resource_records[:3]:
            avail = "verified_available" if (res["status"] == "verified" and res["quantity_available"] > 0) else "unknown"
            resource_needs.append(
                ResourceNeed(resource_type=res["resource_type"], quantity=res["quantity_available"], availability_status=avail)
            )
    else:
        resource_needs.append(ResourceNeed(resource_type="Field verification & rapid needs kit", quantity=None, availability_status="unknown"))

    guidance_ids = list({p["source_id"] for p in inp.retrieved_passages})
    evidence_ids = [e.evidence_id for e in legacy_evidence_items]
    options = [
        ResponseOption(
            title="Verify flood extent and critical access corridors",
            purpose="Confirm whether observed/predicted surface water affects key roads, rivers, or settlements.",
            priority="high" if inp.extraction.vision_findings else "undetermined",
            recommended_information_checks=[
                "Confirm exact coordinates and acquisition timestamp of imagery.",
                "Cross-check candidate access routes with DDMA / local authorities.",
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

    hazard = inp.hazard_type if inp.hazard_type in {"flood", "earthquake", "landslide", "fire"} else "unknown"
    assessment_contract = AssessmentOutputContract(
        summary=inp.summary_text,
        hazard_type=hazard,  # type: ignore[arg-type]
        evidence_items=legacy_evidence_items,
        claims=claims,
        uncertainties=[
            "Single-image segmentation cannot measure water depth, velocity, structural damage, or casualties.",
            *[c.claim_text for c in claims if c.verification_status == "UNKNOWN"],
        ],
        conflicts=inp.verification.detected_contradictions,
        missing_information=inp.extraction.missing_information + inp.geospatial.missing_spatial_evidence,
        requires_human_review=True,
    )
    response_plan = ResponsePlanContract(options=options)

    safety_errors = validate_safety_text(
        {"assessment": assessment_contract.model_dump(), "response_plan": response_plan.model_dump()}
    )
    if inp.verification.rejected_citations:
        safety_errors.append(f"Verifier rejected fabricated citations: {inp.verification.rejected_citations}")

    try:
        AssessmentOutputContract.model_validate(assessment_contract.model_dump())
        ResponsePlanContract.model_validate(response_plan.model_dump())
        schema_valid = True
    except ValidationError as exc:
        schema_valid = False
        safety_errors.append(str(exc))

    return ReportSynthesisOutput(
        assessment_contract=assessment_contract,
        response_plan=response_plan,
        grouped_claims=grouped,
        safety_errors=safety_errors,
        schema_valid=schema_valid,
    )
