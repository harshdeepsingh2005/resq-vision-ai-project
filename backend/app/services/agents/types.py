"""Typed input/output schemas for ResQ India's 5-agent evidence-grounded workflow."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

from backend.app.schemas.contracts import (
    AssessmentOutputContract,
    ClaimContract,
    InvestigationArm,
    ResponsePlanContract,
)


class AblationFlags(BaseModel):
    use_rag: bool = True
    use_geospatial: bool = True
    use_verifier: bool = True
    single_agent_mode: bool = False


class ExtractedFact(BaseModel):
    fact_id: str
    text: str
    category: str
    source_reference: str
    source_timestamp: str
    geographic_reference: str | None = None
    evidence_type: str
    metadata: dict[str, Any] = Field(default_factory=dict)


class EvidenceExtractionInput(BaseModel):
    incident_id: str
    title: str
    hazard_type: str
    description: str
    reported_at: str
    location_label: str
    latitude: float | None = None
    longitude: float | None = None
    location_verification_status: str = "unverified"
    analyses: list[dict[str, Any]] = Field(default_factory=list)
    reviews_by_analysis: dict[str, str] = Field(default_factory=dict)
    scene_metadata: list[dict[str, Any]] = Field(default_factory=list)


class EvidenceExtractionOutput(BaseModel):
    clean_description: str
    injection_flagged: bool = False
    facts: list[ExtractedFact] = Field(default_factory=list)
    vision_findings: list[dict[str, Any]] = Field(default_factory=list)
    missing_information: list[str] = Field(default_factory=list)
    initial_conflicts: list[str] = Field(default_factory=list)
    source_pool: dict[str, dict[str, Any]] = Field(default_factory=dict)


class GeospatialContextInput(BaseModel):
    latitude: float | None = None
    longitude: float | None = None
    verification_status: str = "unverified"
    bbox: list[float] = Field(default_factory=list)
    resources: list[dict[str, Any]] = Field(default_factory=list)
    layers: list[dict[str, Any]] = Field(default_factory=list)
    enabled: bool = True


class GeospatialContextOutput(BaseModel):
    status: str
    geo_summary: dict[str, Any] = Field(default_factory=dict)
    india_context: dict[str, Any] = Field(default_factory=dict)
    observed_spatial_facts: list[str] = Field(default_factory=list)
    inferred_spatial_relationships: list[str] = Field(default_factory=list)
    missing_spatial_evidence: list[str] = Field(default_factory=list)
    source_pool: dict[str, dict[str, Any]] = Field(default_factory=dict)


class ImpactAssessmentInput(BaseModel):
    incident_id: str
    title: str
    hazard_type: str
    location_label: str
    extraction: EvidenceExtractionOutput
    geospatial: GeospatialContextOutput
    retrieved_passages: list[dict[str, Any]] = Field(default_factory=list)
    use_llm: bool = True


class ImpactAssessmentOutput(BaseModel):
    draft_summary: str
    candidate_claims: list[ClaimContract] = Field(default_factory=list)
    impact_summary: dict[str, Any] = Field(default_factory=dict)
    llm_telemetry: dict[str, Any] = Field(default_factory=dict)


class VerificationInput(BaseModel):
    candidate_claims: list[ClaimContract]
    source_pool: dict[str, dict[str, Any]]
    extraction: EvidenceExtractionOutput
    geospatial: GeospatialContextOutput
    enabled: bool = True


class VerificationOutput(BaseModel):
    verified_claims: list[ClaimContract] = Field(default_factory=list)
    detected_contradictions: list[str] = Field(default_factory=list)
    rejected_citations: list[str] = Field(default_factory=list)
    reliability_metrics: dict[str, float] = Field(default_factory=dict)


class ReportSynthesisInput(BaseModel):
    incident_id: str
    hazard_type: str
    summary_text: str
    verification: VerificationOutput
    extraction: EvidenceExtractionOutput
    geospatial: GeospatialContextOutput
    retrieved_passages: list[dict[str, Any]] = Field(default_factory=list)
    resource_records: list[dict[str, Any]] = Field(default_factory=list)
    include_resource_planning: bool = True


class ReportSynthesisOutput(BaseModel):
    assessment_contract: AssessmentOutputContract
    response_plan: ResponsePlanContract
    grouped_claims: dict[str, list[dict[str, Any]]] = Field(default_factory=dict)
    safety_errors: list[str] = Field(default_factory=list)
    schema_valid: bool = True


class PipelineExecutionConfig(BaseModel):
    arm: InvestigationArm = "arm_c_multi_agent"
    ablations: AblationFlags = Field(default_factory=AblationFlags)
    include_resource_planning: bool = True
    actor_id: str = "user-local-analyst"
    mode_label: Literal["assessment", "investigation"] = "assessment"
