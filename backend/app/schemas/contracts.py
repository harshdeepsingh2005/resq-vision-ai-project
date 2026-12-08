"""Pydantic v2 API and Agent output contracts."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

HazardType = Literal["flood", "earthquake", "landslide", "fire", "unknown"]
LocationVerificationStatus = Literal["unverified", "user_confirmed", "georeferenced", "unknown"]
ProvenanceType = Literal[
    "user_reported",
    "model_predicted",
    "externally_sourced",
    "human_verified",
    "system_calculated",
    "assumption",
    "unknown",
]
ReviewDecision = Literal["confirmed", "incorrect", "uncertain"]
AssessmentReviewDecision = Literal["approved", "edited", "rejected"]
ClaimVerificationStatus = Literal["VERIFIED", "INFERRED", "CONFLICTING", "UNVERIFIED", "UNKNOWN"]
ClaimReviewerDecision = Literal["pending", "approved", "edited", "rejected"]
ClaimCategory = Literal[
    "flood_extent",
    "hydrology",
    "administrative_context",
    "exposure",
    "infrastructure",
    "incident_narrative",
    "uncertainty",
    "guidance",
]
ClaimEvidenceType = Literal[
    "sar_segmentation",
    "gis_intersection",
    "rag_guidance",
    "incident_report",
    "temporal_change",
    "derived",
    "none",
]
InvestigationArm = Literal["arm_a_llm", "arm_b_llm_rag", "arm_c_multi_agent"]


class LocationPayload(BaseModel):
    label: str = Field(default="", max_length=255)
    latitude: float | None = Field(default=None, ge=-90.0, le=90.0)
    longitude: float | None = Field(default=None, ge=-180.0, le=180.0)
    verification_status: LocationVerificationStatus = "unverified"


class IncidentCreate(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    hazard_type: HazardType = "flood"
    reported_at: datetime | None = None
    location: LocationPayload = Field(default_factory=LocationPayload)
    description: str = Field(default="", max_length=5000)
    source_type: str = Field(default="user_report", max_length=32)


class IncidentUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=200)
    hazard_type: HazardType | None = None
    description: str | None = Field(default=None, max_length=5000)
    location: LocationPayload | None = None
    status: Literal["open", "in_review", "approved", "archived"] | None = None


class CVReviewCreate(BaseModel):
    review_status: ReviewDecision
    notes: str = Field(default="", max_length=2000)
    correction_json: dict[str, Any] = Field(default_factory=dict)


class AssessmentCreate(BaseModel):
    analysis_ids: list[str] = Field(default_factory=list)
    scene_ids: list[str] = Field(default_factory=list)
    include_guidance: bool = True
    include_geospatial: bool = True
    include_resource_planning: bool = True
    output_language: str = "en"
    arm: InvestigationArm = "arm_c_multi_agent"


class AssessmentReviewCreate(BaseModel):
    decision: AssessmentReviewDecision
    notes: str = Field(default="", max_length=2000)
    edited_result: dict[str, Any] | None = None


class EvidenceItem(BaseModel):
    claim: str
    provenance: ProvenanceType
    evidence_id: str
    confidence_note: str


class ClaimContract(BaseModel):
    """Canonical claim-level verification and uncertainty structure (ResQ India Section 7)."""

    claim_id: str
    claim_text: str
    claim_category: ClaimCategory
    source_references: list[str] = Field(default_factory=list)
    source_timestamps: list[str] = Field(default_factory=list)
    geographic_reference: str | None = None
    evidence_type: ClaimEvidenceType = "none"
    verification_status: ClaimVerificationStatus = "UNVERIFIED"
    uncertainty_note: str = ""
    reviewer_decision: ClaimReviewerDecision = "pending"


class ClaimReviewCreate(BaseModel):
    decision: ClaimReviewerDecision
    notes: str = Field(default="", max_length=2000)
    edited_claim_text: str | None = Field(default=None, max_length=2000)


class AssessmentOutputContract(BaseModel):
    summary: str
    hazard_type: HazardType
    evidence_items: list[EvidenceItem]
    claims: list[ClaimContract] = Field(default_factory=list)
    uncertainties: list[str]
    conflicts: list[str]
    missing_information: list[str]
    requires_human_review: Literal[True] = True


class ResourceNeed(BaseModel):
    resource_type: str
    quantity: int | None = None
    availability_status: Literal["unknown", "verified_available", "not_available"] = "unknown"


class ResponseOption(BaseModel):
    title: str
    purpose: str
    priority: Literal["high", "medium", "low", "undetermined"]
    recommended_information_checks: list[str]
    resource_needs: list[ResourceNeed]
    evidence_ids: list[str]
    guidance_source_ids: list[str]
    assumptions: list[str]
    risks_and_limitations: list[str]


class ResponsePlanContract(BaseModel):
    options: list[ResponseOption]
    human_review_required: Literal[True] = True
    prohibited_actions_not_taken: list[str] = Field(
        default_factory=lambda: ["No dispatch or public alert was performed."]
    )


class ReportCreate(BaseModel):
    assessment_id: str | None = None


class ReportApproval(BaseModel):
    decision: Literal["approved", "rejected"]

