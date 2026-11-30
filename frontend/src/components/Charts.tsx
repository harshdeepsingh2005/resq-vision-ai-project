import React from "react";
import type { Incident } from "../services/api";

export const IncidentSpatialPlot: React.FC<{
  incidents: Incident[];
  onSelect: (id: string) => void;
}> = ({ incidents, onSelect }) => {
  const geoIncidents = incidents.filter(
    (i) => i.location.latitude !== null && i.location.longitude !== null
  );

  return (
    <div
      style={{
        position: "relative",
        height: 240,
        border: "1px solid var(--color-border)",
        borderRadius: 6,
        background: "var(--color-recessed)",
        overflow: "hidden",
      }}
    >
      <svg width="100%" height="100%" viewBox="0 0 600 240" preserveAspectRatio="none" aria-label="Incident WGS84 Distribution Plot">
        {/* Graticule lines */}
        {[60, 120, 180, 240, 300, 360, 420, 480, 540].map((x) => (
          <line key={`x-${x}`} x1={x} y1={0} x2={x} y2={240} stroke="var(--color-border)" strokeWidth="1" strokeDasharray="2 4" />
        ))}
        {[48, 96, 144, 192].map((y) => (
          <line key={`y-${y}`} x1={0} y1={y} x2={600} y2={y} stroke="var(--color-border)" strokeWidth="1" strokeDasharray="2 4" />
        ))}
        {/* Equator & Prime Meridian */}
        <line x1={0} y1={120} x2={600} y2={120} stroke="var(--color-border-strong)" strokeWidth="1" />
        <line x1={300} y1={0} x2={300} y2={240} stroke="var(--color-border-strong)" strokeWidth="1" />

        {geoIncidents.map((inc) => {
          const lon = inc.location.longitude ?? 0;
          const lat = inc.location.latitude ?? 0;
          const x = ((lon + 180) / 360) * 600;
          const y = ((90 - lat) / 180) * 240;
          const color =
            inc.location.verification_status === "unverified"
              ? "var(--color-amber)"
              : "var(--color-cyan)";
          return (
            <g key={inc.id} style={{ cursor: "pointer" }} onClick={() => onSelect(inc.id)}>
              <circle cx={x} cy={y} r={11} fill={color} fillOpacity={0.18} />
              <circle cx={x} cy={y} r={4.5} fill={color} stroke="var(--color-recessed)" strokeWidth="1.5" />
              <title>{`${inc.title} (${lat.toFixed(3)}, ${lon.toFixed(3)})`}</title>
            </g>
          );
        })}
      </svg>

      <div
        className="mono"
        style={{
          position: "absolute",
          bottom: 8,
          left: 10,
          fontSize: 10.5,
          color: "var(--color-ink-muted)",
          background: "var(--color-surface)",
          padding: "2px 8px",
          borderRadius: 4,
          border: "1px solid var(--color-border)",
        }}
      >
        EPSG:4326 Graticule · {geoIncidents.length} geolocated / {incidents.length} total
      </div>
    </div>
  );
};

export const HazardBarChart: React.FC<{ incidents: Incident[] }> = ({ incidents }) => {
  const hazards = ["flood", "earthquake", "landslide", "fire"];
  const counts = hazards.map((h) => ({
    label: h,
    count: incidents.filter((i) => i.hazard_type === h).length,
  }));
  const max = Math.max(...counts.map((c) => c.count), 1);

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
      {counts.map((c) => (
        <div key={c.label}>
          <div style={{ display: "flex", justifyContent: "space-between", fontSize: 12, marginBottom: 4 }}>
            <span className="mono">{c.label}</span>
            <span className="mono" style={{ color: "var(--color-ink-secondary)" }}>{c.count}</span>
          </div>
          <div style={{ height: 7, background: "var(--color-recessed)", borderRadius: 999, overflow: "hidden", border: "1px solid var(--color-border)" }}>
            <div
              style={{
                width: `${(c.count / max) * 100}%`,
                height: "100%",
                background: c.label === "flood" ? "var(--color-cyan)" : "var(--color-violet)",
                transition: "width 200ms ease",
              }}
            />
          </div>
        </div>
      ))}
    </div>
  );
};

export const AgentPipelineDiagram: React.FC<{
  events?: Array<{ node_name: string; event_type: string; duration_ms: number }>;
}> = ({ events }) => {
  const nodes = [
    "input_validation_agent",
    "vision_interpretation_agent",
    "evidence_analysis_agent",
    "rag_research_agent",
    "geospatial_analysis_agent",
    "impact_assessment_agent",
    "response_planning_agent",
    "safety_validation_agent",
  ];

  return (
    <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(175px, 1fr))", gap: 8 }}>
      {nodes.map((name, idx) => {
        const ev = events?.find((e) => e.node_name === name);
        const status = ev?.event_type ?? "idle";
        const dotColor =
          status === "completed"
            ? "var(--color-lime)"
            : status === "needs_review"
            ? "var(--color-amber)"
            : status === "failed"
            ? "var(--color-coral)"
            : status === "skipped"
            ? "var(--color-ink-muted)"
            : "var(--color-border-strong)";

        return (
          <div
            key={name}
            style={{
              padding: "9px 11px",
              borderRadius: 6,
              background: "var(--color-recessed)",
              border: "1px solid var(--color-border)",
              display: "flex",
              flexDirection: "column",
              gap: 4,
            }}
          >
            <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 6 }}>
              <span className="mono" style={{ fontSize: 10, color: "var(--color-ink-muted)" }}>
                0{idx + 1}
              </span>
              <span
                style={{
                  width: 8,
                  height: 8,
                  borderRadius: 999,
                  background: dotColor,
                  display: "inline-block",
                }}
              />
            </div>
            <div style={{ fontSize: 11.5, fontWeight: 600 }}>
              {name.replace(/_agent$/, "").replace(/_/g, " ")}
            </div>
            <div className="mono" style={{ fontSize: 10, color: "var(--color-ink-secondary)" }}>
              {ev ? `${ev.event_type} · ${ev.duration_ms}ms` : "awaiting run"}
            </div>
          </div>
        );
      })}
    </div>
  );
};

