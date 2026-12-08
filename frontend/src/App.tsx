import React, { useEffect, useState } from "react";
import { type RasterOverlayItem } from "./components/GeospatialMap";
import {
  IconCommand,
  IconCpu,
  IconFileText,
  IconFlask,
  IconGlobe,
  IconIncident,
  IconMoon,
  IconShield,
  IconSun,
} from "./components/Icons";
import { StatusDot } from "./components/ui";
import { AiInvestigationPage } from "./pages/AiInvestigationPage";
import { GeospatialExplorerPage } from "./pages/GeospatialExplorerPage";
import { IncidentIntelligencePage } from "./pages/IncidentIntelligencePage";
import { NationalOverviewPage } from "./pages/NationalOverviewPage";
import { ReportsAuditPage } from "./pages/ReportsAuditPage";
import { ResearchLabPage } from "./pages/ResearchLabPage";
import { api, type Incident, type IncidentDetail, type SatelliteScene, type SystemStatus } from "./services/api";

type NavModule =
  | "overview"
  | "incident_intel"
  | "geospatial"
  | "ai_investigation"
  | "research"
  | "reports_audit";

const NAV_ITEMS: Array<{ id: NavModule; label: string; group: string; icon: React.ReactNode }> = [
  { id: "overview", label: "National Overview", group: "Command Centre", icon: <IconCommand /> },
  { id: "incident_intel", label: "Incident Intelligence", group: "Command Centre", icon: <IconIncident /> },
  { id: "geospatial", label: "Geospatial Explorer", group: "Spatial & SAR", icon: <IconGlobe /> },
  { id: "ai_investigation", label: "AI Investigation", group: "Research Lab", icon: <IconCpu /> },
  { id: "research", label: "Research Laboratory", group: "Research Lab", icon: <IconFlask /> },
  { id: "reports_audit", label: "Reports & Audit", group: "Governance", icon: <IconFileText /> },
];

