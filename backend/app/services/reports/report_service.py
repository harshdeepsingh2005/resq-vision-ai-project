"""Structured Markdown, JSON, and valid binary PDF incident report generator."""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from backend.app.core.config import settings
from backend.app.models.entities import Assessment, Incident


def build_report_payload(incident: Incident, assessment: Assessment | None, version: int) -> dict[str, Any]:
    """Assemble structured JSON report payload preserving all provenance and citations."""
    now_iso = datetime.now(timezone.utc).isoformat()
    res = assessment.result_json if (assessment and assessment.result_json) else {}
    return {
        "report_version": version,
        "generated_at_utc": now_iso,
        "advisory_notice": (
            "ADVISORY ONLY: Academic Decision-Support Prototype. Human Review Required. "
            "Not an automated dispatch or public evacuation order."
        ),
        "incident": {
            "id": incident.id,
            "title": incident.title,
            "hazard_type": incident.hazard_type,
            "location_label": incident.location_label,
            "latitude": incident.latitude,
            "longitude": incident.longitude,
            "location_verification_status": incident.location_verification_status,
            "status": incident.status,
        },
        "assessment": res.get("assessment", {}),
        "grouped_claims": res.get("grouped_claims", {}),
        "verification_metrics": res.get("verification_metrics", {}),
        "vision_interpretation": res.get("vision_interpretation", {}),
        "impact_assessment": res.get("impact_assessment", {}),
        "geospatial_summary": res.get("geospatial_summary", {}),
        "retrieved_guidance": res.get("retrieved_guidance", []),
        "response_plan": res.get("response_plan", {}),
        "human_review_status": assessment.human_review_status if assessment else "not_assessed",
    }


def generate_markdown_report(incident: Incident, assessment: Assessment | None, version: int) -> tuple[str, Path]:
    """Render an evidence-separated Markdown report and write it to REPORT_DIR."""
    settings.ensure_runtime_dirs()
    payload = build_report_payload(incident, assessment, version)
    lines = [
        f"# ResQ India — Evidence-Grounded Briefing Report (v{version})",
        "",
        f"> **{payload['advisory_notice']}**",
        "",
        "## 1. Incident Metadata",
        f"- **Incident ID:** `{incident.id}`",
        f"- **Title:** {incident.title}",
        f"- **Hazard Type:** `{incident.hazard_type}`",
        f"- **Location:** {incident.location_label or 'Unspecified'} (`{incident.location_verification_status}`)",
        f"- **Coordinates (WGS84):** `{incident.latitude}, {incident.longitude}`"
        if incident.latitude is not None
        else "- **Coordinates (WGS84):** `Not provided`",
        f"- **Generated At (UTC):** `{payload['generated_at_utc']}`",
        "",
    ]

    assess = payload["assessment"]
    grouped = payload.get("grouped_claims", {})
    if assess:
        lines.extend(
            [
                "## 2. Claim-Level Verification Summary",
                f"**Summary:** {assess.get('summary', 'N/A')}",
                "",
            ]
        )
        if grouped:
            for status_key in ("VERIFIED", "INFERRED", "CONFLICTING", "UNVERIFIED", "UNKNOWN"):
                bucket = grouped.get(status_key, [])
                if not bucket:
                    continue
                lines.append(f"### {status_key} Findings ({len(bucket)})")
                for clm in bucket:
                    refs = ", ".join(clm.get("source_references") or []) or "none"
                    lines.append(
                        f"- **[{clm.get('claim_id')}]** {clm.get('claim_text')} "
                        f"*(Category: `{clm.get('claim_category')}` | Refs: `{refs}` | "
                        f"Geo: `{clm.get('geographic_reference') or 'N/A'}` | {clm.get('uncertainty_note')})*"
                    )
                lines.append("")
        else:
            for item in assess.get("evidence_items", []):
                lines.append(
                    f"- **[{item.get('provenance')}]** {item.get('claim')} "
                    f"*(Ref: `{item.get('evidence_id')}` — {item.get('confidence_note')})*"
                )

        lines.extend(["", "## 3. Uncertainties, Conflicts & Missing Information"])
        for u in assess.get("uncertainties", []):
            lines.append(f"- **Uncertainty:** {u}")
        for c in assess.get("conflicts", []):
            lines.append(f"- **Conflict:** {c}")
        for m in assess.get("missing_information", []):
            lines.append(f"- **Missing:** {m}")

    lines.extend(["", "## 4. Retrieved Guidance Citations"])
    guidance = payload["retrieved_guidance"]
    if guidance:
        for g in guidance:
            lines.append(
                f"- **{g.get('title')}** — {g.get('publisher')} ({g.get('published_at')}) "
                f"[{g.get('section')}] (`{g.get('source_id')}`)"
            )
    else:
        lines.append("- *No guidance passages retrieved.*")

    lines.extend(["", "## 5. Draft Response Options (Requires Human Approval)"])
    for opt in payload["response_plan"].get("options", []):
        lines.append(f"### {opt.get('title')} (Priority: `{opt.get('priority')}`)")
        lines.append(f"- **Purpose:** {opt.get('purpose')}")
        lines.append(f"- **Assumptions:** {'; '.join(opt.get('assumptions', []))}")
        lines.append(f"- **Risks & Limitations:** {'; '.join(opt.get('risks_and_limitations', []))}")

    storage_key = f"report_{incident.id}_{uuid.uuid4().hex[:8]}.md"
    out_path = settings.report_dir / storage_key
    out_path.write_text("\n".join(lines), encoding="utf-8")
    return storage_key, out_path


