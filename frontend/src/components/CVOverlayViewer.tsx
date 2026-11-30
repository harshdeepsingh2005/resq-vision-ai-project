import React, { useState } from "react";
import type { CVAnalysis, MediaItem } from "../services/api";
import { ProvenanceBadge } from "./ProvenanceBadge";

interface Props {
  analysis: CVAnalysis;
  media: MediaItem | undefined;
  onReview: (analysisId: string, status: "confirmed" | "incorrect" | "uncertain", notes: string) => Promise<void>;
}

export const CVOverlayViewer: React.FC<Props> = ({ analysis, media, onReview }) => {
  const [opacity, setOpacity] = useState<number>(75);
  const [notes, setNotes] = useState<string>("");
  const [submitting, setSubmitting] = useState<boolean>(false);

  const classes = analysis.prediction?.predictions?.classes ?? [];
  const flood = classes.find((c) => c.label === "flood_water");
  const model = analysis.prediction?.model;
  const limitations = analysis.prediction?.limitations ?? [];
  const latestReview = analysis.reviews[analysis.reviews.length - 1];

  const handleReview = async (status: "confirmed" | "incorrect" | "uncertain") => {
    setSubmitting(true);
    try {
      await onReview(analysis.id, status, notes);
      setNotes("");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="split-pane">
      <div className="survey-panel">
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 12 }}>
          <div>
            <h3 className="section-title" style={{ marginBottom: 2 }}>
              Segmentation Overlay Viewport
            </h3>
            <span className="mono" style={{ fontSize: 11, color: "var(--color-ink-secondary)" }}>
              {media?.original_filename ?? analysis.media_id} · {analysis.duration_ms} ms
            </span>
          </div>
          <ProvenanceBadge value={latestReview ? latestReview.review_status : "model_predicted"} />
        </div>

        <div
          style={{
            position: "relative",
            background: "var(--color-recessed)",
            border: "1px solid var(--color-border)",
            borderRadius: "8px",
            overflow: "hidden",
            minHeight: 280,
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
          }}
        >
          {media && (
            <img
              src={media.preview_url}
              alt={`Original ${media.original_filename}`}
              style={{ width: "100%", display: "block", objectFit: "contain", maxHeight: 420 }}
            />
          )}
          {analysis.overlay_url && (
            <img
              src={analysis.overlay_url}
              alt="Flood segmentation mask overlay"
              style={{
                position: "absolute",
                inset: 0,
                width: "100%",
                height: "100%",
                objectFit: "contain",
                opacity: opacity / 100,
                pointerEvents: "none",
              }}
            />
          )}
        </div>

        <div style={{ display: "flex", alignItems: "center", gap: 12, marginTop: 12 }}>
          <label className="field-label" htmlFor={`opacity-${analysis.id}`}>
            Overlay Opacity
          </label>
          <input
            id={`opacity-${analysis.id}`}
            type="range"
            min={0}
            max={100}
            value={opacity}
            onChange={(e) => setOpacity(Number(e.target.value))}
            style={{ flex: 1, accentColor: "var(--color-cyan)" }}
          />
          <span className="mono" style={{ fontSize: 12, width: 42, textAlign: "right" }}>
            {opacity}%
          </span>
        </div>
      </div>

      <div className="survey-panel" style={{ display: "flex", flexDirection: "column", gap: 14 }}>
        <div>
          <h4 className="section-title">Model &amp; Class Telemetry</h4>
          <div className="mono" style={{ fontSize: 12, color: "var(--color-ink-secondary)" }}>
            <div>model: {model?.name ?? "unet_flood_baseline"} v{model?.version ?? "0.1.0"}</div>
            <div>digest: {model?.weights_digest ?? "unknown"}</div>
            <div>
              flood_water:{" "}
              <strong style={{ color: "var(--color-ink-primary)" }}>
                {flood ? `${(flood.pixel_fraction * 100).toFixed(1)}%` : "0.0%"}
              </strong>{" "}
              (score {flood?.mean_score.toFixed(2) ?? "0.00"})
            </div>
          </div>
        </div>

        <div>
          <h4 className="section-title">Class Legend</h4>
          <div style={{ display: "flex", gap: 12, fontSize: 12 }}>
            <span style={{ display: "inline-flex", alignItems: "center", gap: 6 }}>
              <span style={{ width: 12, height: 12, background: "#06B6D4", borderRadius: 3, display: "inline-block" }} />
              flood_water
            </span>
            <span style={{ display: "inline-flex", alignItems: "center", gap: 6 }}>
              <span style={{ width: 12, height: 12, background: "#182234", border: "1px solid #334155", borderRadius: 3, display: "inline-block" }} />
              background
            </span>
          </div>
        </div>

        <div style={{ background: "var(--color-amber-tint)", border: "1px solid rgba(245, 158, 11, 0.4)", borderRadius: 8, padding: 12, fontSize: 12, color: "#FCD34D" }}>
          <strong>Limitations:</strong>
          <ul style={{ margin: "4px 0 0", paddingLeft: 18 }}>
            {limitations.map((lim, idx) => (
              <li key={idx}>{lim}</li>
            ))}
          </ul>
        </div>

        <div>
          <h4 className="section-title">Human Verification (Immutable Log)</h4>
          <div className="field-group">
            <label className="field-label" htmlFor={`notes-${analysis.id}`}>
              Reviewer Notes
            </label>
            <textarea
              id={`notes-${analysis.id}`}
              className="textarea"
              placeholder="Record cloud/shadow occlusion, false positives, or verification notes..."
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
            />
          </div>
          <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
            <button className="btn btn-primary" disabled={submitting} onClick={() => handleReview("confirmed")}>
              Confirm
            </button>
            <button className="btn btn-secondary" disabled={submitting} onClick={() => handleReview("uncertain")}>
              Flag Uncertain
            </button>
            <button className="btn btn-danger" disabled={submitting} onClick={() => handleReview("incorrect")}>
              Mark Incorrect
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};

