import React, { useState } from "react";
import type { AssessmentItem } from "../services/api";
import { AgentPipelineDiagram } from "./Charts";
import { ProvenanceBadge } from "./ProvenanceBadge";

interface Props {
  assessment: AssessmentItem;
  onReview: (assessmentId: string, decision: "approved" | "rejected", notes: string) => Promise<void>;
  onCreateReport: (assessmentId: string) => Promise<void>;
}

export const AgentTraceInspector: React.FC<Props> = ({ assessment, onReview, onCreateReport }) => {
  const [expandedNode, setExpandedNode] = useState<string | null>(null);
  const [reviewNotes, setReviewNotes] = useState<string>(assessment.review_notes || "");
  const [busy, setBusy] = useState(false);

  const res = assessment.result;
  const assess = res?.assessment;
  const guidance = res?.retrieved_guidance ?? [];
  const plan = res?.response_plan;

  const handleDecision = async (decision: "approved" | "rejected") => {
    setBusy(true);
    try {
      await onReview(assessment.id, decision, reviewNotes);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
      <div className="survey-panel">
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 8 }}>
          <div>
            <h3 className="section-title" style={{ marginBottom: 2 }}>
              LangGraph Execution Trace
            </h3>
            <span className="mono" style={{ fontSize: 11, color: "var(--color-ink-secondary)" }}>
              assessment:{assessment.id.slice(0, 8)} · workflow v{assessment.workflow_version} ·{" "}
              {res?.runtime_info?.ollama_used ? "local_ollama" : "deterministic_offline_synthesizer"}
            </span>
          </div>
          <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
            <ProvenanceBadge value={assessment.human_review_status} />
            <ProvenanceBadge value={assessment.status} />
          </div>
        </div>

        <div style={{ marginTop: 12, marginBottom: 12 }}>
          <AgentPipelineDiagram events={assessment.events} />
        </div>

        <div style={{ display: "flex", flexDirection: "column", gap: 6, marginTop: 12 }}>
          {assessment.events.map((ev) => {
            const isOpen = expandedNode === ev.id;
            return (
              <div
                key={ev.id}
                style={{
                  border: "1px solid var(--color-border)",
                  borderRadius: 8,
                  background: "var(--color-elevated)",
                }}
              >
                <button
                  type="button"
                  onClick={() => setExpandedNode(isOpen ? null : ev.id)}
                  style={{
                    width: "100%",
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "space-between",
                    padding: "10px 14px",
                    background: "transparent",
                    border: "none",
                    cursor: "pointer",
                    textAlign: "left",
                  }}
                >
                  <span style={{ display: "flex", alignItems: "center", gap: 10 }}>
                    <ProvenanceBadge value={ev.event_type} />
                    <strong style={{ fontSize: 13 }}>{ev.node_name}</strong>
                  </span>
                  <span className="mono" style={{ fontSize: 11, color: "var(--color-ink-muted)" }}>
                    {ev.source_ids.length} ref(s) · {ev.duration_ms} ms
                  </span>
                </button>
                {isOpen && (
                  <div
                    className="mono"
                    style={{
                      padding: "10px 14px",
                      borderTop: "1px solid var(--color-border)",
                      background: "var(--color-recessed)",
                      color: "var(--color-cyan-bright)",
                      fontSize: 11,
                      whiteSpace: "pre-wrap",
                    }}
                  >
                    {JSON.stringify({ input: ev.input_summary, output: ev.output_summary, sources: ev.source_ids }, null, 2)}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </div>

      {assess && (
        <div className="survey-panel">
          <h3 className="section-title">Grounded Evidence Summary</h3>
          <p style={{ maxWidth: "72ch", marginTop: 0 }}>{assess.summary}</p>

          <table className="survey-table">
            <thead>
              <tr>
                <th>Provenance</th>
                <th>Claim</th>
                <th>Reference</th>
              </tr>
            </thead>
            <tbody>
              {assess.evidence_items.map((item, idx) => (
                <tr key={idx}>
                  <td>
                    <ProvenanceBadge value={item.provenance} />
                  </td>
                  <td>
                    <div>{item.claim}</div>
                    <div style={{ fontSize: 12, color: "var(--color-ink-secondary)" }}>{item.confidence_note}</div>
                  </td>
                  <td className="mono" style={{ fontSize: 11 }}>{item.evidence_id}</td>
                </tr>
              ))}
            </tbody>
          </table>

          {(assess.missing_information.length > 0 || assess.conflicts.length > 0) && (
            <div style={{ marginTop: 14, padding: 12, background: "var(--color-amber-tint)", border: "1px solid rgba(245, 158, 11, 0.4)", borderRadius: 8, color: "#FCD34D" }}>
              <strong style={{ fontSize: 12 }}>
                Missing Information &amp; Conflicts
              </strong>
              <ul style={{ margin: "6px 0 0", paddingLeft: 18, fontSize: 13 }}>
                {assess.conflicts.map((c, i) => (
                  <li key={`c-${i}`}>[Conflict] {c}</li>
                ))}
                {assess.missing_information.map((m, i) => (
                  <li key={`m-${i}`}>[Missing] {m}</li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}

      <div className="survey-panel">
        <h3 className="section-title">Retrieved Guidance Citations</h3>
        {guidance.length === 0 ? (
          <p style={{ color: "var(--color-ink-secondary)", margin: 0 }}>
            No matching active guidance passages retrieved.
          </p>
        ) : (
          <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
            {guidance.map((g) => (
              <div
                key={g.chunk_id}
                style={{
                  padding: 12,
                  border: "1px solid var(--color-border)",
                  borderRadius: 8,
                  background: "var(--color-elevated)",
                }}
              >
                <div style={{ display: "flex", justifyContent: "space-between", gap: 8, marginBottom: 4 }}>
                  <strong style={{ fontSize: 13 }}>{g.title} — {g.section}</strong>
                  <span className="mono" style={{ fontSize: 11, color: "var(--color-ink-secondary)" }}>
                    {g.source_id} · score {g.score}
                  </span>
                </div>
                <p style={{ margin: "4px 0 0", fontSize: 13, maxWidth: "72ch" }}>{g.text}</p>
              </div>
            ))}
          </div>
        )}
      </div>

      {plan && (
        <div className="survey-panel">
          <h3 className="section-title">Draft Response Options (Human Approval Required)</h3>
          {plan.options.map((opt, idx) => (
            <div key={idx} style={{ border: "1px solid var(--color-border)", borderRadius: 8, padding: 14, marginBottom: 12, background: "var(--color-recessed)" }}>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                <strong>{opt.title}</strong>
                <ProvenanceBadge value={`priority: ${opt.priority}`} />
              </div>
              <p style={{ margin: "6px 0", fontSize: 13 }}>{opt.purpose}</p>
              <div style={{ fontSize: 12, color: "var(--color-ink-secondary)" }}>
                <strong>Assumptions:</strong> {opt.assumptions.join(" ")}
              </div>
              <div style={{ fontSize: 12, color: "#FCD34D", marginTop: 4 }}>
                <strong>Risks &amp; Limitations:</strong> {opt.risks_and_limitations.join(" ")}
              </div>
            </div>
          ))}

          <div className="field-group">
            <label className="field-label" htmlFor={`assess-notes-${assessment.id}`}>
              Human Reviewer Decision Notes
            </label>
            <textarea
              id={`assess-notes-${assessment.id}`}
              className="textarea"
              value={reviewNotes}
              onChange={(e) => setReviewNotes(e.target.value)}
              placeholder="Document edits, verification checks, or approval rationale..."
            />
          </div>

          <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
            <button className="btn btn-primary" disabled={busy} onClick={() => handleDecision("approved")}>
              Approve Assessment
            </button>
            <button className="btn btn-danger" disabled={busy} onClick={() => handleDecision("rejected")}>
              Reject Draft
            </button>
            <button className="btn btn-secondary" disabled={busy} onClick={() => onCreateReport(assessment.id)}>
              Generate Report Draft
            </button>
          </div>
        </div>
      )}
    </div>
  );
};

