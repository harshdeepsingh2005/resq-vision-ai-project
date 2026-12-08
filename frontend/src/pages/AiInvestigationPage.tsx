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

interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  text: string;
  modelUsed?: string;
  citations?: Array<{
    source_id: string;
    title: string;
    publisher: string;
    section: string;
    score: number;
  }>;
}

const STARTER_PROMPTS = [
  "Hi, what can you help me with?",
  "Where are floods or disasters tracked across India right now?",
  "What are the current flood predictions and U-Net accuracy?",
  "What should residents do when a river crosses the CWC danger level?",
];

export const AiInvestigationPage: React.FC<Props> = ({
  status,
  incidents,
  scenes,
  selectedIncidentId,
  selectedSceneId,
  onSelectIncident,
  onRefreshIncident,
}) => {
  const [messages, setMessages] = useState<ChatMessage[]>([
    {
      id: "welcome",
      role: "assistant",
      text: "Hi, I'm ResQ AI. Ask me anything about Indian flood safety, evacuation steps, river danger levels, or the flood incident you have selected. Every answer is grounded in official NDMA, CWC, and NRSC documents.",
    },
  ]);
  const [chatInput, setChatInput] = useState("");
  const [asking, setAsking] = useState(false);
  const [includeIncidentContext, setIncludeIncidentContext] = useState(true);

  const [showAdvanced, setShowAdvanced] = useState(false);
  const [arm, setArm] = useState<"arm_a_llm" | "arm_b_llm_rag" | "arm_c_multi_agent">("arm_c_multi_agent");
  const [useRag, setUseRag] = useState(true);
  const [useGeo, setUseGeo] = useState(true);
  const [useVerifier, setUseVerifier] = useState(true);
  const [singleAgent, setSingleAgent] = useState(false);

  const [running, setRunning] = useState(false);
  const [runResult, setRunResult] = useState<Awaited<ReturnType<typeof api.runInvestigation>> | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [sources, setSources] = useState<Awaited<ReturnType<typeof api.listGuidanceSources>>["items"]>([]);

  useEffect(() => {
    api.listGuidanceSources().then((r) => setSources(r.items)).catch(() => {});
  }, []);

  const sendQuestion = async (questionText: string) => {
    const trimmed = questionText.trim();
    if (!trimmed || asking) return;

    const lower = trimmed.toLowerCase();
    const wantsAgentRun =
      selectedIncidentId &&
      (lower.includes("run agent") || lower.includes("analyze this") || lower.includes("assess this") || lower.includes("verify this incident"));

    if (wantsAgentRun) {
      setMessages((prev) => [...prev, { id: `u-${Date.now()}`, role: "user", text: trimmed }]);
      setChatInput("");
      await handleRun(true);
      return;
    }

    const userMsg: ChatMessage = { id: `u-${Date.now()}`, role: "user", text: trimmed };
    setMessages((prev) => [...prev, userMsg]);
    setChatInput("");
    setAsking(true);
    setErrorMsg(null);

    try {
      const res = await api.askKnowledge({
        query: trimmed,
        incident_id: includeIncidentContext ? selectedIncidentId : null,
        top_k: 4,
        history: messages.slice(-4).map((m) => ({ role: m.role, text: m.text })),
      });
      setMessages((prev) => [
        ...prev,
        {
          id: `a-${Date.now()}`,
          role: "assistant",
          text: res.answer,
          modelUsed: res.model_used,
          citations: res.citations,
        },
      ]);
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Could not reach ResQ AI";
      setErrorMsg(msg);
      setMessages((prev) => [
        ...prev,
        {
          id: `a-err-${Date.now()}`,
          role: "assistant",
          text: `Sorry, I ran into an error answering that: ${msg}`,
        },
      ]);
    } finally {
      setAsking(false);
    }
  };

  const handleRun = async (postToChat = false) => {
    if (!selectedIncidentId) return;
    setErrorMsg(null);
    setRunning(true);
    try {
      const detail = await api.getIncident(selectedIncidentId);
      const analysisIds = detail.analyses.map((a) => a.id);
      const sceneIds = selectedSceneId
        ? [selectedSceneId]
        : scenes.filter((s) => s.id.toLowerCase().includes("india")).slice(0, 1).map((s) => s.id);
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

      const summary = res.result?.assessment?.summary;
      const claimsCount = res.result?.assessment?.evidence_items?.length ?? 0;
      const conflictsCount = res.result?.assessment?.conflicts?.length ?? 0;
      const stepsTxt = res.events.map((ev) => `${ev.node_name} (${ev.duration_ms}ms)`).join(" → ");
      if (postToChat || summary) {
        setMessages((prev) => [
          ...prev,
          {
            id: `a-agent-${Date.now()}`,
            role: "assistant",
            text:
              `5-Agent Assessment Complete (${res.status}):\n${summary || "Assessment generated."}\n\n` +
              `Pipeline: ${stepsTxt}\n` +
              `Verified findings: ${claimsCount} · Spatial conflicts: ${conflictsCount}`,
            modelUsed: res.arm,
          },
        ]);
      }
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Analysis failed");
    } finally {
      setRunning(false);
    }
  };

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
      <div className="split-pane">
        {/* Left: Conversational RAG Assistant */}
        <div className="survey-panel" style={{ display: "flex", flexDirection: "column", gap: 12 }}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 8 }}>
            <div>
              <h2 className="section-title" style={{ margin: 0 }}>Ask ResQ AI</h2>
              <span style={{ fontSize: 12, color: "var(--color-ink-secondary)" }}>
                Chat with official Indian flood guidance ({sources.length} verified sources)
              </span>
            </div>
            <span className={`badge ${status?.ollama?.reachable ? "badge-verified" : "badge-neutral"}`}>
              {status?.ollama?.reachable ? "Local AI Active" : "Citation-Backed Mode"}
            </span>
          </div>

          <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
            {STARTER_PROMPTS.map((prompt) => (
              <button
                key={prompt}
                type="button"
                className="btn btn-secondary"
                style={{ height: "auto", padding: "6px 10px", fontSize: 11.5, textAlign: "left", whiteSpace: "normal", lineHeight: 1.35 }}
                disabled={asking}
                onClick={() => sendQuestion(prompt)}
              >
                {prompt}
              </button>
            ))}
          </div>

          <div
            style={{
              minHeight: 240,
              maxHeight: 400,
              overflowY: "auto",
              display: "flex",
              flexDirection: "column",
              gap: 10,
              padding: 10,
              borderRadius: 8,
              background: "var(--color-recessed)",
              border: "1px solid var(--color-border)",
            }}
          >
            {messages.map((msg) => (
              <div
                key={msg.id}
                style={{
                  alignSelf: msg.role === "user" ? "flex-end" : "flex-start",
                  maxWidth: "88%",
                  padding: "10px 12px",
                  borderRadius: 8,
                  border: `1px solid ${msg.role === "user" ? "var(--color-cyan)" : "var(--color-border)"}`,
                  background: msg.role === "user" ? "var(--color-cyan-tint)" : "var(--color-surface)",
                  color: "var(--color-ink-primary)",
                  fontSize: 13,
                  lineHeight: 1.5,
                  whiteSpace: "pre-wrap",
                }}
              >
                <div style={{ fontSize: 11, fontWeight: 600, color: "var(--color-ink-secondary)", marginBottom: 4 }}>
                  {msg.role === "user" ? "You" : "ResQ AI"}
                </div>
                <div>{msg.text}</div>
                {msg.citations && msg.citations.length > 0 && (
                  <div style={{ marginTop: 8, paddingTop: 6, borderTop: "1px solid var(--color-border)", display: "flex", flexWrap: "wrap", gap: 5 }}>
                    {msg.citations.map((cit, idx) => (
                      <span
                        key={`${cit.source_id}-${idx}`}
                        className="badge badge-neutral"
                        title={`${cit.title} — ${cit.section}`}
                        style={{ fontSize: 10.5 }}
                      >
                        {cit.publisher} · {cit.section}
                      </span>
                    ))}
                  </div>
                )}
              </div>
            ))}
            {asking && (
              <div style={{ fontSize: 12, color: "var(--color-ink-secondary)", padding: "4px 6px" }}>
                Searching guidance and drafting answer...
              </div>
            )}
          </div>

          <form
            onSubmit={(e) => {
              e.preventDefault();
              sendQuestion(chatInput);
            }}
            style={{ display: "flex", flexDirection: "column", gap: 8 }}
          >
            <div style={{ display: "flex", gap: 8 }}>
              <input
                className="input-field"
                value={chatInput}
                onChange={(e) => setChatInput(e.target.value)}
                placeholder="Ask about flood safety, evacuation, river warnings, or your selected incident..."
                disabled={asking}
              />
              <button type="submit" className="btn btn-primary" disabled={asking || !chatInput.trim()}>
                {asking ? "Thinking..." : "Ask AI"}
              </button>
            </div>
            <label style={{ display: "inline-flex", gap: 6, alignItems: "center", fontSize: 12, color: "var(--color-ink-secondary)" }}>
              <input
                type="checkbox"
                checked={includeIncidentContext}
                onChange={(e) => setIncludeIncidentContext(e.target.checked)}
              />
              Include selected flood incident in context
            </label>
          </form>
        </div>

        {/* Right: Incident AI Assessment & Sources */}
        <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
          <div className="survey-panel" style={{ display: "flex", flexDirection: "column", gap: 10 }}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8 }}>
              <div>
                <h3 className="section-title" style={{ margin: 0 }}>Run Flood Assessment</h3>
                <span style={{ fontSize: 12, color: "var(--color-ink-secondary)" }}>
                  Generate a fact-checked impact summary for an incident
                </span>
              </div>
              <button
                type="button"
                className="btn btn-secondary"
                style={{ height: 26, fontSize: 11 }}
                onClick={() => setShowAdvanced((v) => !v)}
              >
                {showAdvanced ? "Hide Options" : "Advanced"}
              </button>
            </div>

            <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
              <select
                className="input-field"
                value={selectedIncidentId ?? ""}
                onChange={(e) => onSelectIncident(e.target.value)}
              >
                <option value="">Choose a flood incident...</option>
                {incidents.map((inc) => (
                  <option key={inc.id} value={inc.id}>{inc.title}</option>
                ))}
              </select>
              <button
                type="button"
                className="btn btn-incident"
                style={{ whiteSpace: "nowrap" }}
                disabled={!selectedIncidentId || running}
                onClick={() => handleRun(true)}
              >
                {running ? "Analyzing..." : "Analyze Incident"}
              </button>
            </div>

            {showAdvanced && (
              <div style={{ padding: 10, borderRadius: 6, background: "var(--color-recessed)", border: "1px solid var(--color-border)", display: "flex", flexDirection: "column", gap: 8 }}>
                <select className="input-field mono" value={arm} onChange={(e) => setArm(e.target.value as typeof arm)}>
                  <option value="arm_c_multi_agent">Full Verified AI (5-Agent Grounded)</option>
                  <option value="arm_b_llm_rag">Standard AI + Knowledge Base</option>
                  <option value="arm_a_llm">Baseline AI Only</option>
                </select>
                <div style={{ display: "flex", gap: 12, flexWrap: "wrap", fontSize: 12 }}>
                  <label style={{ display: "inline-flex", gap: 5, alignItems: "center" }}>
                    <input type="checkbox" checked={useRag} onChange={(e) => setUseRag(e.target.checked)} />
                    Use Knowledge Base
                  </label>
                  <label style={{ display: "inline-flex", gap: 5, alignItems: "center" }}>
                    <input type="checkbox" checked={useGeo} onChange={(e) => setUseGeo(e.target.checked)} />
                    Use Map &amp; River Context
                  </label>
                  <label style={{ display: "inline-flex", gap: 5, alignItems: "center" }}>
                    <input type="checkbox" checked={useVerifier} onChange={(e) => setUseVerifier(e.target.checked)} />
                    Fact-Check Claims
                  </label>
                  <label style={{ display: "inline-flex", gap: 5, alignItems: "center" }}>
                    <input type="checkbox" checked={singleAgent} onChange={(e) => setSingleAgent(e.target.checked)} />
                    Single-Step Mode
                  </label>
                </div>
              </div>
            )}

            {errorMsg && <div style={{ color: "var(--badge-danger-text)", fontSize: 12 }}>{errorMsg}</div>}

            {!runResult ? (
              <EmptyState
                title="No Analysis Run Yet"
                description="Pick an incident above and click Analyze Incident to get a verified flood impact summary."
              />
            ) : (
              <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
                <div style={{ display: "flex", gap: 8, flexWrap: "wrap", alignItems: "center" }}>
                  <ProvenanceBadge value={runResult.status} />
                  <span style={{ fontSize: 12, color: "var(--color-ink-secondary)" }}>
                    {runResult.result?.assessment?.evidence_items.length ?? 0} verified findings
                  </span>
                </div>

                {runResult.result?.assessment && (
                  <div style={{ padding: 10, borderRadius: 6, border: "1px solid var(--color-border)", background: "var(--color-recessed)" }}>
                    <strong style={{ fontSize: 12.5 }}>AI Flood Summary</strong>
                    <p style={{ margin: "6px 0 0", fontSize: 12.5, lineHeight: 1.5 }}>{runResult.result.assessment.summary}</p>
                  </div>
                )}

                <AgentPipelineDiagram events={runResult.events} />
              </div>
            )}
          </div>

          <div className="survey-panel" style={{ display: "flex", flexDirection: "column", gap: 8 }}>
            <strong style={{ fontSize: 12.5 }}>Official Knowledge Sources ({sources.length})</strong>
            <div style={{ display: "flex", flexWrap: "wrap", gap: 5 }}>
              {sources.map((s) => (
                <span key={s.id} className="badge badge-neutral" title={`${s.title} (${s.region})`}>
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
