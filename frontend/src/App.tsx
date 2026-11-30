import React, { useEffect, useState } from "react";
import { GeospatialMap, type RasterOverlayItem } from "./components/GeospatialMap";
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
import { SatelliteImageryModule } from "./pages/SatelliteImageryModule";
import {
  AIWorkbenchModule,
  GeospatialModule,
  ResearchLabModule,
  ResourceModule,
  SystemAdminModule,
  VisionLabModule,
} from "./pages/WorkstationModules";
import { api, type Incident, type IncidentDetail, type SatelliteScene, type SystemStatus } from "./services/api";

type NavModule =
  | "command"
  | "incidents"
  | "geospatial"
  | "satellite"
  | "vision"
  | "ai"
  | "impact"
  | "resources"
  | "reports"
  | "research"
  | "admin";

type InspectorTab = "observation" | "flood" | "terrain" | "exposure" | "evidence" | "ai";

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
      { id: "satellite", label: "Satellite Imagery", icon: <IconLayers /> },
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
  const [scenes, setScenes] = useState<SatelliteScene[]>([]);
  const [selectedSceneId, setSelectedSceneId] = useState<string | null>(null);
  const [rasterLayers, setRasterLayers] = useState<RasterOverlayItem[]>([]);

  const addRasterLayer = (layer: Omit<RasterOverlayItem, "visible" | "opacity">) => {
    setRasterLayers((prev) => {
      const filtered = prev.filter((p) => p.id !== layer.id);
      return [...filtered, { ...layer, visible: true, opacity: 0.8 }];
    });
  };

  const [inspectorOpen, setInspectorOpen] = useState(true);
  const [timelineOpen, setTimelineOpen] = useState(true);
  const [inspectorTab, setInspectorTab] = useState<InspectorTab>("observation");

  const [system, setSystem] = useState<SystemStatus | null>(null);
  const [datasets, setDatasets] = useState<any[]>([]);
  const [ml, setMl] = useState<any>(null);
  const [layers, setLayers] = useState<any[]>([]);
  const [resources, setResources] = useState<any[]>([]);
  const [audits, setAudits] = useState<any[]>([]);
  const [drawnAoiBbox, setDrawnAoiBbox] = useState<number[] | null>(null);
  const [exposureRes, setExposureRes] = useState<{
    status: string;
    method?: string;
    dataset_provenance?: string | null;
    reason?: string;
    affected_count: number | null;
    population_field_available?: boolean;
    population_estimate: number | null;
    limitations: string[];
  } | null>(null);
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
      const [incRes, sysRes, dsRes, mlRes, geoRes, resRes, audRes, satRes] = await Promise.all([
        api.listIncidents(),
        api.systemStatus(),
        api.listDatasets(),
        api.mlOverview(),
        api.listGeospatialLayers(),
        api.listResources(),
        api.systemAudit(),
        api.listSatelliteScenes(),
      ]);
      setIncidents(incRes.items);
      setSystem(sysRes);
      setDatasets(dsRes.items);
      setMl(mlRes);
      setLayers(geoRes.items);
      setResources(resRes.items);
      setAudits(audRes.items);
      setScenes(satRes.items);
      if (!selectedSceneId && satRes.items.length > 0) {
        setSelectedSceneId(satRes.items[0].id);
      }
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to load backend data.");
    }
  };

  useEffect(() => {
    refreshAll();
  }, []);

  const openIncident = async (id: string, switchToWorkspace = true) => {
    setErrorMsg(null);
    try {
      const detail = await api.getIncident(id);
      setSelectedIncident(detail);
      if (switchToWorkspace) setNav("incidents");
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
      await openIncident(created.id, true);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to create incident.");
    }
  };

  const activeScene = scenes.find((s) => s.id === selectedSceneId) ?? null;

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
          <p className="rail-brand-sub">Geospatial Intel Ops</p>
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
          <div>Scenes: {scenes.length} indexed</div>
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
            <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
              {/* Command Centre Top Strip */}
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 10 }}>
                <div>
                  <h2 className="page-title" style={{ marginBottom: 2 }}>Geospatial Command Centre</h2>
                  <div className="mono" style={{ fontSize: 11, color: "var(--color-ink-secondary)" }}>
                    Incidents: {incidents.length} · Sentinel-1 Scenes: {scenes.length} · U-Net:{" "}
                    {system?.cv_model.maturity_state ?? "untrained"} · Ollama:{" "}
                    {system?.ollama.reachable ? "ready" : "offline"}
                  </div>
                </div>
                <div style={{ display: "flex", gap: 8 }}>
                  <button className="btn btn-secondary" style={{ height: 30 }} onClick={() => setInspectorOpen((v) => !v)}>
                    {inspectorOpen ? "Hide Inspector" : "Show Inspector"}
                  </button>
                  <button className="btn btn-secondary" style={{ height: 30 }} onClick={() => setTimelineOpen((v) => !v)}>
                    {timelineOpen ? "Hide Timeline" : "Show Timeline"}
                  </button>
                  <button
                    className="btn btn-primary"
                    style={{ height: 30 }}
                    onClick={() => {
                      setNav("incidents");
                      setSelectedIncident(null);
                      setShowCreateForm(true);
                    }}
                  >
                    New Incident
                  </button>
                </div>
              </div>

              {/* Central Map + Collapsible Right Contextual Inspector */}
              <div
                style={{
                  display: "grid",
                  gridTemplateColumns: inspectorOpen ? "1fr 340px" : "1fr",
                  gap: 14,
                  alignItems: "start",
                }}
              >
                <div className="survey-panel" style={{ padding: 12 }}>
                  <GeospatialMap
                    theme={theme}
                    incidents={incidents}
                    scenes={scenes}
                    selectedIncidentId={selectedIncident?.id ?? null}
                    selectedSceneId={selectedSceneId}
                    rasterLayers={rasterLayers}
                    onToggleRasterLayer={(id) =>
                      setRasterLayers((prev) => prev.map((l) => (l.id === id ? { ...l, visible: !l.visible } : l)))
                    }
                    onChangeRasterOpacity={(id, opacity) =>
                      setRasterLayers((prev) => prev.map((l) => (l.id === id ? { ...l, opacity } : l)))
                    }
                    onSelectIncident={(id) => openIncident(id, false)}
                    onSelectScene={(id) => {
                      setSelectedSceneId(id);
                      setInspectorOpen(true);
                    }}
                    onAoiBboxChange={setDrawnAoiBbox}
                    height={500}
                  />
                </div>

                {inspectorOpen && (
                  <aside className="survey-panel" style={{ display: "flex", flexDirection: "column", gap: 12 }}>
                    <div className="tab-bar" style={{ marginBottom: 4 }}>
                      {(
                        [
                          ["observation", "Observation"],
                          ["flood", "Flood"],
                          ["terrain", "Terrain"],
                          ["exposure", "Exposure"],
                          ["evidence", "Evidence"],
                          ["ai", "AI"],
                        ] as const
                      ).map(([k, label]) => (
                        <button
                          key={k}
                          className={`tab-btn ${inspectorTab === k ? "active" : ""}`}
                          style={{ padding: "6px 8px", fontSize: 11.5 }}
                          onClick={() => setInspectorTab(k)}
                        >
                          {label}
                        </button>
                      ))}
                    </div>

                    {inspectorTab === "observation" && (
                      <div style={{ fontSize: 12 }}>
                        <h4 className="section-title">Satellite Observation</h4>
                        {!activeScene ? (
                          <p style={{ color: "var(--color-ink-secondary)" }}>Select a Sentinel-1 footprint on the map or timeline.</p>
                        ) : (
                          <div className="mono" style={{ fontSize: 11, color: "var(--color-ink-secondary)", display: "flex", flexDirection: "column", gap: 5 }}>
                            <div><strong style={{ color: "var(--color-ink-primary)" }}>{activeScene.id}</strong></div>
                            <div>sensor: {activeScene.platform} / {activeScene.sensor}</div>
                            <div>date: {activeScene.acquisition_at}</div>
                            <div>res: {activeScene.resolution_m}m · {activeScene.crs}</div>
                            <div>bands: {activeScene.bands.join(", ")}</div>
                            <div>orbit: {String(activeScene.metadata?.orbit ?? "N/A")}</div>
                            <div>checksum: {activeScene.checksum}</div>
                            <div style={{ marginTop: 6, display: "flex", gap: 6, flexWrap: "wrap" }}>
                              <button
                                className="btn btn-secondary"
                                style={{ height: 28 }}
                                onClick={async () => {
                                  const res = await api.renderSatelliteScene(activeScene.id, "s1_vv");
                                  addRasterLayer({
                                    id: `${activeScene.id}-vv`,
                                    imageUrl: res.product.image_url,
                                    bbox: res.product.bbox,
                                    label: `${activeScene.id} (S1 VV)`,
                                    source: "Sentinel-1 C-SAR",
                                  });
                                }}
                              >
                                Overlay VV
                              </button>
                              <button
                                className="btn btn-primary"
                                style={{ height: 28 }}
                                onClick={async () => {
                                  const res = await api.segmentSatelliteScene(activeScene.id);
                                  addRasterLayer({
                                    id: `${activeScene.id}-unet`,
                                    imageUrl: res.image_url,
                                    bbox: res.bbox,
                                    label: `${activeScene.id} (U-Net Mask)`,
                                    source: "PyTorch U-Net",
                                  });
                                }}
                              >
                                Run U-Net
                              </button>
                            </div>
                          </div>
                        )}
                      </div>
                    )}

                    {inspectorTab === "flood" && (
                      <div style={{ fontSize: 12 }}>
                        <h4 className="section-title">Flood Analysis</h4>
                        <div style={{ marginBottom: 8 }}>
                          <ProvenanceBadge value={system?.cv_model.maturity_state ?? "untrained"} />
                        </div>
                        <p style={{ color: "var(--color-ink-secondary)", margin: "0 0 8px" }}>
                          Active model: <span className="mono">{system?.cv_model.name}</span> ({system?.cv_model.weights_digest}).
                        </p>
                        {rasterLayers.length > 0 && (
                          <div className="mono" style={{ fontSize: 11, color: "var(--color-cyan-bright)" }}>
                            Active map layers: {rasterLayers.filter((l) => l.visible).length} / {rasterLayers.length}
                          </div>
                        )}
                      </div>
                    )}

                    {inspectorTab === "terrain" && (
                      <div style={{ fontSize: 12 }}>
                        <h4 className="section-title">Terrain &amp; Rainfall</h4>
                        <p style={{ color: "var(--color-ink-secondary)", margin: 0 }}>
                          DEM slope/hillshade and GPM IMERG rainfall accumulation engines are ready. Upload a local DEM GeoTIFF or GPM raster in Geospatial Intel to overlay.
                        </p>
                      </div>
                    )}

                    {inspectorTab === "exposure" && (
                      <div style={{ fontSize: 12 }}>
                        <h4 className="section-title">Exposure &amp; Resources</h4>
                        <p style={{ color: "var(--color-ink-secondary)", margin: "0 0 8px" }}>
                          Local layers: {layers.length} · Registered resources: {resources.length}. Requires a selected scene or drawn AOI.
                        </p>
                        <button
                          className="btn btn-secondary"
                          style={{ height: 28 }}
                          onClick={async () => {
                            const bbox =
                              drawnAoiBbox ?? (activeScene && activeScene.bbox.length === 4 ? activeScene.bbox : null);
                            if (!bbox) {
                              setErrorMsg("Select a satellite scene or draw an AOI polygon on the map before running exposure analysis.");
                              return;
                            }
                            try {
                              const res = await api.analyzeExposure(bbox);
                              setExposureRes(res);
                            } catch (err) {
                              setErrorMsg(err instanceof Error ? err.message : "Exposure analysis failed.");
                            }
                          }}
                        >
                          Run Exposure Check
                        </button>
                        {exposureRes && (
                          <div className="mono" style={{ fontSize: 11, marginTop: 8, color: "var(--color-ink-secondary)", display: "flex", flexDirection: "column", gap: 3 }}>
                            <div>status: <strong style={{ color: "var(--color-amber)" }}>{exposureRes.status}</strong></div>
                            <div>method: {exposureRes.method ?? "coarse_bbox_screening"} (Bounding-box screening only)</div>
                            <div>provenance: {exposureRes.dataset_provenance ?? "none"}</div>
                            <div>affected_count: {exposureRes.affected_count ?? "unavailable"}</div>
                            <div>population_field: {String(exposureRes.population_field_available ?? false)}</div>
                            {exposureRes.reason && <div>note: {exposureRes.reason}</div>}
                            {exposureRes.limitations?.length > 0 && (
                              <ul style={{ margin: "4px 0 0", paddingLeft: 16 }}>
                                {exposureRes.limitations.map((lim, idx) => (
                                  <li key={idx}>{lim}</li>
                                ))}
                              </ul>
                            )}
                          </div>
                        )}
                      </div>
                    )}

                    {inspectorTab === "evidence" && (
                      <div style={{ fontSize: 12 }}>
                        <h4 className="section-title">Evidence &amp; Audit</h4>
                        {audits.slice(0, 5).map((a) => (
                          <div key={a.id} className="mono" style={{ fontSize: 10.5, borderBottom: "1px solid var(--color-border)", padding: "4px 0" }}>
                            {a.action} · {a.created_at.slice(11, 19)}
                          </div>
                        ))}
                      </div>
                    )}

                    {inspectorTab === "ai" && (
                      <div style={{ fontSize: 12 }}>
                        <h4 className="section-title">AI Assessment</h4>
                        {!selectedIncident ? (
                          <p style={{ color: "var(--color-ink-secondary)", margin: 0 }}>
                            Click an incident marker on the map or open Incident Operations to inspect AI assessments.
                          </p>
                        ) : (
                          <div>
                            <strong>{selectedIncident.title}</strong>
                            <p style={{ color: "var(--color-ink-secondary)" }}>
                              Assessments: {selectedIncident.assessments.length}
                            </p>
                            <button className="btn btn-primary" style={{ height: 28 }} onClick={() => setNav("incidents")}>
                              Open Investigation
                            </button>
                          </div>
                        )}
                      </div>
                    )}
                  </aside>
                )}
              </div>

              {/* Collapsible Bottom Multi-Temporal Timeline */}
              {timelineOpen && (
                <div className="survey-panel" style={{ padding: 12 }}>
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 8 }}>
                    <h3 className="section-title" style={{ margin: 0 }}>Multi-Temporal Observation Timeline</h3>
                    <span className="mono" style={{ fontSize: 11, color: "var(--color-ink-muted)" }}>
                      Click a scene to zoom &amp; inspect
                    </span>
                  </div>
                  <div style={{ display: "flex", gap: 8, overflowX: "auto", paddingBottom: 4 }}>
                    {scenes.slice(0, 14).map((s) => (
                      <button
                        key={s.id}
                        type="button"
                        onClick={() => {
                          setSelectedSceneId(s.id);
                          setInspectorTab("observation");
                          setInspectorOpen(true);
                        }}
                        style={{
                          flex: "0 0 auto",
                          padding: "6px 10px",
                          borderRadius: 6,
                          border: selectedSceneId === s.id ? "1px solid var(--color-cyan)" : "1px solid var(--color-border)",
                          background: selectedSceneId === s.id ? "var(--color-cyan-tint)" : "var(--color-recessed)",
                          color: "var(--color-ink-primary)",
                          textAlign: "left",
                          cursor: "pointer",
                        }}
                      >
                        <div className="mono" style={{ fontSize: 10.5, color: "var(--color-cyan-bright)" }}>{s.acquisition_at}</div>
                        <div className="mono" style={{ fontSize: 11, fontWeight: 600 }}>{s.id}</div>
                      </button>
                    ))}
                  </div>
                </div>
              )}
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
                      <input id="inc-title" className="input" required value={newTitle} onChange={(e) => setNewTitle(e.target.value)} placeholder="e.g. Bolivia Flood — Chip 103757" />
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
                      <input id="inc-lat" className="input mono" value={newLat} onChange={(e) => setNewLat(e.target.value)} placeholder="-14.2120" />
                    </div>
                    <div className="field-group">
                      <label className="field-label" htmlFor="inc-lon">Longitude (WGS84 optional)</label>
                      <input id="inc-lon" className="input mono" value={newLon} onChange={(e) => setNewLon(e.target.value)} placeholder="-65.2651" />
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
                  <input className="input" style={{ maxWidth: 320 }} placeholder="Search incidents..." value={searchQuery} onChange={(e) => setSearchQuery(e.target.value)} />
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
                      <tr key={inc.id} style={{ cursor: "pointer" }} onClick={() => openIncident(inc.id, true)}>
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
                await openIncident(selectedIncident.id, true);
                await refreshAll();
              }}
              onError={setErrorMsg}
            />
          )}

          {nav === "geospatial" && <GeospatialModule layers={layers} onRefresh={refreshAll} onError={setErrorMsg} />}
          {nav === "satellite" && (
            <SatelliteImageryModule
              scenes={scenes}
              selectedSceneId={selectedSceneId}
              onSelectScene={setSelectedSceneId}
              onOverlayToMap={(ov) =>
                addRasterLayer({
                  id: `${selectedSceneId ?? "scene"}-${ov.label}`,
                  imageUrl: ov.imageUrl,
                  bbox: ov.bbox,
                  label: ov.label,
                  source: "Satellite Imagery",
                })
              }
              onError={setErrorMsg}
            />
          )}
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
          {nav === "research" && <ResearchLabModule datasets={datasets} experiments={ml?.experiments ?? []} onRefresh={refreshAll} />}
          {nav === "admin" && <SystemAdminModule system={system} audits={audits} incidents={incidents} />}
        </main>
      </div>
    </div>
  );
};
