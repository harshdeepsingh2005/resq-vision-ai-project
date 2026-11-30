import React, { useState } from "react";
import { api, type IncidentDetail } from "../services/api";
import { AgentTraceInspector } from "./AgentTraceInspector";
import { CVOverlayViewer } from "./CVOverlayViewer";
import { IncidentMapPanel } from "./IncidentMapPanel";
import { ProvenanceBadge } from "./ProvenanceBadge";

interface Props {
  incident: IncidentDetail;
  onBack: () => void;
  onReload: (tab?: WorkspaceTab) => Promise<void>;
  onError: (msg: string) => void;
  initialTab?: WorkspaceTab;
}

export type WorkspaceTab =
  | "overview"
  | "imagery"
  | "vision"
  | "geospatial"
  | "ai"
  | "impact"
  | "timeline"
  | "reports";

export const IncidentWorkspace: React.FC<Props> = ({
  incident,
  onBack,
  onReload,
  onError,
  initialTab = "overview",
}) => {
  const [tab, setTab] = useState<WorkspaceTab>(initialTab);
  const [busy, setBusy] = useState(false);

  const latestAnalysis = incident.analyses[0];
  const latestAssessment = incident.assessments[0];

  const handleUploadMedia = async (e: React.ChangeEvent<HTMLInputElement>) => {
    if (!e.target.files?.[0]) return;
    setBusy(true);
    try {
      await api.uploadMedia(incident.id, e.target.files[0]);
      await onReload("imagery");
      setTab("imagery");
    } catch (err) {
      onError(err instanceof Error ? err.message : "Upload failed.");
    } finally {
      setBusy(false);
    }
  };

  const handleRunCV = async (mediaId: string) => {
    setBusy(true);
    try {
      await api.runCVAnalysis(mediaId);
      await onReload("vision");
      setTab("vision");
    } catch (err) {
      onError(err instanceof Error ? err.message : "CV inference failed.");
    } finally {
      setBusy(false);
    }
  };

  const handleRunAssessment = async () => {
    setBusy(true);
    try {
      await api.startAssessment(
        incident.id,
        incident.analyses.map((a) => a.id)
      );
      await onReload("ai");
      setTab("ai");
    } catch (err) {
      onError(err instanceof Error ? err.message : "Assessment failed.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div>
      {/* Consistent Incident Header */}
      <div className="survey-panel" style={{ marginBottom: 14 }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: 12, flexWrap: "wrap" }}>
          <div>
            <button className="btn btn-secondary" style={{ height: 28, padding: "2px 10px", marginBottom: 8 }} onClick={onBack}>
              ← Incident Operations
            </button>
            <h2 className="page-title">{incident.title}</h2>
            <div className="mono" style={{ fontSize: 11, color: "var(--color-ink-secondary)" }}>
              ID: {incident.id} · Hazard: {incident.hazard_type} · Location: {incident.location.label || "Unspecified"} · Created:{" "}
              {incident.created_at.slice(0, 19).replace("T", " ")} UTC · Updated:{" "}
              {incident.updated_at.slice(0, 19).replace("T", " ")} UTC
            </div>
          </div>
          <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
            <ProvenanceBadge value={incident.location.verification_status} />
            <ProvenanceBadge value={incident.status} />
            <button className="btn btn-primary" disabled={busy} onClick={handleRunAssessment}>
              Run 8-Agent Assessment
            </button>
          </div>
        </div>
      </div>

      {/* 3-Column Split Investigation Layout */}
      <div className="workspace-3col">
        {/* Left Column: Context & Evidence Inventory */}
        <aside className="survey-panel" style={{ display: "flex", flexDirection: "column", gap: 14 }}>
          <div>
            <h3 className="section-title">Incident Context</h3>
            <p style={{ margin: 0, fontSize: 12.5, color: "var(--color-ink-secondary)" }}>
              {incident.description || "No incident narrative recorded."}
            </p>
          </div>

          <div>
            <h4 className="section-title">Evidence Inventory</h4>
            <div className="mono" style={{ fontSize: 11.5, display: "flex", flexDirection: "column", gap: 4 }}>
              <div>Media items: {incident.media.length}</div>
              <div>CV analyses: {incident.analyses.length}</div>
              <div>AI assessments: {incident.assessments.length}</div>
              <div>Briefing reports: {incident.reports.length}</div>
            </div>
          </div>

          <div>
            <h4 className="section-title">Upload Imagery</h4>
            <input
              type="file"
              accept="image/png,image/jpeg,image/tiff"
              disabled={busy}
              onChange={handleUploadMedia}
              style={{ width: "100%", fontSize: 11.5 }}
            />
          </div>
        </aside>

        {/* Centre Column: Active Analytical Surface */}
        <section style={{ minWidth: 0 }}>
          <div className="tab-bar" role="tablist">
            {(
              [
                ["overview", "Overview"],
                ["imagery", `Imagery (${incident.media.length})`],
                ["vision", `Vision (${incident.analyses.length})`],
                ["geospatial", "Geospatial"],
                ["ai", `AI Assessment (${incident.assessments.length})`],
                ["impact", "Impact"],
                ["timeline", `Timeline (${incident.audit_events.length})`],
                ["reports", `Reports (${incident.reports.length})`],
              ] as const
            ).map(([k, label]) => (
              <button
                key={k}
                role="tab"
                aria-selected={tab === k}
                className={`tab-btn ${tab === k ? "active" : ""}`}
                onClick={() => setTab(k)}
              >
                {label}
              </button>
            ))}
          </div>

          {tab === "overview" && (
            <div className="survey-panel">
              <h3 className="section-title">Investigation Summary</h3>
              <p style={{ fontSize: 13, color: "var(--color-ink-secondary)" }}>
                Select a media tile to run PyTorch U-Net flood segmentation, inspect geospatial layers, or execute the 8-agent workflow.
              </p>
              <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
                <button className="btn btn-secondary" onClick={() => setTab("imagery")}>Inspect Imagery</button>
                <button className="btn btn-secondary" onClick={() => setTab("geospatial")}>Open Geospatial View</button>
                <button className="btn btn-primary" disabled={busy} onClick={handleRunAssessment}>Start AI Assessment</button>
              </div>
            </div>
          )}

          {tab === "imagery" && (
            <div className="survey-panel">
              <h3 className="section-title">Source Imagery</h3>
              {incident.media.length === 0 ? (
                <p style={{ margin: 0, color: "var(--color-ink-secondary)" }}>No imagery uploaded yet.</p>
              ) : (
                <table className="survey-table">
                  <thead>
                    <tr>
                      <th>File</th>
                      <th>Dimensions</th>
                      <th>Size</th>
                      <th>Action</th>
                    </tr>
                  </thead>
                  <tbody>
                    {incident.media.map((m) => (
                      <tr key={m.id}>
                        <td>{m.original_filename}</td>
                        <td className="mono">{m.width} × {m.height}</td>
                        <td className="mono">{(m.file_size / 1024).toFixed(1)} KB</td>
                        <td>
                          <button className="btn btn-primary" style={{ height: 28 }} disabled={busy} onClick={() => handleRunCV(m.id)}>
                            Run U-Net
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </div>
          )}

          {tab === "vision" && (
            <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
              {incident.analyses.length === 0 ? (
                <div className="survey-panel">
                  <p style={{ margin: 0, color: "var(--color-ink-secondary)" }}>No CV analyses yet. Run U-Net from the Imagery tab.</p>
                </div>
              ) : (
                incident.analyses.map((a) => (
                  <CVOverlayViewer
                    key={a.id}
                    analysis={a}
                    media={incident.media.find((m) => m.id === a.media_id)}
                    onReview={async (id, status, notes) => {
                      await api.reviewCVAnalysis(id, status, notes);
                      await onReload("vision");
                    }}
                  />
                ))
              )}
            </div>
          )}

          {tab === "geospatial" && <IncidentMapPanel incident={incident} />}

          {tab === "ai" && (
            <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
              {incident.assessments.length === 0 ? (
                <div className="survey-panel">
                  <p style={{ margin: 0, color: "var(--color-ink-secondary)" }}>No AI assessment executed yet.</p>
                </div>
              ) : (
                incident.assessments.map((assess) => (
                  <AgentTraceInspector
                    key={assess.id}
                    assessment={assess}
                    onReview={async (id, decision, notes) => {
                      await api.reviewAssessment(id, decision, notes);
                      await onReload("ai");
                    }}
                    onCreateReport={async (assessmentId) => {
                      await api.createReport(incident.id, assessmentId);
                      await onReload("reports");
                      setTab("reports");
                    }}
                  />
                ))
              )}
            </div>
          )}

          {tab === "impact" && (
            <div className="survey-panel">
              <h3 className="section-title">Impact Assessment</h3>
              {!latestAssessment?.result?.impact_assessment ? (
                <p style={{ margin: 0, color: "var(--color-ink-secondary)" }}>
                  Run an AI Assessment to consolidate flood-extent observations and intersecting spatial layers.
                </p>
              ) : (
                <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
                  <div className="advisory-pill">
                    {latestAssessment.result.impact_assessment.non_inferred_metrics_notice}
                  </div>
                  <pre className="mono" style={{ fontSize: 11.5, background: "var(--color-recessed)", padding: 12, borderRadius: 6, overflowX: "auto" }}>
                    {JSON.stringify(latestAssessment.result.impact_assessment, null, 2)}
                  </pre>
                </div>
              )}
            </div>
          )}

          {tab === "timeline" && (
            <div className="survey-panel">
              <h3 className="section-title">Activity &amp; Audit Timeline</h3>
              <table className="survey-table">
                <thead>
                  <tr>
                    <th>Action</th>
                    <th>Entity</th>
                    <th>Timestamp (UTC)</th>
                  </tr>
                </thead>
                <tbody>
                  {incident.audit_events.map((ev) => (
                    <tr key={ev.id}>
                      <td className="mono">{ev.action}</td>
                      <td className="mono">{ev.entity_type}</td>
                      <td className="mono">{ev.created_at}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {tab === "reports" && (
            <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
              {incident.reports.length === 0 ? (
                <div className="survey-panel">
                  <p style={{ margin: 0, color: "var(--color-ink-secondary)" }}>No briefing reports generated yet.</p>
                </div>
              ) : (
                incident.reports.map((rep) => (
                  <div key={rep.id} className="survey-panel">
                    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 8, marginBottom: 10 }}>
                      <div>
                        <strong>Report v{rep.version}</strong>
                        <div className="mono" style={{ fontSize: 11, color: "var(--color-ink-secondary)" }}>{rep.id}</div>
                      </div>
                      <div style={{ display: "flex", gap: 6, flexWrap: "wrap", alignItems: "center" }}>
                        <ProvenanceBadge value={rep.status} />
                        <button
                          className="btn btn-primary"
                          style={{ height: 30 }}
                          onClick={async () => {
                            await api.approveReport(rep.id, "approved");
                            await onReload("reports");
                          }}
                        >
                          Approve
                        </button>
                        <a className="btn btn-secondary" style={{ height: 30 }} href={`${rep.download_url}?format=pdf`} download>
                          PDF
                        </a>
                        <a className="btn btn-secondary" style={{ height: 30 }} href={`${rep.download_url}?format=json`} download>
                          JSON
                        </a>
                        <a className="btn btn-secondary" style={{ height: 30 }} href={`${rep.download_url}?format=md`} download>
                          MD
                        </a>
                      </div>
                    </div>
                    <pre className="mono" style={{ background: "var(--color-recessed)", border: "1px solid var(--color-border)", padding: 12, borderRadius: 6, whiteSpace: "pre-wrap", fontSize: 11.5 }}>
                      {rep.content_markdown}
                    </pre>
                  </div>
                ))
              )}
            </div>
          )}
        </section>

        {/* Right Column: Model Metadata, Provenance & Human Review */}
        <aside className="survey-panel" style={{ display: "flex", flexDirection: "column", gap: 14 }}>
          <div>
            <h3 className="section-title">Model &amp; Confidence Inspector</h3>
            {!latestAnalysis ? (
              <p style={{ margin: 0, fontSize: 12, color: "var(--color-ink-secondary)" }}>
                No CV analysis run on this incident yet.
              </p>
            ) : (
              <div style={{ display: "flex", flexDirection: "column", gap: 6, fontSize: 12 }}>
                <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
                  <ProvenanceBadge value={latestAnalysis.prediction?.model?.maturity_state ?? "untrained"} />
                  <ProvenanceBadge value="needs_human_review" />
                </div>
                <div className="mono" style={{ fontSize: 11, color: "var(--color-ink-secondary)" }}>
                  <div>model: {latestAnalysis.prediction?.model?.name}</div>
                  <div>digest: {latestAnalysis.prediction?.model?.weights_digest}</div>
                  <div>device: {latestAnalysis.prediction?.runtime?.device ?? "cpu"}</div>
                </div>
              </div>
            )}
          </div>

          <div>
            <h4 className="section-title">Assessment Status</h4>
            {!latestAssessment ? (
              <p style={{ margin: 0, fontSize: 12, color: "var(--color-ink-secondary)" }}>Not assessed yet.</p>
            ) : (
              <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
                <ProvenanceBadge value={latestAssessment.human_review_status} />
                <ProvenanceBadge value={latestAssessment.status} />
              </div>
            )}
          </div>
        </aside>
      </div>
    </div>
  );
};

