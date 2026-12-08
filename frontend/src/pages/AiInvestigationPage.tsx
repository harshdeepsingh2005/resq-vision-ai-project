import React, { useEffect, useState } from "react";
import { AgentPipelineDiagram } from "../components/Charts";
import { ProvenanceBadge } from "../components/ProvenanceBadge";
import { EmptyState } from "../components/ui";
import { api, type Incident, type SatelliteScene, type SystemStatus } from "../services/api";

interface Props {
  status: SystemStatus | null;
  incidents: Incident[];
  scenes: SatelliteScene[];
  selectedIncidentId: string | null;
  selectedSceneId: string | null;
  onSelectIncident: (id: string) => void;
  onRefreshIncident: () => Promise<void>;
}

export const AiInvestigationPage: React.FC<Props> = ({
  status,
  incidents,
  scenes,
  selectedIncidentId,
  selectedSceneId,
  onSelectIncident,
  onRefreshIncident,
}) => {
  const [arm, setArm] = useState<"arm_a_llm" | "arm_b_llm_rag" | "arm_c_multi_agent">("arm_c_multi_agent");
  const [useRag, setUseRag] = useState(true);
  const [useGeo, setUseGeo] = useState(true);
  const [useVerifier, setUseVerifier] = useState(true);
  const [singleAgent, setSingleAgent] = useState(false);

  const [running, setRunning] = useState(false);
  const [runResult, setRunResult] = useState<Awaited<ReturnType<typeof api.runInvestigation>> | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const [ragQuery, setRagQuery] = useState("NDMA CWC flood warning evacuation Brahmaputra Assam");
  const [ragResults, setRagResults] = useState<Awaited<ReturnType<typeof api.searchGuidance>>["results"]>([]);
  const [sources, setSources] = useState<Awaited<ReturnType<typeof api.listGuidanceSources>>["items"]>([]);

  useEffect(() => {
    api.listGuidanceSources().then((r) => setSources(r.items)).catch(() => {});
    api.searchGuidance(ragQuery).then((r) => setRagResults(r.results)).catch(() => {});
  }, []);

  const handleRun = async () => {
    if (!selectedIncidentId) return;
    setErrorMsg(null);
    setRunning(true);
    try {
      const detail = await api.getIncident(selectedIncidentId);
      const analysisIds = detail.analyses.map((a) => a.id);
      const sceneIds = selectedSceneId ? [selectedSceneId] : scenes.filter((s) => s.id.toLowerCase().includes("india")).slice(0, 1).map((s) => s.id);
      const res = await api.runInvestigation({
        incident_id: selectedIncidentId,
        arm,
        analysis_ids: analysisIds,
        scene_ids: sceneIds,
        ablations: {
          use_rag: useRag,
          use_geospatial: useGeo,
          use_verifier: useVerifier,
          single_agent_mode: singleAgent,
        },
      });
      setRunResult(res);
      await onRefreshIncident();
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Investigation run failed");
    } finally {
      setRunning(false);
    }
  };

  const handleSearchRag = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!ragQuery.trim()) return;
    const res = await api.searchGuidance(ragQuery);
    setRagResults(res.results);
  };

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
      <div className="survey-panel" style={{ display: "flex", flexDirection: "column", gap: 10 }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 8 }}>
          <div>
            <h2 className="section-title" style={{ margin: 0 }}>AI Multi-Agent Investigation & Ablation Console</h2>
            <span className="mono" style={{ fontSize: 11, color: "var(--color-ink-secondary)" }}>
              Execute Arm A (Standalone), Arm B (+RAG), or Arm C (5-Agent Grounded Verifier) with real-time trace inspection
            </span>
          </div>
          <span className={`badge ${status?.ollama?.reachable ? "badge-verified" : "badge-uncertain"}`}>
            {status?.ollama?.reachable
              ? `Ollama Active: ${status.ollama.configured_chat_model}`
              : "Ollama Offline -> Deterministic Grounded Synthesizer"}
          </span>
        </div>

        <div style={{ display: "grid", gridTemplateColumns: "1.4fr 1fr auto", gap: 8, alignItems: "center" }}>
          <select className="input-field" value={selectedIncidentId ?? ""} onChange={(e) => onSelectIncident(e.target.value)}>
            <option value="">Select incident...</option>
            {incidents.map((inc) => (
              <option key={inc.id} value={inc.id}>{inc.title}</option>
            ))}
          </select>
          <select className="input-field mono" value={arm} onChange={(e) => setArm(e.target.value as typeof arm)}>
            <option value="arm_c_multi_agent">Arm C · 5-Agent Evidence-Grounded</option>
            <option value="arm_b_llm_rag">Arm B · LLM + Hybrid RAG</option>
            <option value="arm_a_llm">Arm A · Standalone Baseline</option>
          </select>
          <button type="button" className="btn btn-incident" disabled={!selectedIncidentId || running} onClick={handleRun}>
            {running ? "Running Pipeline..." : "Execute Investigation"}
          </button>
        </div>

        <div style={{ display: "flex", gap: 14, flexWrap: "wrap", fontSize: 12 }}>
          <label style={{ display: "inline-flex", gap: 5, alignItems: "center" }}>
            <input type="checkbox" checked={useRag} onChange={(e) => setUseRag(e.target.checked)} />
            RAG Corpus Retrieval
          </label>
          <label style={{ display: "inline-flex", gap: 5, alignItems: "center" }}>
            <input type="checkbox" checked={useGeo} onChange={(e) => setUseGeo(e.target.checked)} />
            India GIS & Spatial Context
          </label>
          <label style={{ display: "inline-flex", gap: 5, alignItems: "center" }}>
            <input type="checkbox" checked={useVerifier} onChange={(e) => setUseVerifier(e.target.checked)} />
            Claim & Conflict Verifier Stage
          </label>
          <label style={{ display: "inline-flex", gap: 5, alignItems: "center" }}>
            <input type="checkbox" checked={singleAgent} onChange={(e) => setSingleAgent(e.target.checked)} />
            Collapse to Single-Agent Mode
          </label>
        </div>
        {errorMsg && <div className="mono" style={{ color: "var(--badge-danger-text)", fontSize: 11 }}>{errorMsg}</div>}
      </div>

      <div className="split-pane" style={{ gridTemplateColumns: "minmax(0, 1.25fr) minmax(0, 1fr)", gap: 14, alignItems: "start" }}>
        <div className="survey-panel" style={{ display: "flex", flexDirection: "column", gap: 10 }}>
          <h3 className="section-title" style={{ margin: 0 }}>5-Agent Trace & Claim Epistemic Output</h3>
          {!runResult ? (
            <EmptyState
              title="No Investigation Executed in Session"
              description="Select an incident and experimental arm above to inspect node timings, evidence verification labels, and conflicts."
            />
          ) : (
            <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
              <div style={{ display: "flex", gap: 8, flexWrap: "wrap", alignItems: "center" }}>
                <span className="badge badge-model">{runResult.arm}</span>
                <ProvenanceBadge value={runResult.status} />
                <span className="mono" style={{ fontSize: 10.5, color: "var(--color-ink-muted)" }}>
                  assessment:{runResult.assessment_id.slice(0, 8)} · research_run:{runResult.research_run_id.slice(0, 8)}
                </span>
              </div>

              <AgentPipelineDiagram events={runResult.events} />

              <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
                {runResult.events.map((ev) => (
                  <div key={ev.id} style={{ padding: "8px 10px", border: "1px solid var(--color-border)", borderRadius: 6, background: "var(--color-surface-secondary)", fontSize: 11.5 }}>
                    <div style={{ display: "flex", justifyContent: "space-between" }}>
                      <strong className="mono">{ev.node_name}</strong>
                      <span className="mono" style={{ color: "var(--color-ink-muted)" }}>{ev.duration_ms} ms</span>
                    </div>
                    <pre className="mono" style={{ margin: "4px 0 0", fontSize: 10.5, whiteSpace: "pre-wrap", color: "var(--color-ink-secondary)" }}>
                      {JSON.stringify(ev.output_summary)}
                    </pre>
                  </div>
                ))}
              </div>

              {runResult.result?.assessment && (
                <div style={{ padding: 10, borderRadius: 6, border: "1px solid var(--color-border)", background: "var(--color-recessed)" }}>
                  <strong style={{ fontSize: 12 }}>Grounded Summary</strong>
                  <p style={{ margin: "4px 0 6px", fontSize: 12 }}>{runResult.result.assessment.summary}</p>
                  <div className="mono" style={{ fontSize: 10.5, color: "var(--color-ink-secondary)" }}>
                    Claims: {runResult.result.assessment.evidence_items.length} · Conflicts: {runResult.result.assessment.conflicts.length} · Uncertainties: {runResult.result.assessment.uncertainties.length}
                  </div>
                </div>
              )}
            </div>
          )}
        </div>

        <div className="survey-panel" style={{ display: "flex", flexDirection: "column", gap: 10 }}>
          <h3 className="section-title" style={{ margin: 0 }}>India Disaster Knowledge Base ({sources.length} Sources)</h3>
          <form onSubmit={handleSearchRag} style={{ display: "flex", gap: 6 }}>
            <input
              className="input-field"
              value={ragQuery}
              onChange={(e) => setRagQuery(e.target.value)}
              placeholder="Query NDMA, CWC, NRSC Flood Atlas, UNDRR..."
            />
            <button type="submit" className="btn btn-primary">Search</button>
          </form>

          <div style={{ display: "flex", flexDirection: "column", gap: 8, maxHeight: 390, overflowY: "auto" }}>
            {ragResults.map((chunk) => (
              <div key={chunk.chunk_id} style={{ padding: 8, borderRadius: 6, border: "1px solid var(--color-border)", background: "var(--color-surface-secondary)" }}>
                <div style={{ display: "flex", justifyContent: "space-between", gap: 6 }}>
                  <strong style={{ fontSize: 12 }}>{chunk.title}</strong>
                  <span className="mono" style={{ fontSize: 10.5, color: "var(--color-cyan-bright)" }}>
                    {chunk.score.toFixed(3)}
                  </span>
                </div>
                <div className="mono" style={{ fontSize: 10, color: "var(--color-ink-muted)", marginBottom: 4 }}>
                  {chunk.publisher} · {chunk.section} · {chunk.published_at}
                </div>
                <p style={{ margin: 0, fontSize: 11.5, color: "var(--color-ink-secondary)" }}>{chunk.text}</p>
              </div>
            ))}
          </div>

          <div style={{ borderTop: "1px solid var(--color-border)", paddingTop: 8 }}>
            <strong className="mono" style={{ fontSize: 10.5, color: "var(--color-ink-muted)" }}>INDEXED REGISTRY</strong>
            <div style={{ display: "flex", flexWrap: "wrap", gap: 4, marginTop: 4 }}>
              {sources.map((s) => (
                <span key={s.id} className="badge badge-neutral" title={`${s.publisher} (${s.region})`}>
                  {s.publisher} · {s.region}
                </span>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