export const App: React.FC = () => {
  const [theme, setTheme] = useState<"dark" | "light">(() => {
    try {
      return (localStorage.getItem("resq_theme") as "dark" | "light") || "dark";
    } catch {
      return "dark";
    }
  });
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [nav, setNav] = useState<NavModule>("overview");
  const [status, setStatus] = useState<SystemStatus | null>(null);
  const [incidents, setIncidents] = useState<Incident[]>([]);
  const [selectedIncidentId, setSelectedIncidentId] = useState<string | null>(null);
  const [selectedIncident, setSelectedIncident] = useState<IncidentDetail | null>(null);
  const [scenes, setScenes] = useState<SatelliteScene[]>([]);
  const [selectedSceneId, setSelectedSceneId] = useState<string | null>(null);
  const [rasterLayers, setRasterLayers] = useState<RasterOverlayItem[]>([]);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    document.documentElement.setAttribute("data-theme", theme);
    try {
      localStorage.setItem("resq_theme", theme);
    } catch {
      // ignore
    }
  }, [theme]);

  const loadBootstrap = async () => {
    setLoading(true);
    try {
      const [sys, incRes, sceneRes] = await Promise.all([
        api.systemStatus().catch(() => null),
        api.listIncidents().catch(() => ({ items: [], total: 0 })),
        api.listSatelliteScenes().catch(() => ({ items: [], total: 0 })),
      ]);
      if (sys) setStatus(sys);
      setIncidents(incRes.items);
      setScenes(sceneRes.items);

      if (incRes.items.length > 0 && !selectedIncidentId) {
        setSelectedIncidentId(incRes.items[0].id);
      }
      // Keep National Overview centered on all of India initially rather than auto-zooming into one chip
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to connect to backend API");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadBootstrap();
  }, []);

  const refreshSelectedIncident = async (idOverride?: string) => {
    const target = idOverride ?? selectedIncidentId;
    if (!target) {
      setSelectedIncident(null);
      return;
    }
    try {
      const detail = await api.getIncident(target);
      setSelectedIncident(detail);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to load incident detail");
    }
  };

  useEffect(() => {
    refreshSelectedIncident();
  }, [selectedIncidentId]);

  const addRasterLayer = (layer: RasterOverlayItem) => {
    setRasterLayers((prev) => [...prev.filter((p) => p.id !== layer.id), layer]);
  };

  const toggleRasterLayer = (id: string) => {
    setRasterLayers((prev) => prev.map((l) => (l.id === id ? { ...l, visible: !l.visible } : l)));
  };

  const changeRasterOpacity = (id: string, opacity: number) => {
    setRasterLayers((prev) => prev.map((l) => (l.id === id ? { ...l, opacity } : l)));
  };

  const handleCreateIncident = async (payload: {
    title: string;
    hazard_type: string;
    description: string;
    location: { label: string; latitude: number | null; longitude: number | null; verification_status: string };
  }) => {
    setErrorMsg(null);
    try {
      const created = await api.createIncident(payload);
      const listRes = await api.listIncidents();
      setIncidents(listRes.items);
      setSelectedIncidentId(created.id);
      await refreshSelectedIncident(created.id);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to create incident");
      throw err;
    }
  };

  const handleCreateAssamSample = async () => {
    try {
      await handleCreateIncident({
        title: "Brahmaputra Valley Monsoon Flood Assessment (Nagaon, Assam)",
        hazard_type: "flood",
        description:
          "Sentinel-1 C-band SAR monitoring over Assam floodplains paired with NDMA/CWC guidance verification.",
        location: {
          label: "Nagaon District, Assam, India",
          latitude: 26.55,
          longitude: 93.20,
          verification_status: "georeferenced",
        },
      });
      const indiaScene = scenes.find((s) => s.id.toLowerCase().includes("india"));
      if (indiaScene) setSelectedSceneId(indiaScene.id);
      setNav("incident_intel");
    } catch {
      // errorMsg already set by handleCreateIncident
    }
  };

  const currentNavMeta = NAV_ITEMS.find((i) => i.id === nav) ?? NAV_ITEMS[0];

  return (
    <div className={`app-shell ${sidebarCollapsed ? "sidebar-collapsed" : ""}`}>
      <aside className="left-rail" aria-label="Primary Navigation">
        <div className="rail-brand">
          {!sidebarCollapsed && (
            <div>
              <h1 className="rail-brand-title">
                <span className="brand-dot" />
                RESQ INDIA
              </h1>
              <p className="rail-brand-sub">Disaster Intelligence</p>
            </div>
          )}
          <button
            type="button"
            className="rail-collapse-btn"
            onClick={() => setSidebarCollapsed((c) => !c)}
            title={sidebarCollapsed ? "Expand navigation" : "Collapse navigation"}
          >
            {sidebarCollapsed ? "»" : "«"}
          </button>
        </div>

        <nav className="rail-nav">
          {["Command Centre", "Spatial & SAR", "Research Lab", "Governance"].map((grp) => (
            <React.Fragment key={grp}>
              {!sidebarCollapsed && <div className="rail-section-label">{grp}</div>}
              {NAV_ITEMS.filter((it) => it.group === grp).map((item) => (
                <button
                  key={item.id}
                  type="button"
                  className={`rail-btn ${nav === item.id ? "active" : ""}`}
                  onClick={() => setNav(item.id)}
                  title={item.label}
                >
                  {item.icon}
                  {!sidebarCollapsed && <span>{item.label}</span>}
                </button>
              ))}
            </React.Fragment>
          ))}
        </nav>

        {!sidebarCollapsed && (
          <div className="rail-footer">
            <span>Engine: {status?.database ?? "checking"}</span>
            <span>Scenes: {scenes.length} indexed</span>
            <span>U-Net: {status?.cv_model?.weights_loaded ? "Assam calibrated" : "missing weights"}</span>
          </div>
        )}
      </aside>

      <div className="main-column">
        <header className="context-header">
          <div className="header-left">
            <span className="header-brand-chip">RESQ INDIA</span>
            <span className="header-sep">/</span>
            <span className="header-breadcrumb">{currentNavMeta.label}</span>
          </div>

          <div className="advisory-pill">
            <IconShield />
            <span>Decision-Support Prototype — Advisory Only — Human Review Required</span>
          </div>

          <div className="header-right" style={{ display: "flex", alignItems: "center", gap: 8 }}>
            <span className="badge badge-neutral" title="Local offline inference runtime">
              <StatusDot tone={status?.ollama?.reachable ? "success" : "warning"} />
              {status?.ollama?.reachable ? "Ollama Local" : "Deterministic"}
            </span>
            <span className="badge badge-neutral">
              <StatusDot tone={status?.offline_mode ? "cyan" : "muted"} />
              {status?.offline_mode ? "Offline Mode" : "Localhost"}
            </span>
            <button
              type="button"
              className="btn btn-secondary"
              style={{ height: 28, padding: "0 10px", display: "inline-flex", alignItems: "center", gap: 5 }}
              onClick={() => setTheme((t) => (t === "dark" ? "light" : "dark"))}
              title="Toggle Dark / Light theme"
            >
              {theme === "dark" ? <IconSun /> : <IconMoon />}
              <span>{theme === "dark" ? "Light" : "Dark"}</span>
            </button>
          </div>
        </header>

        <main className="main-content" style={{ padding: 14, display: "flex", flexDirection: "column", gap: 12 }}>
          {errorMsg && (
            <div className="survey-panel" style={{ borderColor: "var(--color-coral)", background: "var(--color-coral-tint)", display: "flex", justifyContent: "space-between", alignItems: "center" }}>
              <span>{errorMsg}</span>
              <button type="button" className="btn btn-secondary" style={{ height: 26 }} onClick={() => setErrorMsg(null)}>Dismiss</button>
            </div>
          )}

          {loading ? (
            <div className="survey-panel">Loading ResQ India Geospatial Intelligence Workstation...</div>
          ) : (
            <>
              {nav === "overview" && (
                <NationalOverviewPage
                  theme={theme}
                  status={status}
                  incidents={incidents}
                  scenes={scenes}
                  selectedIncidentId={selectedIncidentId}
                  selectedSceneId={selectedSceneId}
                  rasterLayers={rasterLayers}
                  onToggleRasterLayer={toggleRasterLayer}
                  onChangeRasterOpacity={changeRasterOpacity}
                  onSelectIncident={(id) => setSelectedIncidentId(id)}
                  onSelectScene={(id) => setSelectedSceneId(id)}
                  onCreateAssamSample={handleCreateAssamSample}
                  onOpenIncidentIntel={() => setNav("incident_intel")}
                />
              )}

              {nav === "incident_intel" && (
                <IncidentIntelligencePage
                  theme={theme}
                  incidents={incidents}
                  scenes={scenes}
                  selectedIncidentId={selectedIncidentId}
                  selectedSceneId={selectedSceneId}
                  incidentDetail={selectedIncident}
                  rasterLayers={rasterLayers}
                  onToggleRasterLayer={toggleRasterLayer}
                  onChangeRasterOpacity={changeRasterOpacity}
                  onAddRasterLayer={addRasterLayer}
                  onSelectIncident={(id) => setSelectedIncidentId(id)}
                  onSelectScene={(id) => setSelectedSceneId(id)}
                  onRefreshIncident={() => refreshSelectedIncident()}
                  onCreateIncident={handleCreateIncident}
                  onNavigateReports={() => setNav("reports_audit")}
                />
              )}

              {nav === "geospatial" && (
                <GeospatialExplorerPage
                  theme={theme}
                  incidents={incidents}
                  scenes={scenes}
                  selectedIncidentId={selectedIncidentId}
                  selectedSceneId={selectedSceneId}
                  rasterLayers={rasterLayers}
                  onToggleRasterLayer={toggleRasterLayer}
                  onChangeRasterOpacity={changeRasterOpacity}
                  onSelectIncident={(id) => setSelectedIncidentId(id)}
                  onSelectScene={(id) => setSelectedSceneId(id)}
                />
              )}

              {nav === "ai_investigation" && (
                <AiInvestigationPage
                  status={status}
                  incidents={incidents}
                  scenes={scenes}
                  selectedIncidentId={selectedIncidentId}
                  selectedSceneId={selectedSceneId}
                  onSelectIncident={(id) => setSelectedIncidentId(id)}
                  onRefreshIncident={() => refreshSelectedIncident()}
                />
              )}

              {nav === "research" && (
                <ResearchLabPage
                  incidents={incidents}
                  scenes={scenes}
                  selectedIncidentId={selectedIncidentId}
                  selectedSceneId={selectedSceneId}
                />
              )}

              {nav === "reports_audit" && (
                <ReportsAuditPage
                  status={status}
                  incidentDetail={selectedIncident}
                  onRefreshIncident={() => refreshSelectedIncident()}
                />
              )}
            </>
          )}
        </main>
      </div>
    </div>
  );
};
