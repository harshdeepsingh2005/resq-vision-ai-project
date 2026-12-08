"""Agent 3: Impact Assessment Agent — builds candidate claims grounded in evidence, GIS, and RAG."""

from __future__ import annotations

from backend.app.schemas.contracts import ClaimContract
from backend.app.services.agents.llm_client import try_ollama_json, validate_safety_text
from backend.app.services.agents.types import ImpactAssessmentInput, ImpactAssessmentOutput


def run_impact_assessment_agent(inp: ImpactAssessmentInput) -> ImpactAssessmentOutput:
    """Synthesize extracted facts, spatial context, and guidance into candidate structured claims."""
    candidates: list[ClaimContract] = []
    c_idx = 1

    for fact in inp.extraction.facts:
        status_hint = "UNVERIFIED" if fact.evidence_type == "incident_report" else "INFERRED"
        if fact.evidence_type == "sar_segmentation":
            rev = fact.metadata.get("human_review", "pending")
            maturity = fact.metadata.get("maturity_state", "untrained")
            if rev == "confirmed" and maturity in {"trained", "evaluated"}:
                status_hint = "VERIFIED"
        candidates.append(
            ClaimContract(
                claim_id=f"CLM-{c_idx:03d}",
                claim_text=fact.text,
                claim_category=fact.category if fact.category in {"flood_extent", "incident_narrative"} else "flood_extent",  # type: ignore[arg-type]
                source_references=[fact.source_reference],
                source_timestamps=[fact.source_timestamp],
                geographic_reference=fact.geographic_reference,
                evidence_type=fact.evidence_type,  # type: ignore[arg-type]
                verification_status=status_hint,  # type: ignore[arg-type]
                uncertainty_note=(
                    "User-submitted narrative requires corroboration."
                    if fact.evidence_type == "incident_report"
                    else "Uncalibrated SAR/U-Net extent estimate; depth/velocity unknown."
                ),
            )
        )
        c_idx += 1

    india_ctx = inp.geospatial.india_context
    geo_label = ", ".join(india_ctx.get("states", [])) or inp.location_label or None

    for obs in inp.geospatial.observed_spatial_facts:
        candidates.append(
            ClaimContract(
                claim_id=f"CLM-{c_idx:03d}",
                claim_text=obs,
                claim_category="administrative_context",
                source_references=["gis:india_admin_context"],
                source_timestamps=[inp.geospatial.source_pool.get("gis:india_admin_context", {}).get("timestamp", "")],
                geographic_reference=geo_label,
                evidence_type="gis_intersection",
                verification_status="VERIFIED",
                uncertainty_note="Computed deterministically via Shapely/EPSG:7755; verify contested borders against Survey of India.",
            )
        )
        c_idx += 1

    for inf in inp.geospatial.inferred_spatial_relationships:
        candidates.append(
            ClaimContract(
                claim_id=f"CLM-{c_idx:03d}",
                claim_text=inf,
                claim_category="hydrology" if "River" in inf else "infrastructure",
                source_references=["gis:india_admin_context"],
                source_timestamps=[inp.geospatial.source_pool.get("gis:india_admin_context", {}).get("timestamp", "")],
                geographic_reference=geo_label,
                evidence_type="gis_intersection",
                verification_status="INFERRED",
                uncertainty_note="Proximity buffer only; does not establish inundation impact, gauge level, or route passability.",
            )
        )
        c_idx += 1

    for p in inp.retrieved_passages[:3]:
        candidates.append(
            ClaimContract(
                claim_id=f"CLM-{c_idx:03d}",
                claim_text=f"Guidance ({p['source_id']}, {p['section']}): {p['text'][:240].strip()}",
                claim_category="guidance",
                source_references=[p["source_id"]],
                source_timestamps=[str(p.get("published_at", "unknown"))],
                geographic_reference=str(p.get("region", "India")),
                evidence_type="rag_guidance",
                verification_status="VERIFIED",
                uncertainty_note="Retrieved reference guidance passage; apply to local context via human review.",
            )
        )
        c_idx += 1

    # Explicit UNKNOWN disclosures when key evidence is missing
    if not inp.extraction.vision_findings:
        candidates.append(
            ClaimContract(
                claim_id=f"CLM-{c_idx:03d}",
                claim_text="Flood inundation extent from CV segmentation is unknown because no analysed imagery is attached.",
                claim_category="flood_extent",
                source_references=[],
                source_timestamps=[],
                geographic_reference=geo_label,
                evidence_type="none",
                verification_status="UNKNOWN",
                uncertainty_note="No CV analysis attached.",
            )
        )
        c_idx += 1

    candidates.append(
        ClaimContract(
            claim_id=f"CLM-{c_idx:03d}",
            claim_text="Water depth, flow velocity, CWC gauge stage (WL/DL/HFL), casualties, and affected population headcount are UNKNOWN from current local datasets.",
            claim_category="exposure",
            source_references=[],
            source_timestamps=[],
            geographic_reference=geo_label,
            evidence_type="none",
            verification_status="UNKNOWN",
            uncertainty_note="No gauge telemetry, depth model, or micro-exposure census dataset loaded.",
        )
    )

    llm_tel: dict[str, object] = {"ollama_used": False, "eval_count": 0, "prompt_eval_count": 0}
    summary_text = ""
    if inp.use_llm:
        prompt = (
            "You are the Impact Assessment Agent in ResQ India. "
            "Summarise ONLY the supplied verified/inferred facts and missing items in 2 concise sentences as JSON {\"summary\": \"...\"}. "
            "Never invent casualties, gauge levels, depth, or dispatch orders. "
            f"Incident: {inp.title} ({inp.hazard_type}) at {geo_label or 'unspecified location'}. "
            f"Claims: {[c.claim_text for c in candidates[:6]]}"
        )
        ollama_resp, llm_tel = try_ollama_json(prompt)
        if ollama_resp and isinstance(ollama_resp.get("summary"), str) and not validate_safety_text(ollama_resp):
            summary_text = ollama_resp["summary"].strip()

    if not summary_text:
        summary_text = (
            f"Incident '{inp.title}' ({inp.hazard_type}) at {geo_label or 'unspecified location'} "
            f"synthesizes {len(inp.extraction.facts)} extracted fact(s), "
            f"{len(inp.geospatial.observed_spatial_facts)} observed spatial context item(s), and "
            f"{len(inp.retrieved_passages)} retrieved reference passage(s). "
            "All findings require qualified human review before operational use."
        )

    impact_summary = {
        "flood_extent_observations": [
            {
                "analysis_id": vf["analysis_id"],
                "flood_pixel_fraction": vf["flood_pixel_fraction"],
                "maturity_state": vf["maturity_state"],
            }
            for vf in inp.extraction.vision_findings
        ],
        "intersecting_layers": inp.geospatial.geo_summary.get("intersecting_layers", []),
        "india_states": india_ctx.get("states", []),
        "india_districts": india_ctx.get("districts", []),
        "uncertainties": ["Single-image segmentation cannot measure water depth, velocity, structural damage, or casualties."],
        "missing_information": inp.extraction.missing_information + inp.geospatial.missing_spatial_evidence,
        "non_inferred_metrics_notice": "Depth, velocity, structural damage, CWC gauge levels, and casualties are not inferred from masks.",
    }

    return ImpactAssessmentOutput(
        draft_summary=summary_text,
        candidate_claims=candidates,
        impact_summary=impact_summary,
        llm_telemetry=llm_tel,
    )
