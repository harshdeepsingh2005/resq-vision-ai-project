import React, { useEffect, useState } from "react";
import { ProvenanceBadge } from "../components/ProvenanceBadge";
import { EmptyState } from "../components/ui";
import {
  api,
  type Incident,
  type IndiaMlEvaluation,
  type ResearchRunItem,
  type SatelliteScene,
} from "../services/api";

interface Props {
  incidents: Incident[];
  scenes: SatelliteScene[];
  selectedIncidentId: string | null;
  selectedSceneId: string | null;
}

const DEFAULT_RAG_QUERIES = [
  { query: "NDMA flood disaster preparedness rescue boats relief camps", expected_source_ids: ["SRC-NDMA-FLOOD-2019", "SRC-NDMA-FLOOD-CORE"] },
  { query: "Central Water Commission danger level HFL flood forecasting India", expected_source_ids: ["SRC-CWC-FORECAST-REF"] },
  { query: "NRSC Bhuvan Sentinel-1 Assam Bihar flood atlas satellite mapping", expected_source_ids: ["SRC-NRSC-ATLAS-2023"] },
];

export const ResearchLabPage: React.FC<Props> = ({
  incidents,
  scenes,
  selectedIncidentId,
  selectedSceneId,
}) => {
  const [runs, setRuns] = useState<ResearchRunItem[]>([]);
  const [indiaEval, setIndiaEval] = useState<IndiaMlEvaluation | null>(null);
  const [datasets, setDatasets] = useState<Awaited<ReturnType<typeof api.listDatasets>>["items"]>([]);
  const [verifyMap, setVerifyMap] = useState<Record<string, { valid: boolean; total_samples?: number; errors: string[] }>>({});
  const [ragMetrics, setRagMetrics] = useState<{ query_count: number; recall_at_1: number; recall_at_3: number; mrr: number } | null>(null);
  const [checkpointInfo, setCheckpointInfo] = useState<Awaited<ReturnType<typeof api.verifyCheckpoint>> | null>(null);
  const [benchSummary, setBenchSummary] = useState<Awaited<ReturnType<typeof api.getBenchmarkSummary>> | null>(null);
  const [busyArms, setBusyArms] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const loadAll = () => {
    api.listResearchRuns().then((r) => setRuns(r.items)).catch(() => {});
    api.getIndiaMlEvaluation().then(setIndiaEval).catch(() => {});
    api.listDatasets().then((r) => setDatasets(r.items)).catch(() => {});
    api.verifyCheckpoint().then(setCheckpointInfo).catch(() => {});
    api.getBenchmarkSummary().then(setBenchSummary).catch(() => {});
  };

  useEffect(() => {
    loadAll();
  }, []);

  const handleCompareArms = async () => {
    const targetId = selectedIncidentId ?? incidents[0]?.id;
    if (!targetId) {
      setErrorMsg("Create or select an incident first to execute Arm A vs B vs C comparison.");
      return;
    }
    setErrorMsg(null);
    setBusyArms(true);
    try {
      const detail = await api.getIncident(targetId);
      const sceneIds = selectedSceneId
        ? [selectedSceneId]
        : scenes.filter((s) => s.id.toLowerCase().includes("india")).slice(0, 1).map((s) => s.id);
      await api.compareArms({
        incident_id: targetId,
        analysis_ids: detail.analyses.map((a) => a.id),
        scene_ids: sceneIds,
      });
      loadAll();
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Comparison failed");
    } finally {
      setBusyArms(false);
    }
  };

  const handleVerifyDataset = async (id: string) => {
    const res = await api.verifyDataset(id);
    setVerifyMap((p) => ({ ...p, [id]: { valid: res.valid, total_samples: res.total_samples, errors: res.errors } }));
  };

  const handleRunRagEval = async () => {
    const res = await api.evaluateGuidance(DEFAULT_RAG_QUERIES, 5);
    setRagMetrics({ query_count: res.query_count, recall_at_1: res.recall_at_1, recall_at_3: res.recall_at_3, mrr: res.mrr });
  };

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
      {errorMsg && (
        <div className="survey-panel" style={{ borderColor: "var(--color-coral)", background: "var(--color-coral-tint)", padding: "8px 12px" }}>
          {errorMsg}
        </div>
      )}

      {/* Experimental Arms Comparison */}
      <div className="survey-panel" style={{ display: "flex", flexDirection: "column", gap: 10 }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 8 }}>
          <div>
            <h2 className="section-title" style={{ margin: 0 }}>Controlled Experiment Runner: Arm A vs Arm B vs Arm C</h2>
            <span className="mono" style={{ fontSize: 11, color: "var(--color-ink-secondary)" }}>
              Reproducible comparison of Standalone LLM vs LLM+RAG vs 5-Agent Evidence-Grounded System
            </span>
          </div>
          <div style={{ display: "flex", gap: 8 }}>
            <button type="button" className="btn btn-secondary" onClick={handleRunRagEval}>
              Evaluate RAG Retrieval
            </button>
            <button type="button" className="btn btn-incident" disabled={busyArms} onClick={handleCompareArms}>
              {busyArms ? "Running 3 Arms..." : "Run Arm A / B / C Comparison"}
            </button>
          </div>
        </div>

        {ragMetrics && (
          <div className="mono" style={{ fontSize: 11.5, padding: 8, borderRadius: 6, background: "var(--color-cyan-tint)", border: "1px solid var(--color-cyan)" }}>
            India Flood Corpus Retrieval ({ragMetrics.query_count} gold queries): Recall@1 = {(ragMetrics.recall_at_1 * 100).toFixed(1)}% · Recall@3 = {(ragMetrics.recall_at_3 * 100).toFixed(1)}% · MRR = {ragMetrics.mrr.toFixed(3)}
          </div>
        )}

        {runs.length === 0 ? (
          <EmptyState
            title="No Interactive Runs Recorded"
            description="Click 'Run Arm A / B / C Comparison' above to benchmark Standalone, RAG, and Verified Multi-Agent pipelines on the active incident."
          />
        ) : (
          <div style={{ overflowX: "auto" }}>
            <table className="survey-table">
              <thead>
                <tr>
                  <th>Benchmark</th>
                  <th>Arm</th>
                  <th>Model</th>
                  <th>Claims</th>
                  <th>Verified</th>
                  <th>Unverified/Unknown</th>
                  <th>Latency</th>
                  <th>Created</th>
                </tr>
              </thead>
              <tbody>
                {runs.slice(0, 20).map((r) => (
                  <tr key={r.id}>
                    <td className="mono">{r.benchmark_name}</td>
                    <td><span className="badge badge-model">{r.arm_name}</span></td>
                    <td className="mono">{r.model_name}</td>
                    <td className="mono">{r.claims_count}</td>
                    <td className="mono">{r.metrics?.verified_claims ?? "--"}</td>
                    <td className="mono">{r.metrics?.unverified_or_unknown ?? "--"}</td>
                    <td className="mono">{r.latency_ms} ms</td>
                    <td className="mono">{r.created_at.slice(0, 19)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Persisted 10-Case India Benchmark & Ablation Table */}
      {benchSummary?.available && benchSummary.arm_and_ablation_summary && (
        <div className="survey-panel" style={{ display: "flex", flexDirection: "column", gap: 8 }}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 6 }}>
            <h3 className="section-title" style={{ margin: 0 }}>
              Persisted Benchmark Suite (10 Indian Flood Cases · Seed {String(benchSummary.experiment_metadata?.random_seed ?? 42)})
            </h3>
            <span className="mono" style={{ fontSize: 10.5, color: "var(--color-ink-muted)" }}>
              {String(benchSummary.experiment_metadata?.workflow_version ?? "")} · git:{String(benchSummary.experiment_metadata?.git_sha ?? "")}
            </span>
          </div>
          <div style={{ overflowX: "auto" }}>
            <table className="survey-table">
              <thead>
                <tr>
                  <th>Configuration</th>
                  <th>Cases</th>
                  <th>Avg Claims</th>
                  <th>Verified Rate</th>
                  <th>Spatial Consistency</th>
                  <th>Conflict Prec / Rec</th>
                  <th>Avg Latency</th>
                </tr>
              </thead>
              <tbody>
                {benchSummary.arm_and_ablation_summary.map((row) => (
                  <tr key={row.config_id}>
                    <td className="mono">{row.config_id}</td>
                    <td className="mono">{row.cases_evaluated}</td>
                    <td className="mono">{row.avg_claims_per_case}</td>
                    <td className="mono">{row.verified_claim_rate.toFixed(3)}</td>
                    <td className="mono">{row.spatial_consistency_rate.toFixed(3)}</td>
                    <td className="mono">{row.contradiction_precision.toFixed(2)} / {row.contradiction_recall.toFixed(2)}</td>
                    <td className="mono">{row.avg_latency_ms} ms</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Assam India SAR U-Net Evaluation & Dataset Audit */}
      <div className="split-pane" style={{ gridTemplateColumns: "1fr 1fr", gap: 14, alignItems: "start" }}>
        <div className="survey-panel" style={{ display: "flex", flexDirection: "column", gap: 10 }}>
          <h3 className="section-title" style={{ margin: 0 }}>Assam India Sentinel-1 U-Net Evaluation</h3>
          {checkpointInfo && (
            <div className="mono" style={{ fontSize: 11, color: "var(--color-ink-secondary)" }}>
              Checkpoint: {checkpointInfo.valid ? "VALID" : "INVALID"} · sha256:{checkpointInfo.weights_digest} · State: {checkpointInfo.maturity_state}
            </div>
          )}
          {!indiaEval?.available ? (
            <EmptyState title="India Evaluation Missing" description="Run ml/src/evaluation/evaluate_india.py to populate ml/reports/india_assam_evaluation.json." />
          ) : (
            <table className="survey-table">
              <thead>
                <tr>
                  <th>Assam Subset</th>
                  <th>Chips</th>
                  <th>Mean IoU</th>
                  <th>Flood IoU</th>
                  <th>Flood Dice</th>
                  <th>Prec / Rec</th>
                </tr>
              </thead>
              <tbody>
                {[
                  { label: "All Assam S1Hand", data: indiaEval.india_all_68_chips },
                  { label: "Unseen Assam Holdout", data: indiaEval.india_unseen_28_chips },
                ].map((row) => {
                  const d = (row.data || {}) as Record<string, number>;
                  return (
                    <tr key={row.label}>
                      <td>{row.label}</td>
                      <td className="mono">{d.sample_count ?? "--"}</td>
                      <td className="mono">{d.mean_iou?.toFixed(4) ?? "--"}</td>
                      <td className="mono">{d.class_1_iou?.toFixed(4) ?? "--"}</td>
                      <td className="mono" style={{ fontWeight: 700, color: "var(--badge-verified-text)" }}>{d.class_1_dice?.toFixed(4) ?? "--"}</td>
                      <td className="mono">{d.class_1_precision?.toFixed(3)} / {d.class_1_recall?.toFixed(3)}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          )}
          {indiaEval?.disclosure && (
            <p style={{ margin: 0, fontSize: 11.5, color: "var(--color-ink-secondary)" }}>{indiaEval.disclosure}</p>
          )}
        </div>

        <div className="survey-panel" style={{ display: "flex", flexDirection: "column", gap: 10 }}>
          <h3 className="section-title" style={{ margin: 0 }}>Dataset Manifest & Leakage Registry ({datasets.length})</h3>
          <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
            {datasets.map((ds) => {
              const v = verifyMap[ds.id];
              return (
                <div key={ds.id} style={{ padding: 8, borderRadius: 6, border: "1px solid var(--color-border)", background: "var(--color-surface-secondary)", fontSize: 11.5 }}>
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 6 }}>
                    <strong>{ds.name} ({ds.version})</strong>
                    <div style={{ display: "flex", gap: 6, alignItems: "center" }}>
                      <ProvenanceBadge value={ds.status} />
                      <button type="button" className="btn btn-secondary" style={{ height: 24, fontSize: 10.5 }} onClick={() => handleVerifyDataset(ds.id)}>
                        Verify Manifest
                      </button>
                    </div>
                  </div>
                  <div className="mono" style={{ fontSize: 10.5, color: "var(--color-ink-muted)", marginTop: 2 }}>
                    {ds.modality} · {ds.licence}
                  </div>
                  {v && (
                    <div className="mono" style={{ fontSize: 10.5, marginTop: 4, color: v.valid ? "var(--badge-verified-text)" : "var(--badge-danger-text)" }}>
                      Check: {v.valid ? `PASSED (${v.total_samples} samples)` : `FLAGGED: ${v.errors.join("; ")}`}
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        </div>
      </div>
    </div>
  );
};
