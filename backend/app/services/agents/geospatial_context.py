"""Agent 2: Geospatial Context Agent — runs deterministic GIS intersections and separates observation vs inference."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from backend.app.services.agents.types import GeospatialContextInput, GeospatialContextOutput
from backend.app.services.geospatial.geo_service import summarize_geospatial_context
from backend.app.services.geospatial.india_gis_service import query_india_spatial_context


def run_geospatial_context_agent(inp: GeospatialContextInput) -> GeospatialContextOutput:
    """Invoke deterministic spatial tools; never ask an LLM to compute GIS intersections."""
    if not inp.enabled:
        return GeospatialContextOutput(
            status="skipped",
            geo_summary={"status": "skipped", "reason": "Disabled by workflow/ablation config.", "distances_km": [], "intersecting_layers": []},
            missing_spatial_evidence=["Geospatial Context Agent disabled."],
        )

    geo_summary = summarize_geospatial_context(
        inp.latitude,
        inp.longitude,
        inp.verification_status,
        inp.resources,
        inp.layers,
    )
    india_ctx = geo_summary.get("india_context") or {}
    if not india_ctx and len(inp.bbox) == 4:
        india_ctx = query_india_spatial_context(bbox=inp.bbox)

    now_iso = datetime.now(timezone.utc).date().isoformat()
    observed: list[str] = []
    inferred: list[str] = []
    missing: list[str] = []
    source_pool: dict[str, dict[str, Any]] = {}

    if geo_summary["status"] == "completed":
        source_pool["gis:india_admin_context"] = {
            "type": "gis_intersection",
            "timestamp": now_iso,
            "crs": "EPSG:4326",
            "metric_crs": india_ctx.get("metric_crs", "EPSG:7755"),
        }
        states = india_ctx.get("states", [])
        districts = india_ctx.get("districts", [])
        if states:
            observed.append(
                f"Deterministic point-in-polygon intersects Indian State/UT: {', '.join(states)}"
                + (f" (District: {', '.join(districts)})" if districts else "")
                + "."
            )
        else:
            missing.append("Coordinates fall outside indexed Indian ADM1/ADM2 state/district boundaries.")

        for layer in geo_summary.get("intersecting_layers", []):
            l_ref = f"gis_layer:{layer['layer_id']}"
            source_pool[l_ref] = {"type": "gis_intersection", "timestamp": now_iso, "crs": layer.get("crs", "EPSG:4326")}
            observed.append(f"Incident intersects local GIS layer '{layer['name']}' ({layer['crs']}).")

        for river in india_ctx.get("nearby_rivers", [])[:3]:
            inferred.append(
                f"River proximity (metric buffer): {river['name']} lies {river['distance_km']} km from incident point (does not establish gauge stage)."
            )
        for sett in india_ctx.get("nearby_settlements", [])[:3]:
            inferred.append(
                f"Gazetteer settlement proximity: {sett['name']} is {sett['distance_km']} km away (not exposed population count)."
            )
        for dist in geo_summary.get("distances_km", [])[:3]:
            inferred.append(
                f"Resource '{dist['resource_name']}' is {dist['straight_line_km']} km straight-line away (route passability unverified)."
            )
    else:
        missing.append(geo_summary.get("reason", "Geospatial intersection skipped or pending coordinate verification."))

    return GeospatialContextOutput(
        status=geo_summary["status"],
        geo_summary=geo_summary,
        india_context=india_ctx,
        observed_spatial_facts=observed,
        inferred_spatial_relationships=inferred,
        missing_spatial_evidence=missing,
        source_pool=source_pool,
    )
