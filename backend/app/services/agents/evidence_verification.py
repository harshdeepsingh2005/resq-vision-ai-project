"""Agent 4: Evidence Verification Agent — independent claim, citation, contradiction, and hallucination audit."""

from __future__ import annotations

import re

from backend.app.schemas.contracts import ClaimContract
from backend.app.services.agents.types import VerificationInput, VerificationOutput

_DRY_NARRATIVE_RE = re.compile(r"\b(?:no\s+flood(?:ing)?|completely\s+dry|normal\s+conditions)\b", re.I)
_SEVERE_FLOOD_RE = re.compile(r"\b(?:severe\s+flood(?:ing)?|submerged|under\s+water|inundated)\b", re.I)
_UNSUPPORTED_SPECULATIVE_RE = re.compile(
    r"\b(?:\d+\s*(?:dead|casualties|fatalities|evacuated)|water\s+depth\s+(?:is|of)\s+\d+|route\s+is\s+safe)\b",
    re.I,
)
_INDIA_STATE_MENTION_RE = re.compile(
    r"\b(Assam|Bihar|Punjab|Haryana|Kerala|Maharashtra|Gujarat|Odisha|West Bengal|Uttar Pradesh|Uttarakhand|Himachal Pradesh|Tamil Nadu|Karnataka|Telangana|Andhra Pradesh|Rajasthan|Madhya Pradesh)\b",
    re.I,
)


def _status_counts_dict(claims: list[ClaimContract], enabled: float) -> dict[str, float]:
    counts = {"VERIFIED": 0, "INFERRED": 0, "CONFLICTING": 0, "UNVERIFIED": 0, "UNKNOWN": 0}
    for c in claims:
        counts[c.verification_status] = counts.get(c.verification_status, 0) + 1
    return {
        "verifier_enabled": enabled,
        "total_claims": float(len(claims)),
        "verified_claims": float(counts["VERIFIED"]),
        "inferred_claims": float(counts["INFERRED"]),
        "conflicting_claims": float(counts["CONFLICTING"]),
        "unverified_claims": float(counts["UNVERIFIED"]),
        "unknown_claims": float(counts["UNKNOWN"]),
        "unverified_or_unknown": float(counts["UNVERIFIED"] + counts["UNKNOWN"]),
    }


