import React, { useEffect, useState } from "react";
import { ProvenanceBadge } from "../components/ProvenanceBadge";
import { EmptyState, KeyValueRow } from "../components/ui";
import { api, type IncidentDetail, type SystemStatus } from "../services/api";

interface Props {
  status: SystemStatus | null;
  incidentDetail: IncidentDetail | null;
  onRefreshIncident: () => Promise<void>;
}

export const ReportsAuditPage: React.FC<Props> = ({ status, incidentDetail, onRefreshIncident }) => {
  const [auditItems, setAuditItems] = useState<Array<{ id: string; action: string; entity_type: string; entity_id: string; incident_id: string | null; created_at: string }>>([]);

  useEffect(() => {
    api.systemAudit().then((r) => setAuditItems(r.items)).catch(() => {});
  }, [incidentDetail?.reports?.length]);

  const reports = incidentDetail?.reports ?? [];

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
      <div className="split-pane" style={{ gridTemplateColumns: "1.4fr 1fr", gap: 14, alignItems: "start" }}>
        <div className="survey-panel" style={{ display: "flex", flexDirection: "column", gap: 10 }}>
          <h2 className="section-title" style={{ margin: 0 }}>Epistemic Incident Reports ({reports.length})</h2>
          {reports.length === 0 ? (
            <EmptyState
              title="No Generated Reports for Selected Incident"
              description="Open Incident Intelligence -> Review & Report tab and click 'Generate Epistemic Report' after reviewing claims."
            />
          ) : (
            <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
              {reports.map((rep) => (
                <div key={rep.id} style={{ padding: 10, borderRadius: 6, border: "1px solid var(--color-border)", background: "var(--color-surface-secondary)", display: "flex", flexDirection: "column", gap: 8 }}>
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 6 }}>
                    <div>
                      <strong className="mono">Report v{rep.version}</strong>
                      <span className="mono" style={{ fontSize: 10.5, color: "var(--color-ink-muted)", marginLeft: 8 }}>
                        {rep.created_at.slice(0, 19)}
                      </span>
                    </div>
                    <ProvenanceBadge value={rep.status} />
                  </div>

                  <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
                    <a className="btn btn-secondary" style={{ height: 26, fontSize: 11, textDecoration: "none", display: "inline-flex", alignItems: "center" }} href={rep.download_url} target="_blank" rel="noreferrer">
                      Markdown ↓
                    </a>
                    <a className="btn btn-secondary" style={{ height: 26, fontSize: 11, textDecoration: "none", display: "inline-flex", alignItems: "center" }} href={`/api/v1/reports/${encodeURIComponent(rep.id)}/export?format=pdf`} target="_blank" rel="noreferrer">
                      PDF ↓
                    </a>
                    <a className="btn btn-secondary" style={{ height: 26, fontSize: 11, textDecoration: "none", display: "inline-flex", alignItems: "center" }} href={`/api/v1/reports/${encodeURIComponent(rep.id)}/export?format=json`} target="_blank" rel="noreferrer">
                      JSON ↓
                    </a>
                    {rep.status !== "approved" && (
                      <button
                        type="button"
                        className="btn btn-primary"
                        style={{ height: 26, fontSize: 11 }}
                        onClick={async () => {
                          await api.approveReport(rep.id, "approved");
                          await onRefreshIncident();
                        }}
                      >
                        Approve for Release
                      </button>
                    )}
                  </div>

                  <pre className="mono" style={{ margin: 0, maxHeight: 240, overflowY: "auto", fontSize: 11, whiteSpace: "pre-wrap", padding: 8, background: "var(--color-recessed)", borderRadius: 4, border: "1px solid var(--color-border)" }}>
                    {rep.content_markdown}
                  </pre>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="survey-panel" style={{ display: "flex", flexDirection: "column", gap: 8 }}>
          <h3 className="section-title" style={{ margin: 0 }}>Runtime & Compliance Diagnostics</h3>
          <KeyValueRow label="Database Engine" value={status?.database ?? "unknown"} />
          <KeyValueRow label="Offline Mode" value={String(status?.offline_mode ?? true)} />
          <KeyValueRow label="Hardware" value={`${status?.hardware?.machine ?? "--"} · ${status?.hardware?.cpu_count ?? "--"} CPU`} />
          <KeyValueRow label="Disk Free" value={`${status?.hardware?.disk_free_gb ?? "--"} GB`} />
          <KeyValueRow label="Ollama Chat Model" value={status?.ollama?.configured_chat_model ?? "--"} />
          <KeyValueRow label="Ollama Embed Model" value={status?.ollama?.configured_embed_model ?? "--"} />
          <KeyValueRow label="Ollama Reachable" value={String(status?.ollama?.reachable ?? false)} />
          <KeyValueRow label="U-Net Weights Digest" value={status?.cv_model?.weights_digest ?? "--"} />
        </div>
      </div>

      <div className="survey-panel" style={{ display: "flex", flexDirection: "column", gap: 8 }}>
        <h3 className="section-title" style={{ margin: 0 }}>System Provenance Audit Log ({auditItems.length})</h3>
        <div style={{ maxHeight: 280, overflowY: "auto" }}>
          <table className="survey-table">
            <thead>
              <tr>
                <th>Timestamp</th>
                <th>Action</th>
                <th>Entity</th>
                <th>Entity ID</th>
                <th>Incident</th>
              </tr>
            </thead>
            <tbody>
              {auditItems.slice(0, 40).map((a) => (
                <tr key={a.id}>
                  <td className="mono">{a.created_at.slice(0, 19)}</td>
                  <td><span className="badge badge-neutral">{a.action}</span></td>
                  <td className="mono">{a.entity_type}</td>
                  <td className="mono">{a.entity_id.slice(0, 12)}</td>
                  <td className="mono">{a.incident_id ? a.incident_id.slice(0, 8) : "--"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
