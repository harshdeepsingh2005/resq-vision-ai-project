import React, { useMemo, useState } from "react";
import type { ClaimItem } from "../services/api";
import { EmptyState } from "./ui";

const STATUS_ORDER: ClaimItem["verification_status"][] = [
  "CONFLICTING",
  "VERIFIED",
  "INFERRED",
  "UNVERIFIED",
  "UNKNOWN",
];

interface Props {
  claims: ClaimItem[];
  onReviewClaim: (
    claimId: string,
    decision: "approved" | "edited" | "rejected",
    notes: string,
    editedText?: string
  ) => Promise<void>;
  busyClaimId?: string | null;
}

export const ClaimVerificationPanel: React.FC<Props> = ({ claims, onReviewClaim, busyClaimId }) => {
  const [statusFilter, setStatusFilter] = useState<string>("ALL");
  const [editingId, setEditingId] = useState<string | null>(null);
  const [draftText, setDraftText] = useState<string>("");
  const [notesById, setNotesById] = useState<Record<string, string>>({});

  const counts = useMemo(() => {
    const out: Record<string, number> = { VERIFIED: 0, INFERRED: 0, CONFLICTING: 0, UNVERIFIED: 0, UNKNOWN: 0 };
    for (const c of claims) out[c.verification_status] = (out[c.verification_status] || 0) + 1;
    return out;
  }, [claims]);

  const orderedClaims = useMemo(() => {
    const filtered = statusFilter === "ALL" ? claims : claims.filter((c) => c.verification_status === statusFilter);
    return [...filtered].sort(
      (a, b) => STATUS_ORDER.indexOf(a.verification_status) - STATUS_ORDER.indexOf(b.verification_status)
    );
  }, [claims, statusFilter]);

  if (claims.length === 0) {
    return (
      <EmptyState
        title="No Verifiable Claims Yet"
        description="Run the 5-agent Evidence-Grounded Assessment on this incident to decompose evidence, detect conflicts, and inspect claim citations."
      />
    );
  }

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
      <div style={{ display: "flex", flexWrap: "wrap", gap: 6 }}>
        <button
          type="button"
          className={`btn ${statusFilter === "ALL" ? "btn-primary" : "btn-secondary"}`}
          style={{ height: 26, fontSize: 11 }}
          onClick={() => setStatusFilter("ALL")}
        >
          All ({claims.length})
        </button>
        {STATUS_ORDER.map((status) => (
          <button
            key={status}
            type="button"
            className={`badge epistemic-badge-${status}`}
            style={{
              cursor: "pointer",
              opacity: statusFilter === "ALL" || statusFilter === status ? 1 : 0.45,
              borderStyle: statusFilter === status ? "solid" : "dashed",
            }}
            onClick={() => setStatusFilter((prev) => (prev === status ? "ALL" : status))}
          >
            {status}: {counts[status] || 0}
          </button>
        ))}
      </div>

      <div style={{ display: "flex", flexDirection: "column", gap: 8, maxHeight: 540, overflowY: "auto", paddingRight: 2 }}>
        {orderedClaims.map((claim) => {
          const isEditing = editingId === claim.id;
          const isBusy = busyClaimId === claim.id;
          const noteVal = notesById[claim.id] ?? claim.reviewer_notes ?? "";

          return (
            <div
              key={claim.id}
              style={{
                border: "1px solid var(--color-border)",
                borderRadius: 6,
                padding: 10,
                background: "var(--color-surface-secondary)",
                display: "flex",
                flexDirection: "column",
                gap: 6,
              }}
            >
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 6, flexWrap: "wrap" }}>
                <div style={{ display: "flex", alignItems: "center", gap: 6, flexWrap: "wrap" }}>
                  <span className={`badge epistemic-badge-${claim.verification_status}`}>{claim.verification_status}</span>
                  <span className="mono" style={{ fontSize: 10.5, color: "var(--color-ink-muted)" }}>
                    {claim.claim_id} · {claim.claim_category}
                  </span>
                </div>
                <span className="badge badge-neutral">{claim.reviewer_decision}</span>
              </div>

              {!isEditing ? (
                <p style={{ margin: 0, fontSize: 12.5, color: "var(--color-ink-primary)", lineHeight: 1.45 }}>
                  {claim.claim_text}
                </p>
              ) : (
                <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
                  <textarea
                    className="input-field"
                    rows={3}
                    value={draftText}
                    onChange={(e) => setDraftText(e.target.value)}
                  />
                  <div style={{ display: "flex", gap: 6 }}>
                    <button
                      type="button"
                      className="btn btn-primary"
                      style={{ height: 26, fontSize: 11 }}
                      disabled={isBusy || !draftText.trim()}
                      onClick={async () => {
                        await onReviewClaim(claim.id, "edited", noteVal, draftText.trim());
                        setEditingId(null);
                      }}
                    >
                      Save Edited Claim
                    </button>
                    <button
                      type="button"
                      className="btn btn-secondary"
                      style={{ height: 26, fontSize: 11 }}
                      onClick={() => setEditingId(null)}
                    >
                      Cancel
                    </button>
                  </div>
                </div>
              )}

              <div className="mono" style={{ fontSize: 10.5, color: "var(--color-ink-secondary)", display: "flex", flexDirection: "column", gap: 2 }}>
                {claim.source_references.length > 0 && (
                  <span>Sources: {claim.source_references.join(" | ")}</span>
                )}
                {claim.geographic_reference && <span>Geo: {claim.geographic_reference}</span>}
                {claim.source_timestamps.length > 0 && (
                  <span>Timestamps: {claim.source_timestamps.join(", ")}</span>
                )}
              </div>

              {claim.uncertainty_note && (
                <div
                  style={{
                    fontSize: 11,
                    color: "var(--badge-uncertain-text)",
                    background: "var(--color-amber-tint)",
                    border: "1px solid rgba(245, 158, 11, 0.3)",
                    borderRadius: 4,
                    padding: "4px 8px",
                  }}
                >
                  {claim.uncertainty_note}
                </div>
              )}

              <div style={{ display: "flex", gap: 6, alignItems: "center", marginTop: 2 }}>
                <input
                  className="input-field"
                  style={{ height: 26, fontSize: 11, flex: 1 }}
                  placeholder="Reviewer note..."
                  value={noteVal}
                  onChange={(e) => setNotesById((p) => ({ ...p, [claim.id]: e.target.value }))}
                />
                <button
                  type="button"
                  className="btn btn-secondary"
                  style={{ height: 26, fontSize: 11, borderColor: "var(--color-verified)", color: "var(--badge-verified-text)" }}
                  disabled={isBusy}
                  onClick={() => onReviewClaim(claim.id, "approved", noteVal)}
                >
                  Approve
                </button>
                <button
                  type="button"
                  className="btn btn-secondary"
                  style={{ height: 26, fontSize: 11 }}
                  disabled={isBusy}
                  onClick={() => {
                    setEditingId(claim.id);
                    setDraftText(claim.claim_text);
                  }}
                >
                  Edit
                </button>
                <button
                  type="button"
                  className="btn btn-secondary"
                  style={{ height: 26, fontSize: 11, borderColor: "var(--color-coral)", color: "var(--badge-danger-text)" }}
                  disabled={isBusy}
                  onClick={() => onReviewClaim(claim.id, "rejected", noteVal)}
                >
                  Reject
                </button>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
};
