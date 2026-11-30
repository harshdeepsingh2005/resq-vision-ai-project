import React, { useEffect, useState } from "react";
import { HazardBarChart, IncidentSpatialPlot } from "./components/Charts";
import {
  IconCommand,
  IconCpu,
  IconEye,
  IconFileText,
  IconFlask,
  IconGlobe,
  IconIncident,
  IconLayers,
  IconMoon,
  IconPackage,
  IconSettings,
  IconShield,
  IconSun,
} from "./components/Icons";
import { IncidentWorkspace } from "./components/IncidentWorkspace";
import { ProvenanceBadge } from "./components/ProvenanceBadge";
import {
  AIWorkbenchModule,
  GeospatialModule,
  ResearchLabModule,
  ResourceModule,
  SystemAdminModule,
  VisionLabModule,
} from "./pages/WorkstationModules";
import { api, type Incident, type IncidentDetail, type SystemStatus } from "./services/api";

type NavModule =
  | "command"
  | "incidents"
  | "geospatial"
  | "vision"
  | "ai"
  | "impact"
  | "resources"
  | "reports"
  | "research"
  | "admin";

const NAV_GROUPS: Array<{
  heading: string;
  items: Array<{ id: NavModule; label: string; icon: React.ReactNode }>;
}> = [
  {
    heading: "Operations",
    items: [
      { id: "command", label: "Command Centre", icon: <IconCommand /> },
      { id: "incidents", label: "Incident Operations", icon: <IconIncident /> },
      { id: "geospatial", label: "Geospatial Intel", icon: <IconGlobe /> },
    ],
  },
  {
    heading: "Intelligence",
    items: [
      { id: "vision", label: "Vision Laboratory", icon: <IconEye /> },
      { id: "ai", label: "AI Workbench", icon: <IconCpu /> },
      { id: "impact", label: "Impact Assessment", icon: <IconLayers /> },
      { id: "resources", label: "Resource Intel", icon: <IconPackage /> },
    ],
  },
  {
    heading: "Governance",
    items: [
      { id: "reports", label: "Reports & Briefings", icon: <IconFileText /> },
      { id: "research", label: "Research Lab", icon: <IconFlask /> },
      { id: "admin", label: "System Admin", icon: <IconSettings /> },
    ],
  },
];

