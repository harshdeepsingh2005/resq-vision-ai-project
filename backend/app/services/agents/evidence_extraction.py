"""Agent 1: Evidence Extraction Agent — extracts verifiable source-backed facts without invention."""

from __future__ import annotations

from typing import Any

from backend.app.services.agents.llm_client import sanitize_untrusted_text
from backend.app.services.agents.types import (
    EvidenceExtractionInput,
    EvidenceExtractionOutput,
    ExtractedFact,
)


def run_evidence_extraction_agent(inp: EvidenceExtractionInput) -> EvidenceExtractionOutput:
    """Extract incident narrative facts, CV observations, missing evidence, and source pool."""
    clean_desc, injection_flagged = sanitize_untrusted_text(inp.description)
    missing_info: list[str] = []
    initial_conflicts: list[str] = []
    facts: list[ExtractedFact] = []
    source_pool: dict[str, dict[str, Any]] = {}

    if not clean_desc:
        missing_info.append("Incident narrative description is empty.")
    else:
        inc_ref = f"incident:{inp.incident_id}"
        source_pool[inc_ref] = {
            "type": "incident_report",
            "timestamp": inp.reported_at,
            "location": inp.location_label or None,
            "verified": False,
        }
        facts.append(
            ExtractedFact(
                fact_id="FACT-INC-1",
                text=f"Reported incident description: {clean_desc[:300]}",
                category="incident_narrative",
                source_reference=inc_ref,
                source_timestamp=inp.reported_at,
                geographic_reference=inp.location_label or None,
                evidence_type="incident_report",
            )
        )

    if inp.latitude is None or inp.longitude is None:
        missing_info.append("Verified incident coordinates (latitude/longitude) are missing.")
    elif inp.location_verification_status == "unverified":
        missing_info.append("Supplied coordinates are marked unverified.")

    if injection_flagged:
        initial_conflicts.append(
            "Potential prompt-injection phrasing detected in incident narrative; treated strictly as untrusted data."
        )

    vision_findings: list[dict[str, Any]] = []
    if not inp.analyses:
        missing_info.append("No computer-vision analysis records were attached.")

    untrained_present = False
    for idx, analysis in enumerate(inp.analyses, start=1):
        a_id = str(analysis["id"])
        pred = analysis.get("prediction_json") or {}
        model_info = pred.get("model", {})
        classes = pred.get("predictions", {}).get("classes", [])
        flood_cls = next((c for c in classes if c.get("label") == "flood_water"), {})
        maturity = model_info.get("maturity_state", "untrained" if not model_info.get("weights_loaded") else "trained")
        if maturity == "untrained":
            untrained_present = True
        human_rev = inp.reviews_by_analysis.get(a_id, "pending")
        flood_frac = float(flood_cls.get("pixel_fraction", 0.0))
        mean_score = float(flood_cls.get("mean_score", 0.0))

        finding = {
            "analysis_id": a_id,
            "media_id": str(analysis.get("media_id", "")),
            "model_name": model_info.get("name", "unet_flood_baseline"),
            "maturity_state": maturity,
            "flood_pixel_fraction": flood_frac,
            "mean_score": mean_score,
            "human_review": human_rev,
            "created_at": str(analysis.get("created_at", inp.reported_at)),
        }
        vision_findings.append(finding)

        cv_ref = f"cv_analysis:{a_id}"
        source_pool[cv_ref] = {
            "type": "sar_segmentation",
            "timestamp": finding["created_at"],
            "human_review": human_rev,
            "maturity_state": maturity,
            "flood_pixel_fraction": flood_frac,
        }
        if human_rev == "incorrect":
            initial_conflicts.append(f"CV analysis {a_id} was marked 'incorrect' by human reviewer.")

        facts.append(
            ExtractedFact(
                fact_id=f"FACT-CV-{idx}",
                text=(
                    f"CV segmentation ({finding['model_name']}, state={maturity}) "
                    f"estimated {round(flood_frac * 100, 1)}% flood_water pixel fraction."
                ),
                category="flood_extent",
                source_reference=cv_ref,
                source_timestamp=finding["created_at"],
                geographic_reference=inp.location_label or None,
                evidence_type="sar_segmentation",
                metadata=finding,
            )
        )

    if untrained_present:
        initial_conflicts.append(
            "Attached CV output comes from an untrained baseline initialization; treat visual mask as uncalibrated."
        )

    for idx, scene in enumerate(inp.scene_metadata, start=1):
        s_id = str(scene.get("id", f"scene_{idx}"))
        s_ref = f"scene:{s_id}"
        acq = str(scene.get("acquisition_at", "unknown"))
        meta = scene.get("metadata") or {}
        states = meta.get("india_states", [])
        geo_ref = ", ".join(states) if states else (inp.location_label or None)
        source_pool[s_ref] = {
            "type": "sar_observation",
            "timestamp": acq,
            "crs": scene.get("crs", "EPSG:4326"),
            "bbox": scene.get("bbox", []),
        }
        facts.append(
            ExtractedFact(
                fact_id=f"FACT-SAT-{idx}",
                text=(
                    f"Sentinel-1 observation {s_id} acquired {acq} ({scene.get('crs', 'EPSG:4326')}, "
                    f"resolution {scene.get('resolution_m', 10)} m)."
                ),
                category="flood_extent",
                source_reference=s_ref,
                source_timestamp=acq,
                geographic_reference=geo_ref,
                evidence_type="sar_segmentation",
                metadata=scene,
            )
        )

    return EvidenceExtractionOutput(
        clean_description=clean_desc,
        injection_flagged=injection_flagged,
        facts=facts,
        vision_findings=vision_findings,
        missing_information=missing_info,
        initial_conflicts=initial_conflicts,
        source_pool=source_pool,
    )
