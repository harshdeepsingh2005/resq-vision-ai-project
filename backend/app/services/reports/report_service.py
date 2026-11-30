"""Structured Markdown incident report generator preserving provenance and citations."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from pathlib import Path

from backend.app.core.config import settings
from backend.app.models.entities import Assessment, Incident


def generate_markdown_report(incident: Incident, assessment: Assessment | None, version: int) -> tuple[str, Path]:
    """Render an evidence-separated Markdown report and write it to REPORT_DIR."""
    settings.ensure_runtime_dirs()
    now_iso = datetime.now(timezone.utc).isoformat()
    lines = [
        f"# ResQ-Vision AI — Incident Report (v{version})",
        "",
        "> **ADVISORY ONLY:** Academic Decision-Support Prototype. Human Review Required. "
        "This report does not constitute an automated dispatch or public evacuation order.",
        "",
        "## 1. Incident Metadata",
        f"- **Incident ID:** `{incident.id}`",
        f"- **Title:** {incident.title}",
        f"- **Hazard Type:** `{incident.hazard_type}`",
        f"- **Location:** {incident.location_label or 'Unspecified'} (`{incident.location_verification_status}`)",
        f"- **Coordinates (WGS84):** `{incident.latitude}, {incident.longitude}`"
        if incident.latitude is not None
        else "- **Coordinates (WGS84):** `Not provided`",
        f"- **Generated At (UTC):** `{now_iso}`",
        "",
    ]

    if assessment and assessment.result_json:
        res = assessment.result_json
        assess = res.get("assessment", {})
        lines.extend(
            [
                "## 2. Evidence & Findings (Provenance-Tagged)",
                f"**Summary:** {assess.get('summary', 'N/A')}",
                "",
            ]
        )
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
        guidance = res.get("retrieved_guidance", [])
        if guidance:
            for g in guidance:
                lines.append(
                    f"- **{g.get('title')}** — {g.get('publisher')} ({g.get('published_at')}) "
                    f"[{g.get('section')}] (`{g.get('source_id')}`)"
                )
        else:
            lines.append("- *No guidance passages retrieved.*")

        lines.extend(["", "## 5. Draft Response Options (Requires Human Approval)"])
        for opt in res.get("response_plan", {}).get("options", []):
            lines.append(f"### {opt.get('title')} (Priority: `{opt.get('priority')}`)")
            lines.append(f"- **Purpose:** {opt.get('purpose')}")
            lines.append(f"- **Assumptions:** {'; '.join(opt.get('assumptions', []))}")
            lines.append(f"- **Risks & Limitations:** {'; '.join(opt.get('risks_and_limitations', []))}")

    storage_key = f"report_{incident.id}_{uuid.uuid4().hex[:8]}.md"
    out_path = settings.report_dir / storage_key
    out_path.write_text("\n".join(lines), encoding="utf-8")
    return storage_key, out_path