export const App: React.FC = () => {
  const [theme, setTheme] = useState<"dark" | "light">("dark");
  const [nav, setNav] = useState<NavModule>("command");
  const [incidents, setIncidents] = useState<Incident[]>([]);
  const [selectedIncident, setSelectedIncident] = useState<IncidentDetail | null>(null);
  const [system, setSystem] = useState<SystemStatus | null>(null);
  const [datasets, setDatasets] = useState<any[]>([]);
  const [ml, setMl] = useState<any>(null);
  const [layers, setLayers] = useState<any[]>([]);
  const [resources, setResources] = useState<any[]>([]);
  const [audits, setAudits] = useState<any[]>([]);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const [searchQuery, setSearchQuery] = useState("");
  const [hazardFilter, setHazardFilter] = useState("all");
  const [showCreateForm, setShowCreateForm] = useState(false);
  const [newTitle, setNewTitle] = useState("");
  const [newHazard, setNewHazard] = useState("flood");
  const [newLocation, setNewLocation] = useState("");
  const [newLat, setNewLat] = useState("");
  const [newLon, setNewLon] = useState("");
  const [newDesc, setNewDesc] = useState("");

  useEffect(() => {
    document.documentElement.setAttribute("data-theme", theme);
  }, [theme]);

  const refreshAll = async () => {
    try {
      const [incRes, sysRes, dsRes, mlRes, geoRes, resRes, audRes] = await Promise.all([
        api.listIncidents(),
        api.systemStatus(),
        api.listDatasets(),
        api.mlOverview(),
        api.listGeospatialLayers(),
        api.listResources(),
        api.systemAudit(),
      ]);
      setIncidents(incRes.items);
      setSystem(sysRes);
      setDatasets(dsRes.items);
      setMl(mlRes);
      setLayers(geoRes.items);
      setResources(resRes.items);
      setAudits(audRes.items);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to load backend data.");
    }
  };

  useEffect(() => {
    refreshAll();
  }, []);

  const openIncident = async (id: string) => {
    setErrorMsg(null);
    try {
      const detail = await api.getIncident(id);
      setSelectedIncident(detail);
      setNav("incidents");
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to load incident.");
    }
  };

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
      await refreshAll();
      await openIncident(created.id);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to create incident.");
    }
  };

  const filteredIncidents = incidents.filter((inc) => {
    const matchesSearch =
      inc.title.toLowerCase().includes(searchQuery.toLowerCase()) ||
      inc.location.label.toLowerCase().includes(searchQuery.toLowerCase());
    const matchesHazard = hazardFilter === "all" || inc.hazard_type === hazardFilter;
    return matchesSearch && matchesHazard;
  });

  return (
    <div className="app-shell">
      <aside className="left-rail" aria-label="Operations Centre Navigation">
        <div className="rail-brand">
          <h1 className="rail-brand-title">
            <span className="brand-dot" aria-hidden="true" />
            RESQ-VISION AI
          </h1>
          <p className="rail-brand-sub">Disaster Intel Ops Centre</p>
        </div>

        <nav className="rail-nav">
          {NAV_GROUPS.map((group) => (
            <div key={group.heading} style={{ display: "flex", flexDirection: "column", gap: 2 }}>
              <div className="rail-section-label">{group.heading}</div>
              {group.items.map((item) => (
                <button
                  key={item.id}
                  className={`rail-btn ${nav === item.id ? "active" : ""}`}
                  onClick={() => {
                    setNav(item.id);
                    if (item.id !== "incidents") setSelectedIncident(null);
                  }}
                >
                  {item.icon}
                  <span>{item.label}</span>
                </button>
              ))}
            </div>
          ))}
        </nav>

        <div className="rail-footer">
          <div>Mode: {system?.offline_mode ? "Offline Local" : "Connected"}</div>
          <div>CV: {system?.cv_model.maturity_state ?? "checking"}</div>
          <div>Ollama: {system?.ollama.reachable ? "ready" : "unreachable"}</div>
        </div>
      </aside>

      <div className="main-column">
        <header className="context-header">
          <span className="advisory-pill">
            <IconShield />
            Decision-Support Prototype — Advisory Only — Human Review Required
          </span>

          <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
            <span className="offline-pill">
              {system?.offline_mode ? "Offline-First" : "Online"} · {system?.hardware.mps_available ? "Apple MPS" : "CPU"} ·{" "}
              {system?.hardware.disk_free_gb ?? "--"} GB free
            </span>
            <button
              className="btn btn-secondary"
              style={{ height: 30, padding: "4px 10px" }}
              onClick={() => setTheme((t) => (t === "dark" ? "light" : "dark"))}
              aria-label="Toggle color theme"
            >
              {theme === "dark" ? <IconSun /> : <IconMoon />}
              <span>{theme === "dark" ? "Light" : "Dark"}</span>
            </button>
          </div>
        </header>

        <main className="page-content">
          {errorMsg && (
            <div
              role="alert"
              style={{
                marginBottom: 14,
                padding: "10px 14px",
                background: "var(--color-coral-tint)",
                border: "1px solid var(--color-coral)",
                color: "var(--badge-danger-text)",
                borderRadius: 6,
                display: "flex",
                justifyContent: "space-between",
                alignItems: "center",
              }}
            >
              <span>{errorMsg}</span>
              <button className="btn btn-secondary" style={{ height: 28 }} onClick={() => setErrorMsg(null)}>
                Dismiss
              </button>
            </div>
          )}

          {nav === "command" && (
            <div>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-end", marginBottom: 16, flexWrap: "wrap", gap: 12 }}>
                <div>
                  <h2 className="page-title">Command Centre</h2>
                  <p className="page-subtitle" style={{ marginBottom: 0 }}>
                    Live geospatial distribution, CV model maturity, local AI runtime health, and active flood investigations.
                  </p>
                </div>
                <button
                  className="btn btn-primary"
                  onClick={() => {
                    setNav("incidents");
                    setSelectedIncident(null);
                    setShowCreateForm(true);
                  }}
                >
                  New Incident
                </button>
              </div>

              <div className="survey-grid-4" style={{ marginBottom: 16 }}>
                <div className="kpi-tile">
                  <span className="field-label">Active Investigations</span>
                  <span className="kpi-value" style={{ color: "var(--color-cyan-bright)" }}>
                    {incidents.filter((i) => i.status !== "archived").length}
                  </span>
                </div>
                <div className="kpi-tile">
                  <span className="field-label">CV Analyses / Media</span>
                  <span className="kpi-value">
                    {system?.counts.cv_analyses ?? 0} / {system?.counts.media ?? 0}
                  </span>
                </div>
                <div className="kpi-tile">
                  <span className="field-label">U-Net Readiness</span>
                  <div>
                    <ProvenanceBadge value={system?.cv_model.maturity_state ?? "untrained"} />
                  </div>
                </div>
                <div className="kpi-tile">
                  <span className="field-label">Local Ollama</span>
                  <div>
                    <ProvenanceBadge value={system?.ollama.reachable ? "connected" : "offline_or_unreachable"} />
                  </div>
                </div>
              </div>

              <div className="split-pane" style={{ marginBottom: 16 }}>
                <div className="survey-panel">
                  <h3 className="section-title">Incident Distribution (WGS84)</h3>
                  <IncidentSpatialPlot incidents={incidents} onSelect={openIncident} />
                </div>

                <div className="survey-panel">
                  <h3 className="section-title">Incidents by Hazard</h3>
                  <HazardBarChart incidents={incidents} />
                  <div style={{ marginTop: 14, paddingTop: 12, borderTop: "1px solid var(--color-border)", fontSize: 12, color: "var(--color-ink-secondary)" }}>
                    Flood intelligence is the active MVP module. Earthquake, landslide, and fire modules are architected for future expansion.
                  </div>
                </div>
              </div>

              <div className="split-pane">
                <div className="survey-panel">
                  <h3 className="section-title">Recent Incidents</h3>
                  {incidents.length === 0 ? (
                    <p style={{ color: "var(--color-ink-secondary)", margin: 0 }}>
                      No incidents recorded yet. Create an incident to begin investigation.
                    </p>
                  ) : (
                    <table className="survey-table">
                      <thead>
                        <tr>
                          <th>Title</th>
                          <th>Hazard</th>
                          <th>Location</th>
                          <th>Status</th>
                        </tr>
                      </thead>
                      <tbody>
                        {incidents.slice(0, 6).map((inc) => (
                          <tr key={inc.id} style={{ cursor: "pointer" }} onClick={() => openIncident(inc.id)}>
                            <td><strong>{inc.title}</strong></td>
                            <td className="mono">{inc.hazard_type}</td>
                            <td>{inc.location.label || "Unspecified"}</td>
                            <td><ProvenanceBadge value={inc.status} /></td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  )}
                </div>

                <div className="survey-panel">
                  <h3 className="section-title">Recent Analytical Activity</h3>
                  {audits.length === 0 ? (
                    <p style={{ color: "var(--color-ink-secondary)", margin: 0 }}>No activity recorded yet.</p>
                  ) : (
                    <div className="mono" style={{ fontSize: 11.5, display: "flex", flexDirection: "column", gap: 6 }}>
                      {audits.slice(0, 7).map((a) => (
                        <div key={a.id} style={{ display: "flex", justifyContent: "space-between", borderBottom: "1px solid var(--color-border)", paddingBottom: 4 }}>
                          <span>{a.action}</span>
                          <span style={{ color: "var(--color-ink-muted)" }}>{a.created_at.slice(11, 19)}</span>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            </div>
          )}

          {nav === "incidents" && !selectedIncident && (
            <div>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: 12, flexWrap: "wrap" }}>
                <div>
                  <h2 className="page-title">Incident Operations</h2>
                  <p className="page-subtitle">Create, filter, and investigate disaster incidents in the 3-column investigation workspace.</p>
                </div>
                <button className="btn btn-primary" onClick={() => setShowCreateForm((v) => !v)}>
                  {showCreateForm ? "Cancel" : "Create Incident"}
                </button>
              </div>

              {showCreateForm && (
                <form className="survey-panel" style={{ marginBottom: 16 }} onSubmit={handleCreateIncident}>
                  <h3 className="section-title">New Incident Workspace</h3>
                  <div className="survey-grid-3">
                    <div className="field-group">
                      <label className="field-label" htmlFor="inc-title">Title</label>
                      <input id="inc-title" className="input" required value={newTitle} onChange={(e) => setNewTitle(e.target.value)} placeholder="e.g. Brahmaputra Flood — Sector 4" />
                    </div>
                    <div className="field-group">
                      <label className="field-label" htmlFor="inc-hazard">Hazard Type</label>
                      <select id="inc-hazard" className="select" value={newHazard} onChange={(e) => setNewHazard(e.target.value)}>
                        <option value="flood">flood (MVP Implemented)</option>
                        <option value="earthquake">earthquake (Planned)</option>
                        <option value="landslide">landslide (Planned)</option>
                        <option value="fire">fire (Planned)</option>
                      </select>
                    </div>
                    <div className="field-group">
                      <label className="field-label" htmlFor="inc-loc">Location Label</label>
                      <input id="inc-loc" className="input" value={newLocation} onChange={(e) => setNewLocation(e.target.value)} placeholder="District / Basin" />
                    </div>
                  </div>
                  <div className="survey-grid-2">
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
                    <label className="field-label" htmlFor="inc-desc">Incident Narrative</label>
                    <textarea id="inc-desc" className="textarea" value={newDesc} onChange={(e) => setNewDesc(e.target.value)} placeholder="Observed facts and report source..." />
                  </div>
                  <button className="btn btn-primary" type="submit">Create &amp; Open Workspace</button>
                </form>
              )}

              <div className="survey-panel">
                <div style={{ display: "flex", gap: 12, marginBottom: 12, flexWrap: "wrap" }}>
                  <input
                    className="input"
                    style={{ maxWidth: 320 }}
                    placeholder="Search incidents..."
                    value={searchQuery}
                    onChange={(e) => setSearchQuery(e.target.value)}
                  />
                  <select className="select" style={{ maxWidth: 200 }} value={hazardFilter} onChange={(e) => setHazardFilter(e.target.value)}>
                    <option value="all">All hazards</option>
                    <option value="flood">flood</option>
                    <option value="earthquake">earthquake</option>
                    <option value="landslide">landslide</option>
                    <option value="fire">fire</option>
                  </select>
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
            <IncidentWorkspace
              incident={selectedIncident}
              onBack={() => {
                setSelectedIncident(null);
                refreshAll();
              }}
              onReload={async () => {
                await openIncident(selectedIncident.id);
                await refreshAll();
              }}
              onError={setErrorMsg}
            />
          )}

          {nav === "geospatial" && <GeospatialModule layers={layers} onRefresh={refreshAll} onError={setErrorMsg} />}
          {nav === "vision" && <VisionLabModule datasets={datasets} ml={ml} />}
          {nav === "ai" && <AIWorkbenchModule system={system} />}
          {nav === "impact" && (
            <div>
              <h2 className="page-title">Impact Assessment</h2>
              <p className="page-subtitle">
                Consolidates flood-extent observations and intersecting spatial layers across incidents. Flood depth, velocity, structural damage, and casualties are never inferred from segmentation masks alone.
              </p>
              <div className="survey-panel">
                <p style={{ margin: 0, color: "var(--color-ink-secondary)" }}>
                  Open an incident in <strong>Incident Operations</strong> and run the 8-Agent Assessment to inspect incident-level impact summaries.
                </p>
              </div>
            </div>
          )}
          {nav === "resources" && <ResourceModule resources={resources} onRefresh={refreshAll} onError={setErrorMsg} />}
          {nav === "reports" && (
            <div>
              <h2 className="page-title">Reports &amp; Briefings</h2>
              <p className="page-subtitle">
                Generate, review, approve, and export evidence-linked briefing reports in PDF, JSON, or Markdown from any incident workspace.
              </p>
              <div className="survey-panel">
                <p style={{ margin: 0, color: "var(--color-ink-secondary)" }}>
                  Total generated reports: <strong className="mono">{system?.counts.reports ?? 0}</strong>. Open an incident in <strong>Incident Operations</strong> → <strong>Reports</strong> to approve or export.
                </p>
              </div>
            </div>
          )}
          {nav === "research" && (
            <ResearchLabModule datasets={datasets} experiments={ml?.experiments ?? []} onRefresh={refreshAll} />
          )}
          {nav === "admin" && <SystemAdminModule system={system} audits={audits} incidents={incidents} />}
        </main>
      </div>
    </div>
  );
};