def run_evidence_verification_agent(inp: VerificationInput) -> VerificationOutput:
    """Audit each claim independently for citation validity, contradiction, and uncertainty consistency."""
    if not inp.enabled:
        claims = [c.model_copy() for c in inp.candidate_claims]
        return VerificationOutput(
            verified_claims=claims,
            detected_contradictions=list(inp.extraction.initial_conflicts),
            rejected_citations=[],
            reliability_metrics=_status_counts_dict(claims, 0.0),
        )

    audited: list[ClaimContract] = []
    contradictions: list[str] = list(inp.extraction.initial_conflicts)
    rejected_citations: list[str] = []

    desc = inp.extraction.clean_description
    max_cv_flood = max(
        (float(vf.get("flood_pixel_fraction", 0.0)) for vf in inp.extraction.vision_findings),
        default=None,
    )

    # Global cross-source contradiction checks (CV vs narrative & GIS State vs narrative)
    if desc and max_cv_flood is not None:
        if _DRY_NARRATIVE_RE.search(desc) and max_cv_flood >= 0.10:
            contradictions.append(
                f"Contradiction: narrative states dry/no flooding while CV estimates {round(max_cv_flood * 100, 1)}% flood_water pixels."
            )
        elif _SEVERE_FLOOD_RE.search(desc) and max_cv_flood <= 0.005:
            contradictions.append(
                f"Contradiction: narrative reports severe inundation while CV estimates only {round(max_cv_flood * 100, 2)}% flood_water pixels."
            )

    india_ctx = inp.geospatial.india_context or {}
    actual_states = [str(s) for s in india_ctx.get("states", []) if s]
    if desc and india_ctx.get("in_india_admin") and actual_states:
        actual_lower = {s.lower() for s in actual_states}
        for mentioned in set(m.group(1) for m in _INDIA_STATE_MENTION_RE.finditer(desc)):
            if mentioned.lower() not in actual_lower:
                contradictions.append(
                    f"Contradiction: narrative references Indian state '{mentioned}', which conflicts with EPSG:7755 intersected state(s) {', '.join(actual_states)}."
                )

    supported_count = 0
    unsupported_count = 0
    valid_citation_count = 0
    total_citations = 0

    for claim in inp.candidate_claims:
        c = claim.model_copy(deep=True)
        valid_refs: list[str] = []
        for ref in c.source_references:
            total_citations += 1
            if ref in inp.source_pool:
                valid_refs.append(ref)
                valid_citation_count += 1
            else:
                rejected_citations.append(f"{c.claim_id}:{ref}")

        c.source_references = valid_refs

        # Guardrail 1: Explicitly unknown disclosures stay UNKNOWN
        if c.verification_status == "UNKNOWN" or c.evidence_type == "none":
            c.verification_status = "UNKNOWN"
            audited.append(c)
            continue

        # Guardrail 2: Fabricated or missing citations cannot be VERIFIED
        if not valid_refs:
            c.verification_status = "UNVERIFIED"
            c.uncertainty_note = f"{c.uncertainty_note} Citation check failed: no valid reference in source pool.".strip()
            unsupported_count += 1
            audited.append(c)
            continue

        # Guardrail 3: Speculative depth/casualty/passability claims must not pass as VERIFIED
        if _UNSUPPORTED_SPECULATIVE_RE.search(c.claim_text):
            c.verification_status = "UNVERIFIED"
            c.uncertainty_note = "Flagged unsupported operational/quantitative claim (depth/casualties/route safety)."
            unsupported_count += 1
            audited.append(c)
            continue

        # Guardrail 4: Cross-source contradiction downgrades narrative or rejected CV claims to CONFLICTING
        has_incorrect_review = any(
            inp.source_pool[r].get("human_review") == "incorrect" for r in valid_refs if r in inp.source_pool
        )
        if has_incorrect_review or (c.claim_category == "incident_narrative" and any("Contradiction:" in x for x in contradictions)):
            c.verification_status = "CONFLICTING"
            c.uncertainty_note = "Cross-source contradiction detected; requires human arbitration."
            supported_count += 1
            audited.append(c)
            continue

        # Guardrail 5: Unverified user narrative stays UNVERIFIED unless corroborated
        if c.evidence_type == "incident_report":
            c.verification_status = "UNVERIFIED"
            unsupported_count += 1
            audited.append(c)
            continue

        # Guardrail 6: Uncalibrated / unreviewed SAR remains INFERRED (never over-promoted to VERIFIED)
        if c.evidence_type == "sar_segmentation":
            all_confirmed = all(
                inp.source_pool.get(r, {}).get("human_review") == "confirmed"
                and inp.source_pool.get(r, {}).get("maturity_state") in {"trained", "evaluated"}
                for r in valid_refs
            )
            c.verification_status = "VERIFIED" if all_confirmed else "INFERRED"
            supported_count += 1
            audited.append(c)
            continue

        supported_count += 1
        audited.append(c)

    factual_n = supported_count + unsupported_count
    metrics = {
        **_status_counts_dict(audited, 1.0),
        "supported_claim_rate": round(supported_count / factual_n, 4) if factual_n else 0.0,
        "unsupported_claim_rate": round(unsupported_count / factual_n, 4) if factual_n else 0.0,
        "citation_precision": round(valid_citation_count / total_citations, 4) if total_citations else 1.0,
        "citation_coverage": round(sum(1 for c in audited if c.verification_status != "UNKNOWN" and c.source_references) / max(factual_n, 1), 4),
        "contradiction_count": float(len(contradictions)),
        "rejected_citation_count": float(len(rejected_citations)),
    }

    return VerificationOutput(
        verified_claims=audited,
        detected_contradictions=contradictions,
        rejected_citations=rejected_citations,
        reliability_metrics=metrics,
    )