def render_simple_pdf(text: str) -> bytes:
    """Generate a valid single/multi-page PDF 1.4 binary without external C dependencies."""
    lines = [line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)") for line in text.splitlines()]
    lines_per_page = 48
    pages = [lines[i : i + lines_per_page] for i in range(0, max(len(lines), 1), lines_per_page)]

    objects: list[bytes] = []
    # Obj 1: Catalog, Obj 2: Pages, Obj 3: Font
    page_obj_ids = []
    next_id = 4
    page_content_pairs: list[tuple[int, int, bytes]] = []
    for page_lines in pages:
        content_ops = ["BT", "/F1 9 Tf", "40 760 Td", "14 TL"]
        for idx, line in enumerate(page_lines):
            safe = line[:95]
            if idx == 0:
                content_ops.append(f"({safe}) Tj")
            else:
                content_ops.append(f"T* ({safe}) Tj")
        content_ops.append("ET")
        stream = "\n".join(content_ops).encode("latin-1", errors="replace")
        p_id = next_id
        c_id = next_id + 1
        next_id += 2
        page_obj_ids.append(p_id)
        page_content_pairs.append((p_id, c_id, stream))

    objects.append(b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n")
    kids = " ".join(f"{pid} 0 R" for pid in page_obj_ids)
    objects.append(f"2 0 obj\n<< /Type /Pages /Kids [{kids}] /Count {len(page_obj_ids)} >>\nendobj\n".encode("ascii"))
    objects.append(b"3 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Courier >>\nendobj\n")

    for p_id, c_id, stream in page_content_pairs:
        objects.append(
            f"{p_id} 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            f"/Resources << /Font << /F1 3 0 R >> >> /Contents {c_id} 0 R >>\nendobj\n".encode("ascii")
        )
        objects.append(
            f"{c_id} 0 obj\n<< /Length {len(stream)} >>\nstream\n".encode("ascii")
            + stream
            + b"\nendstream\nendobj\n"
        )

    out = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objects:
        offsets.append(len(out))
        out.extend(obj)

    xref_pos = len(out)
    out.extend(f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode("ascii"))
    for off in offsets[1:]:
        out.extend(f"{off:010d} 00000 n \n".encode("ascii"))
    out.extend(
        f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("ascii")
    )
    return bytes(out)


def write_json_report(incident: Incident, assessment: Assessment | None, version: int) -> bytes:
    payload = build_report_payload(incident, assessment, version)
    return json.dumps(payload, indent=2).encode("utf-8")
