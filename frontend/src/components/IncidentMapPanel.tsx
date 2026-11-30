import React from "react";
import type { IncidentDetail } from "../services/api";
import { ProvenanceBadge } from "./ProvenanceBadge";

interface Props {
  incident: IncidentDetail;
}

export const IncidentMapPanel: React.FC<Props> = ({ incident }) => {
  const { location } = incident;
  const hasCoords = location.latitude !== null && location.longitude !== null;
  const latestGeo = incident.assessments[0]?.result?.geospatial_summary;

  return (
    <div className="split-pane">
      <div className="survey-panel">
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 12 }}>
          <div>
            <h3 className="section-title" style={{ marginBottom: 2 }}>
              Offline Cartographic Survey View
            </h3>
            <span className="mono" style={{ fontSize: 11, color: "var(--color-ink-secondary)" }}>
              CRS: EPSG:4326 (WGS84) · Local Survey Grid (No External Tile Server)
            </span>
          </div>
          <ProvenanceBadge value={location.verification_status} />
        </div>

        <div
          style={{
            height: 300,
            border: "1px solid var(--color-border)",
            borderRadius: 8,
            backgroundImage:
              "linear-gradient(to right, rgba(34, 211, 238, 0.08) 1px, transparent 1px), linear-gradient(to bottom, rgba(34, 211, 238, 0.08) 1px, transparent 1px)",
            backgroundSize: "32px 32px",
            backgroundColor: "var(--color-recessed)",
            position: "relative",
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
          }}
        >
          {hasCoords ? (
            <div style={{ textAlign: "center" }}>
              <svg width="36" height="36" viewBox="0 0 24 24" fill="none" stroke="#22D3EE" strokeWidth="2">
                <circle cx="12" cy="12" r="9" />
                <circle cx="12" cy="12" r="2.5" fill="#0F4C5C" />
                <line x1="12" y1="1" x2="12" y2="5" />
                <line x1="12" y1="19" x2="12" y2="23" />
                <line x1="1" y1="12" x2="5" y2="12" />
                <line x1="19" y1="12" x2="23" y2="12" />
              </svg>
              <div className="mono" style={{ marginTop: 8, fontSize: 12, fontWeight: 600 }}>
                {location.latitude?.toFixed(5)}, {location.longitude?.toFixed(5)}
              </div>
              <div style={{ fontSize: 12, color: "var(--color-ink-secondary)" }}>{location.label || "Incident Point"}</div>
            </div>
          ) : (
            <div style={{ textAlign: "center", padding: 24, maxWidth: 360 }}>
              <strong style={{ display: "block", marginBottom: 4 }}>No Coordinates Supplied</strong>
              <span style={{ fontSize: 13, color: "var(--color-ink-secondary)" }}>
                ResQ-Vision AI never infers GPS coordinates from ordinary photographs. Enter verified WGS84 coordinates to enable spatial summaries.
              </span>
            </div>
          )}
        </div>
      </div>

      <div className="survey-panel">
        <h4 className="section-title">Layer Metadata &amp; Safety Notice</h4>
        <div className="mono" style={{ fontSize: 12, color: "var(--color-ink-secondary)", display: "flex", flexDirection: "column", gap: 6 }}>
          <div>location_label: {location.label || "unspecified"}</div>
          <div>verification: {location.verification_status}</div>
          <div>geospatial_status: {latestGeo?.status ?? "not_run"}</div>
        </div>
        <div style={{ marginTop: 12, padding: 12, background: "var(--color-amber-tint)", border: "1px solid rgba(245, 158, 11, 0.4)", borderRadius: 8, fontSize: 12, color: "#FCD34D" }}>
          <strong>Route Safety Limitation:</strong> Any spatial distance or candidate route is strictly a{" "}
          <em>candidate route for human verification</em> and never certifies road passability.
        </div>
      </div>
    </div>
  );
};

