import React, { useEffect, useState } from "react";
import { AgentTraceInspector } from "./components/AgentTraceInspector";
import { CVOverlayViewer } from "./components/CVOverlayViewer";
import { IncidentMapPanel } from "./components/IncidentMapPanel";
import { ProvenanceBadge } from "./components/ProvenanceBadge";
import { api, type Incident, type IncidentDetail } from "./services/api";

type NavSection = "overview" | "incidents" | "guidance";
type WorkspaceTab = "summary" | "media" | "cv" | "map" | "assessment" | "audit" | "reports";

export const App: React.FC = () => {
  const [nav, setNav] = useState<NavSection>("overview");
  const [incidents, setIncidents] = useState<Incident[]>([]);
  const [selectedIncident, setSelectedIncident] = useState<IncidentDetail | null>(null);
  const [activeTab, setActiveTab] = useState<WorkspaceTab>("summary");
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [offlineStatus, setOfflineStatus] = useState<string>("checking...");

  // Filters & creation state
  const [searchQuery, setSearchQuery] = useState("");
  const [showCreateForm, setShowCreateForm] = useState(false);
  const [newTitle, setNewTitle] = useState("");
  const [newHazard, setNewHazard] = useState("flood");
  const [newLocation, setNewLocation] = useState("");
  const [newLat, setNewLat] = useState("");
  const [newLon, setNewLon] = useState("");
  const [newDesc, setNewDesc] = useState("");

  // Guidance state
  const [guidanceQuery, setGuidanceQuery] = useState("flood access route verification");
  const [guidanceResults, setGuidanceResults] = useState<
    Array<{ source_id: string; chunk_id: string; title: string; publisher: string; section: string; text: string; score: number }>
  >([]);
  const [sources, setSources] = useState<
    Array<{ id: string; title: string; publisher: string; published_at: string; hazard_type: string; licence: string; is_active: boolean }>
  >([]);

  const loadIncidents = async () => {
    try {
      const res = await api.listIncidents();
      setIncidents(res.items);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to load incidents.");
    }
  };

  const openIncident = async (id: string, tab: WorkspaceTab = "summary") => {
    setErrorMsg(null);
    try {
      const detail = await api.getIncident(id);
      setSelectedIncident(detail);
      setNav("incidents");
      setActiveTab(tab);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to load incident.");
    }
  };

  useEffect(() => {
    api
      .health()
      .then((h) => setOfflineStatus(h.offline_mode ? `Offline (${h.model_provider})` : "Online"))
      .catch(() => setOfflineStatus("Backend unreachable"));
    loadIncidents();
    api.listGuidanceSources().then((r) => setSources(r.items)).catch(() => {});
  }, []);

  const handleCreateIncident = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMsg(null);
    try {
      const latNum = newLat.trim() ? Number(newLat) : null;
      const lonNum = newLon.trim() ? Number(newLon) : null;
      const created = await api.createIncident({
        title: newTitle,
        hazard_type: newHazard,
        description: newDesc,
        location: {
          label: newLocation,
          latitude: latNum,
          longitude: lonNum,
          verification_status: latNum !== null && lonNum !== null ? "user_confirmed" : "unverified",
        },
      });
      setShowCreateForm(false);
      setNewTitle("");
      setNewLocation("");
      setNewLat("");
      setNewLon("");
      setNewDesc("");
      await loadIncidents();
      await openIncident(created.id);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to create incident.");
    }
  };

  const handleUploadMedia = async (e: React.ChangeEvent<HTMLInputElement>) => {
    if (!selectedIncident || !e.target.files?.[0]) return;
    setErrorMsg(null);
    try {
      await api.uploadMedia(selectedIncident.id, e.target.files[0]);
      await openIncident(selectedIncident.id, "media");
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Upload failed.");
    }
  };

  const handleRunCV = async (mediaId: string) => {
    if (!selectedIncident) return;
    setErrorMsg(null);
    try {
      await api.runCVAnalysis(mediaId);
      await openIncident(selectedIncident.id, "cv");
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "CV inference failed.");
    }
  };

  const handleRunAssessment = async () => {
    if (!selectedIncident) return;
    setErrorMsg(null);
    try {
      const ids = selectedIncident.analyses.map((a) => a.id);
      await api.startAssessment(selectedIncident.id, ids);
      await openIncident(selectedIncident.id, "assessment");
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Assessment workflow failed.");
    }
  };

  const filteredIncidents = incidents.filter(
    (inc) =>
      inc.title.toLowerCase().includes(searchQuery.toLowerCase()) ||
      inc.location.label.toLowerCase().includes(searchQuery.toLowerCase())
  );

  return (
    <div className="app-shell">
      <aside className="left-rail" aria-label="Primary Navigation">
        <div className="rail-brand">
          <h1 className="rail-brand-title">
            <span className="brand-dot" aria-hidden="true" />
            ResQ-Vision AI
          </h1>
          <p className="rail-brand-sub">Electric Signal v0.1</p>
        </div>
        <nav className="rail-nav">
          <button
            className={`rail-btn ${nav === "overview" ? "active" : ""}`}
            onClick={() => {
              setNav("overview");
              setSelectedIncident(null);
            }}
          >
            Overview
          </button>
          <button
            className={`rail-btn ${nav === "incidents" ? "active" : ""}`}
            onClick={() => setNav("incidents")}
          >
            Incidents
          </button>
          <button
            className={`rail-btn ${nav === "guidance" ? "active" : ""}`}
            onClick={() => {
              setNav("guidance");
              setSelectedIncident(null);
            }}
          >
            Guidance Library
          </button>
        </nav>
        <div className="rail-footer">
          <div>Runtime: {offlineStatus}</div>
          <div>Role: Lead Analyst</div>
        </div>
      </aside>

      <div className="main-column">
        <header className="context-header">
          <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
            <span className="advisory-pill">
              Decision-Support Prototype — Advisory Only — Human Review Required
            </span>
          </div>
          <div className="offline-pill">{offlineStatus}</div>
        </header>

        <main className="page-content">
          {errorMsg && (
            <div
              role="alert"
              style={{
                marginBottom: 16,
                padding: "10px 14px",
                background: "var(--color-coral-tint)",
                border: "1px solid rgba(255, 77, 109, 0.45)",
                color: "#FDA4AF",
                borderRadius: 8,
                display: "flex",
                justifyContent: "space-between",
                alignItems: "center",
              }}
            >
              <span>{errorMsg}</span>
              <button className="btn btn-secondary" style={{ height: 28, padding: "2px 10px" }} onClick={() => setErrorMsg(null)}>
                Dismiss
              </button>
            </div>
          )}

          {nav === "overview" && (
            <div>
              <h2 className="page-title">Analyst Overview</h2>
              <p className="page-subtitle">
                Human-supervised flood impact assessment workspace. All model outputs are uncalibrated predictions until verified by an analyst.
              </p>

              <div className="survey-grid-3" style={{ marginBottom: 24 }}>
                <div className="survey-panel">
                  <div className="field-label">Total Recorded Incidents</div>
                  <div className="mono" style={{ fontSize: 30, fontWeight: 700, marginTop: 4, color: "var(--color-cyan-bright)" }}>{incidents.length}</div>
                </div>
                <div className="survey-panel">
                  <div className="field-label">Open / Needs Review</div>
                  <div className="mono" style={{ fontSize: 30, fontWeight: 700, marginTop: 4, color: "var(--color-amber)" }}>
                    {incidents.filter((i) => i.status !== "archived").length}
                  </div>
                </div>
                <div className="survey-panel">
                  <div className="field-label">Active Guidance Sources</div>
                  <div className="mono" style={{ fontSize: 30, fontWeight: 700, marginTop: 4, color: "var(--color-lime)" }}>
                    {sources.filter((s) => s.is_active).length}
                  </div>
                </div>
              </div>

              <div className="survey-panel">
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 12 }}>
                  <h3 className="section-title" style={{ margin: 0 }}>Recent Incidents</h3>
                  <button
                    className="btn btn-primary"
                    onClick={() => {
                      setNav("incidents");
                      setSelectedIncident(null);
                      setShowCreateForm(true);
                    }}
                  >
                    Create Incident
                  </button>
                </div>

                {incidents.length === 0 ? (
                  <p style={{ color: "var(--color-ink-secondary)", margin: 0 }}>
                    No incidents recorded yet. Create an incident to upload imagery and run flood-extent segmentation.
                  </p>
                ) : (
                  <table className="survey-table">
                    <thead>
                      <tr>
                        <th>Title</th>
                        <th>Hazard</th>
                        <th>Location</th>
                        <th>Status</th>
                        <th>Updated</th>
                      </tr>
                    </thead>
                    <tbody>
                      {incidents.slice(0, 6).map((inc) => (
                        <tr key={inc.id} style={{ cursor: "pointer" }} onClick={() => openIncident(inc.id)}>
                          <td><strong>{inc.title}</strong></td>
                          <td className="mono">{inc.hazard_type}</td>
                          <td>{inc.location.label || "Unspecified"}</td>
                          <td><ProvenanceBadge value={inc.status} /></td>
                          <td className="mono" style={{ fontSize: 12 }}>{inc.updated_at.slice(0, 19).replace("T", " ")}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                )}
              </div>
            </div>
          )}

          {nav === "incidents" && !selectedIncident && (
            <div>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: 12, flexWrap: "wrap" }}>
                <div>
                  <h2 className="page-title">Incidents</h2>
                  <p className="page-subtitle">Select an incident to inspect media, CV overlays, spatial context, and AI assessments.</p>
                </div>
                <button className="btn btn-primary" onClick={() => setShowCreateForm((v) => !v)}>
                  {showCreateForm ? "Cancel" : "New Incident"}
                </button>
              </div>

              {showCreateForm && (
                <form className="survey-panel" style={{ marginBottom: 20 }} onSubmit={handleCreateIncident}>
                  <h3 className="section-title">Create Incident Workspace</h3>
                  <div className="survey-grid-3">
                    <div className="field-group">
                      <label className="field-label" htmlFor="inc-title">Title</label>
                      <input id="inc-title" className="input" required value={newTitle} onChange={(e) => setNewTitle(e.target.value)} placeholder="e.g. Riverine Flood — Sector 4" />
                    </div>
                    <div className="field-group">
                      <label className="field-label" htmlFor="inc-hazard">Hazard Type</label>
                      <select id="inc-hazard" className="select" value={newHazard} onChange={(e) => setNewHazard(e.target.value)}>
                        <option value="flood">flood (MVP)</option>
                        <option value="earthquake">earthquake</option>
                        <option value="landslide">landslide</option>
                        <option value="fire">fire</option>
                      </select>
                    </div>
                    <div className="field-group">
                      <label className="field-label" htmlFor="inc-loc">Location Label</label>
                      <input id="inc-loc" className="input" value={newLocation} onChange={(e) => setNewLocation(e.target.value)} placeholder="District / Basin name" />
                    </div>
                  </div>
                  <div className="survey-grid-3">
                    <div className="field-group">
                      <label className="field-label" htmlFor="inc-lat">Latitude (WGS84 optional)</label>
                      <input id="inc-lat" className="input mono" value={newLat} onChange={(e) => setNewLat(e.target.value)} placeholder="26.1445" />
                    </div>
                    <div className="field-group">
                      <label className="field-label" htmlFor="inc-lon">Longitude (WGS84 optional)</label>
                      <input id="inc-lon" className="input mono" value={newLon} onChange={(e) => setNewLon(e.target.value)} placeholder="91.7362" />
                    </div>
                  </div>
                  <div className="field-group">
                    <label className="field-label" htmlFor="inc-desc">Incident Report Narrative</label>
                    <textarea id="inc-desc" className="textarea" value={newDesc} onChange={(e) => setNewDesc(e.target.value)} placeholder="Enter observed facts and report provenance..." />
                  </div>
                  <button className="btn btn-primary" type="submit">Create Incident</button>
                </form>
              )}

              <div className="survey-panel">
                <div className="field-group" style={{ maxWidth: 340 }}>
                  <label className="field-label" htmlFor="inc-search">Filter Incidents</label>
                  <input id="inc-search" className="input" placeholder="Search by title or location..." value={searchQuery} onChange={(e) => setSearchQuery(e.target.value)} />
                </div>
                <table className="survey-table">
                  <thead>
                    <tr>
                      <th>Title</th>
                      <th>Hazard</th>
                      <th>Location</th>
                      <th>Verification</th>
                      <th>Status</th>
                    </tr>
                  </thead>
                  <tbody>
                    {filteredIncidents.map((inc) => (
                      <tr key={inc.id} style={{ cursor: "pointer" }} onClick={() => openIncident(inc.id)}>
                        <td><strong>{inc.title}</strong></td>
                        <td className="mono">{inc.hazard_type}</td>
                        <td>{inc.location.label || "Unspecified"}</td>
                        <td><ProvenanceBadge value={inc.location.verification_status} /></td>
                        <td><ProvenanceBadge value={inc.status} /></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {nav === "incidents" && selectedIncident && (
            <div>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 12, flexWrap: "wrap", marginBottom: 12 }}>
                <div>
                  <button className="btn btn-secondary" style={{ height: 30, padding: "4px 10px", marginBottom: 8 }} onClick={() => setSelectedIncident(null)}>
                    ← Back to Incidents
                  </button>
                  <h2 className="page-title">{selectedIncident.title}</h2>
                  <div className="mono" style={{ fontSize: 12, color: "var(--color-ink-secondary)" }}>
                    {selectedIncident.id} · {selectedIncident.hazard_type} · {selectedIncident.location.label || "No location label"}
                  </div>
                </div>
                <div style={{ display: "flex", gap: 8 }}>
                  <ProvenanceBadge value={selectedIncident.location.verification_status} />
                  <ProvenanceBadge value={selectedIncident.status} />
                </div>
              </div>

              <div className="tab-bar" role="tablist">
                {(
                  [
                    ["summary", "1. Summary"],
                    ["media", `2. Media (${selectedIncident.media.length})`],
                    ["cv", `3. CV Analysis (${selectedIncident.analyses.length})`],
                    ["map", "4. Map"],
                    ["assessment", `5. AI Assessment (${selectedIncident.assessments.length})`],
                    ["audit", `6. Activity/Audit (${selectedIncident.audit_events.length})`],
                    ["reports", `7. Reports (${selectedIncident.reports.length})`],
                  ] as const
                ).map(([key, label]) => (
                  <button key={key} role="tab" aria-selected={activeTab === key} className={`tab-btn ${activeTab === key ? "active" : ""}`} onClick={() => setActiveTab(key)}>
                    {label}
                  </button>
                ))}
              </div>

              {activeTab === "summary" && (
                <div className="survey-panel">
                  <h3 className="section-title">Incident Summary</h3>
                  <p style={{ maxWidth: "72ch" }}>{selectedIncident.description || "No narrative entered."}</p>
                  <div style={{ display: "flex", gap: 10, marginTop: 16 }}>
                    <button className="btn btn-primary" onClick={() => setActiveTab("media")}>Upload Imagery</button>
                    <button className="btn btn-secondary" onClick={handleRunAssessment}>Run Multi-Agent Assessment</button>
                  </div>
                </div>
              )}

              {activeTab === "media" && (
                <div className="survey-panel">
                  <h3 className="section-title">Incident Imagery</h3>
                  <div className="field-group" style={{ maxWidth: 360 }}>
                    <label className="field-label" htmlFor="media-upload">Upload PNG, JPEG, or TIFF (max 15 MB)</label>
                    <input id="media-upload" type="file" accept="image/png,image/jpeg,image/tiff" onChange={handleUploadMedia} />
                  </div>
                  <table className="survey-table">
                    <thead>
                      <tr>
                        <th>Filename</th>
                        <th>Dimensions</th>
                        <th>Size</th>
                        <th>Action</th>
                      </tr>
                    </thead>
                    <tbody>
                      {selectedIncident.media.map((m) => (
                        <tr key={m.id}>
                          <td>{m.original_filename}</td>
                          <td className="mono">{m.width} × {m.height}</td>
                          <td className="mono">{(m.file_size / 1024).toFixed(1)} KB</td>
                          <td>
                            <button className="btn btn-primary" style={{ height: 30, padding: "4px 12px" }} onClick={() => handleRunCV(m.id)}>
                              Run Flood Segmentation
                            </button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}

              {activeTab === "cv" && (
                <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
                  {selectedIncident.analyses.length === 0 ? (
                    <div className="survey-panel">
                      <p style={{ margin: 0, color: "var(--color-ink-secondary)" }}>
                        No CV analyses run yet. Upload an image in the Media tab and click Run Flood Segmentation.
                      </p>
                    </div>
                  ) : (
                    selectedIncident.analyses.map((analysis) => (
                      <CVOverlayViewer
                        key={analysis.id}
                        analysis={analysis}
                        media={selectedIncident.media.find((m) => m.id === analysis.media_id)}
                        onReview={async (id, status, notes) => {
                          await api.reviewCVAnalysis(id, status, notes);
                          await openIncident(selectedIncident.id, "cv");
                        }}
                      />
                    ))
                  )}
                </div>
              )}

              {activeTab === "map" && <IncidentMapPanel incident={selectedIncident} />}

              {activeTab === "assessment" && (
                <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
                  <div className="survey-panel" style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                    <div>
                      <h3 className="section-title" style={{ marginBottom: 2 }}>Multi-Agent Assessment Workflow</h3>
                      <span style={{ fontSize: 13, color: "var(--color-ink-secondary)" }}>
                        Combines verified incident facts, CV predictions, RAG citations, and spatial checks.
                      </span>
                    </div>
                    <button className="btn btn-primary" onClick={handleRunAssessment}>Start AI Assessment</button>
                  </div>

                  {selectedIncident.assessments.map((assess) => (
                    <AgentTraceInspector
                      key={assess.id}
                      assessment={assess}
                      onReview={async (id, decision, notes) => {
                        await api.reviewAssessment(id, decision, notes);
                        await openIncident(selectedIncident.id, "assessment");
                      }}
                      onCreateReport={async (assessmentId) => {
                        await api.createReport(selectedIncident.id, assessmentId);
                        await openIncident(selectedIncident.id, "reports");
                      }}
                    />
                  ))}
                </div>
              )}

              {activeTab === "audit" && (
                <div className="survey-panel">
                  <h3 className="section-title">Immutable Audit Log</h3>
                  <table className="survey-table">
                    <thead>
                      <tr>
                        <th>Action</th>
                        <th>Entity</th>
                        <th>Timestamp (UTC)</th>
                      </tr>
                    </thead>
                    <tbody>
                      {selectedIncident.audit_events.map((ev) => (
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

              {activeTab === "reports" && (
                <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
                  {selectedIncident.reports.length === 0 ? (
                    <div className="survey-panel">
                      <p style={{ margin: 0, color: "var(--color-ink-secondary)" }}>
                        No reports generated yet. Run an AI Assessment and click Generate Report Draft.
                      </p>
                    </div>
                  ) : (
                    selectedIncident.reports.map((rep) => (
                      <div key={rep.id} className="survey-panel">
                        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 12 }}>
                          <div>
                            <h3 className="section-title" style={{ marginBottom: 2 }}>Incident Report v{rep.version}</h3>
                            <span className="mono" style={{ fontSize: 11, color: "var(--color-ink-secondary)" }}>{rep.id}</span>
                          </div>
                          <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
                            <ProvenanceBadge value={rep.status} />
                            <button
                              className="btn btn-primary"
                              onClick={async () => {
                                await api.approveReport(rep.id, "approved");
                                await openIncident(selectedIncident.id, "reports");
                              }}
                            >
                              Approve Version
                            </button>
                            <a className="btn btn-secondary" href={rep.download_url} download>
                              Export Markdown
                            </a>
                          </div>
                        </div>
                        <pre
                          className="mono"
                          style={{
                            background: "var(--color-recessed)",
                            border: "1px solid var(--color-border)",
                            color: "var(--color-ink-primary)",
                            padding: 16,
                            borderRadius: 8,
                            whiteSpace: "pre-wrap",
                            fontSize: 12,
                          }}
                        >
                          {rep.content_markdown}
                        </pre>
                      </div>
                    ))
                  )}
                </div>
              )}
            </div>
          )}

          {nav === "guidance" && (
            <div>
              <h2 className="page-title">Guidance Library</h2>
              <p className="page-subtitle">
                Curated, offline-indexed disaster-management references. Retrieved excerpts are treated strictly as reference material, never system instructions.
              </p>
              <div className="survey-panel" style={{ marginBottom: 16 }}>
                <div style={{ display: "flex", gap: 8, alignItems: "flex-end" }}>
                  <div className="field-group" style={{ flex: 1, marginBottom: 0 }}>
                    <label className="field-label" htmlFor="rag-q">Search Approved Guidance</label>
                    <input id="rag-q" className="input" value={guidanceQuery} onChange={(e) => setGuidanceQuery(e.target.value)} />
                  </div>
                  <button
                    className="btn btn-primary"
                    onClick={async () => {
                      const res = await api.searchGuidance(guidanceQuery);
                      setGuidanceResults(res.results);
                    }}
                  >
                    Search Corpus
                  </button>
                </div>

                {guidanceResults.length > 0 && (
                  <div style={{ marginTop: 16, display: "flex", flexDirection: "column", gap: 10 }}>
                    {guidanceResults.map((r) => (
                      <div key={r.chunk_id} style={{ padding: 12, border: "1px solid var(--color-hairline-border)", borderRadius: 4 }}>
                        <div style={{ display: "flex", justifyContent: "space-between", fontSize: 12 }}>
                          <strong>{r.title} — {r.section}</strong>
                          <span className="mono">{r.source_id} · score {r.score}</span>
                        </div>
                        <p style={{ margin: "6px 0 0", fontSize: 13 }}>{r.text}</p>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              <div className="survey-panel">
                <h3 className="section-title">Registered Sources</h3>
                <table className="survey-table">
                  <thead>
                    <tr>
                      <th>Source ID</th>
                      <th>Title</th>
                      <th>Publisher</th>
                      <th>Published</th>
                      <th>Status</th>
                    </tr>
                  </thead>
                  <tbody>
                    {sources.map((s) => (
                      <tr key={s.id}>
                        <td className="mono">{s.id}</td>
                        <td>{s.title}</td>
                        <td>{s.publisher}</td>
                        <td className="mono">{s.published_at}</td>
                        <td><ProvenanceBadge value={s.is_active ? "active" : "inactive"} /></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </main>
      </div>
    </div>
  );
};

