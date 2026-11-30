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
import { EmptyState, InspectorSection, KeyValueRow, KpiCard, SkeletonBlock, StatusDot } from "./components/ui";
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
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [lowerDockOpen, setLowerDockOpen] = useState(true);
  const [lowerDockTab, setLowerDockTab] = useState<"activity" | "metadata" | "quality" | "disclosures">("activity");
  const [inspectorTab, setInspectorTab] = useState<InspectorTab>("observation");
  const [sceneBusy, setSceneBusy] = useState(false);
  const [initialLoading, setInitialLoading] = useState(true);
  const [lastSegResult, setLastSegResult] = useState<{
    sceneId: string;
    areaKm2: number | null;
    areaMethod: string;
    pixelAreaM2: number | null;
    device: string;
    durationMs: number;
    weightsDigest: string;
    geotiffUrl: string;
  } | null>(null);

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
    } finally {
      setInitialLoading(false);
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
  const activeNavItem = NAV_GROUPS.flatMap((g) => g.items).find((i) => i.id === nav);

  const filteredIncidents = incidents.filter((inc) => {
    const matchesSearch =
      inc.title.toLowerCase().includes(searchQuery.toLowerCase()) ||
      inc.location.label.toLowerCase().includes(searchQuery.toLowerCase());
    const matchesHazard = hazardFilter === "all" || inc.hazard_type === hazardFilter;
    return matchesSearch && matchesHazard;
  });

  return (
    <div className={`app-shell ${sidebarCollapsed ? "sidebar-collapsed" : ""}`}>
      <aside className="left-rail" aria-label="Operations Centre Navigation">
        <div className="rail-brand">
          {!sidebarCollapsed && (
            <div style={{ minWidth: 0 }}>
              <h1 className="rail-brand-title">
                <span className="brand-dot" aria-hidden="true" />
                RESQ-VISION AI
              </h1>
              <p className="rail-brand-sub">Geospatial Intel Ops</p>
            </div>
          )}
          <button
            type="button"
            className="rail-collapse-btn"
            onClick={() => setSidebarCollapsed((c) => !c)}
            aria-label={sidebarCollapsed ? "Expand navigation sidebar" : "Collapse navigation sidebar"}
            title={sidebarCollapsed ? "Expand sidebar" : "Collapse sidebar"}
          >
            {sidebarCollapsed ? "»" : "«"}
          </button>
        </div>

        <nav className="rail-nav">
          {NAV_GROUPS.map((group) => (
            <div key={group.heading} style={{ display: "flex", flexDirection: "column", gap: 2 }}>
              {!sidebarCollapsed && <div className="rail-section-label">{group.heading}</div>}
              {group.items.map((item) => (
                <button
                  key={item.id}
                  className={`rail-btn ${nav === item.id ? "active" : ""}`}
                  title={sidebarCollapsed ? item.label : undefined}
                  aria-label={item.label}
                  onClick={() => {
                    setNav(item.id);
                    if (item.id !== "incidents") setSelectedIncident(null);
                  }}
                >
                  {item.icon}
                  {!sidebarCollapsed && <span>{item.label}</span>}
                </button>
              ))}
            </div>
          ))}
        </nav>

        {!sidebarCollapsed && (
          <div className="rail-footer">
            <div>Mode: {system?.offline_mode ? "Offline Local" : "Connected"}</div>
            <div>CV: {system?.cv_model.maturity_state ?? "checking"}</div>
            <div>Scenes: {scenes.length} indexed</div>
          </div>
        )}
      </aside>

      <div className="main-column">
        <header className="context-header">
          <div className="header-left">
            <span className="header-brand-chip">RESQ-VISION AI</span>
            <span className="header-sep" aria-hidden="true">/</span>
            <span className="header-breadcrumb">{activeNavItem?.label ?? "Workspace"}</span>
          </div>

          <span className="advisory-pill">
            <IconShield size={13} />
            Decision-Support Prototype — Advisory Only — Human Review Required
          </span>

          <div className="header-right">
            <span className="offline-pill">
              <StatusDot tone={system?.offline_mode ? "success" : "warning"} />
              {system?.offline_mode ? "Offline Local" : "Online"}
            </span>
            <span className="offline-pill">
              <StatusDot tone={system?.hardware.mps_available ? "cyan" : "muted"} />
              {system?.hardware.mps_available ? "Apple MPS" : "CPU"}
            </span>
            <span className="offline-pill">
              {system?.hardware.disk_free_gb ?? "--"} GB free
            </span>
            <button
              className="btn btn-secondary"
              style={{ height: 28, padding: "4px 10px" }}
              onClick={() => setTheme((t) => (t === "dark" ? "light" : "dark"))}
              aria-label="Toggle color theme"
            >
              {theme === "dark" ? <IconSun size={14} /> : <IconMoon size={14} />}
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
              {/* Command Centre Title & Workspace Controls */}
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 10 }}>
                <div>
                  <h2 className="page-title" style={{ marginBottom: 2 }}>Geospatial Command Centre</h2>
                  <p style={{ margin: 0, fontSize: 12, color: "var(--color-ink-secondary)" }}>
                    Multi-source Sentinel-1 SAR intelligence, U-Net flood segmentation, and human-supervised incident operations.
                  </p>
                </div>
                <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
                  <button className="btn btn-secondary" onClick={() => setInspectorOpen((v) => !v)}>
                    {inspectorOpen ? "Hide Inspector" : "Show Inspector"}
                  </button>
                  <button className="btn btn-secondary" onClick={() => setTimelineOpen((v) => !v)}>
                    {timelineOpen ? "Hide Timeline" : "Show Timeline"}
                  </button>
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
              </div>

              {/* Operational KPI Strip */}
              {initialLoading && !system ? (
                <div className="kpi-strip">
                  {[0, 1, 2, 3, 4].map((i) => (
                    <SkeletonBlock key={i} height={74} />
                  ))}
                </div>
              ) : (
                <div className="kpi-strip">
                  <KpiCard
                    label="Active Incidents"
                    value={incidents.length}
                    sublabel={`${incidents.filter((i) => i.status === "open").length} open for review`}
                    tone={incidents.length > 0 ? "warning" : "muted"}
                  />
                  <KpiCard
                    label="Sentinel-1 Scenes"
                    value={scenes.length}
                    sublabel={activeScene ? `Active: ${activeScene.id}` : "No scene selected"}
                    tone={scenes.length > 0 ? "cyan" : "muted"}
                  />
                  <KpiCard
                    label="CV Model Status"
                    value={system?.cv_model.maturity_state ?? "untrained"}
                    sublabel={`${system?.cv_model.name ?? "unet_flood_baseline"} (${system?.cv_model.weights_digest?.slice(0, 8) ?? "n/a"})`}
                    tone={system?.cv_model.maturity_state === "evaluated" ? "success" : "warning"}
                  />
                  <KpiCard
                    label="AI Inference Engine"
                    value={system?.ollama.reachable ? "Ollama Ready" : "Fallback Mode"}
                    sublabel={system?.ollama.configured_chat_model ?? "deterministic"}
                    tone={system?.ollama.reachable ? "success" : "warning"}
                  />
                  <KpiCard
                    label="Offline Runtime"
                    value={system?.offline_mode ? "Offline Local" : "Connected"}
                    sublabel={`${system?.hardware.mps_available ? "Apple MPS" : "CPU"} · ${system?.hardware.disk_free_gb ?? "--"} GB free`}
                    tone={system?.offline_mode ? "success" : "cyan"}
                  />
                </div>
              )}

              {/* Central Map + Collapsible Right Contextual Inspector */}
              <div className={`command-workspace ${inspectorOpen ? "" : "inspector-hidden"}`}>
                <div className="map-panel">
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
                    height={510}
                  />
                </div>

                {inspectorOpen && (
                  <aside className="inspector-panel" aria-label="Context-Aware Intelligence Inspector">
                    <div className="tab-bar" style={{ marginBottom: 0 }}>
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
                      <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
                        {!activeScene ? (
                          <EmptyState
                            title="No Scene Selected"
                            description="Select a Sentinel-1 footprint on the map or multi-temporal timeline to inspect metadata and run operations."
                          />
                        ) : (
                          <>
                            <InspectorSection title="Scene Identification" right={<ProvenanceBadge value={activeScene.crs} />}>
                              <KeyValueRow label="Scene ID" value={activeScene.id} />
                              <KeyValueRow label="Platform" value={activeScene.platform} />
                              <KeyValueRow label="Sensor" value={activeScene.sensor} />
                              <KeyValueRow label="Acquisition" value={activeScene.acquisition_at} />
                              <KeyValueRow label="Resolution" value={`${activeScene.resolution_m} m`} />
                              <KeyValueRow label="Bands" value={activeScene.bands.join(", ")} />
                              <KeyValueRow label="Orbit" value={String(activeScene.metadata?.orbit ?? "N/A")} />
                              <KeyValueRow label="Checksum" value={activeScene.checksum.slice(0, 16)} />
                            </InspectorSection>

                            <InspectorSection title="Available Operations">
                              <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 6 }}>
                                <button
                                  className="btn btn-secondary"
                                  disabled={sceneBusy}
                                  onClick={async () => {
                                    setSceneBusy(true);
                                    setErrorMsg(null);
                                    try {
                                      const res = await api.renderSatelliteScene(activeScene.id, "s1_vv");
                                      addRasterLayer({
                                        id: `${activeScene.id}-vv`,
                                        imageUrl: res.product.image_url,
                                        bbox: res.product.bbox,
                                        label: `${activeScene.id} (S1 VV)`,
                                        source: "Sentinel-1 C-SAR",
                                      });
                                    } catch (err) {
                                      setErrorMsg(err instanceof Error ? err.message : "Failed to overlay S1 VV.");
                                    } finally {
                                      setSceneBusy(false);
                                    }
                                  }}
                                >
                                  Overlay VV
                                </button>
                                <button
                                  className="btn btn-secondary"
                                  disabled={sceneBusy}
                                  onClick={async () => {
                                    setSceneBusy(true);
                                    setErrorMsg(null);
                                    try {
                                      const res = await api.renderSatelliteScene(activeScene.id, "s1_vh");
                                      addRasterLayer({
                                        id: `${activeScene.id}-vh`,
                                        imageUrl: res.product.image_url,
                                        bbox: res.product.bbox,
                                        label: `${activeScene.id} (S1 VH)`,
                                        source: "Sentinel-1 C-SAR",
                                      });
                                    } catch (err) {
                                      setErrorMsg(err instanceof Error ? err.message : "Failed to overlay S1 VH.");
                                    } finally {
                                      setSceneBusy(false);
                                    }
                                  }}
                                >
                                  Overlay VH
                                </button>
                                <button
                                  className="btn btn-primary"
                                  disabled={sceneBusy}
                                  onClick={async () => {
                                    setSceneBusy(true);
                                    setErrorMsg(null);
                                    try {
                                      const res = await api.segmentSatelliteScene(activeScene.id);
                                      addRasterLayer({
                                        id: `${activeScene.id}-unet`,
                                        imageUrl: res.image_url,
                                        bbox: res.bbox,
                                        label: `${activeScene.id} (U-Net Mask)`,
                                        source: "PyTorch U-Net",
                                      });
                                      setLastSegResult({
                                        sceneId: activeScene.id,
                                        areaKm2: res.estimated_flood_area_km2,
                                        areaMethod: res.area_calculation_method ?? "approximate_geodesic_mean_lat_epsg4326",
                                        pixelAreaM2: res.pixel_area_m2 ?? null,
                                        device: res.prediction?.runtime?.device ?? "cpu",
                                        durationMs: res.prediction?.runtime?.duration_ms ?? 0,
                                        weightsDigest: res.prediction?.model?.weights_digest ?? "",
                                        geotiffUrl: res.geotiff_url ?? "",
                                      });
                                      setInspectorTab("flood");
                                    } catch (err) {
                                      setErrorMsg(err instanceof Error ? err.message : "U-Net segmentation failed.");
                                    } finally {
                                      setSceneBusy(false);
                                    }
                                  }}
                                >
                                  {sceneBusy ? "Running..." : "Run U-Net"}
                                </button>
                                <button
                                  className="btn btn-secondary"
                                  onClick={() => setNav("satellite")}
                                >
                                  Inspect Scene
                                </button>
                              </div>
                            </InspectorSection>
                          </>
                        )}
                      </div>
                    )}

                    {inspectorTab === "flood" && (
                      <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
                        <InspectorSection
                          title="Model Provenance"
                          right={<ProvenanceBadge value={system?.cv_model.maturity_state ?? "untrained"} />}
                        >
                          <KeyValueRow label="Architecture" value={system?.cv_model.name ?? "unet_flood_baseline"} />
                          <KeyValueRow label="Weights Digest" value={system?.cv_model.weights_digest ?? "n/a"} />
                          <KeyValueRow label="Active Overlays" value={`${rasterLayers.filter((l) => l.visible).length} / ${rasterLayers.length}`} />
                        </InspectorSection>

                        {lastSegResult ? (
                          <InspectorSection title="Latest Segmentation Output">
                            <KeyValueRow label="Scene" value={lastSegResult.sceneId} />
                            <KeyValueRow
                              label="Est. Flood Area"
                              value={lastSegResult.areaKm2 !== null ? `${lastSegResult.areaKm2} km²` : "unverified"}
                            />
                            <KeyValueRow label="Area Method" value={lastSegResult.areaMethod} />
                            <KeyValueRow
                              label="Pixel Area"
                              value={lastSegResult.pixelAreaM2 !== null ? `${lastSegResult.pixelAreaM2} m²` : "n/a"}
                            />
                            <KeyValueRow label="Runtime" value={`${lastSegResult.device} · ${lastSegResult.durationMs} ms`} />
                            <a
                              className="btn btn-secondary"
                              style={{ marginTop: 4 }}
                              href={lastSegResult.geotiffUrl}
                              download
                            >
                              Download Mask GeoTIFF
                            </a>
                          </InspectorSection>
                        ) : (
                          <EmptyState
                            title="No Flood Mask Computed"
                            description="Run U-Net from the Observation tab to generate a georeferenced flood extent mask."
                          />
                        )}

                        <p style={{ margin: 0, fontSize: 11, color: "var(--color-ink-muted)" }}>
                          Note: Model scores are uncalibrated softmax outputs. Segmentation does not estimate water depth, velocity, or structural damage.
                        </p>
                      </div>
                    )}

                    {inspectorTab === "terrain" && (
                      <InspectorSection title="Terrain & Rainfall Engines">
                        <p style={{ color: "var(--color-ink-secondary)", margin: 0, fontSize: 12 }}>
                          DEM slope/hillshade and GPM IMERG rainfall accumulation engines are ready. Local Copernicus DEM and GPM raster archives are not downloaded; upload a local GeoTIFF in Geospatial Intel to overlay.
                        </p>
                      </InspectorSection>
                    )}

                    {inspectorTab === "exposure" && (
                      <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
                        <InspectorSection title="Coarse Bounding-Box Screening">
                          <KeyValueRow label="Local Layers" value={layers.length} />
                          <KeyValueRow label="Resources" value={resources.length} />
                          <KeyValueRow
                            label="Target BBox"
                            value={drawnAoiBbox ? "Drawn AOI" : activeScene ? activeScene.id : "None"}
                          />
                          <button
                            className="btn btn-secondary"
                            style={{ marginTop: 4 }}
                            onClick={async () => {
                              const bbox =
                                drawnAoiBbox ?? (activeScene && activeScene.bbox.length === 4 ? activeScene.bbox : null);
                              if (!bbox) {
                                setErrorMsg("Select a satellite scene or draw an AOI polygon on the map before running exposure analysis.");
                                return;
                              }
                              setErrorMsg(null);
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
                        </InspectorSection>

                        {exposureRes && (
                          <InspectorSection title="Screening Output" right={<ProvenanceBadge value={exposureRes.status} />}>
                            <KeyValueRow label="Method" value={`${exposureRes.method ?? "coarse_bbox_screening"} (BBox only)`} />
                            <KeyValueRow label="Provenance" value={exposureRes.dataset_provenance ?? "none"} />
                            <KeyValueRow label="Affected Count" value={exposureRes.affected_count ?? "unavailable"} />
                            <KeyValueRow label="Population Field" value={String(exposureRes.population_field_available ?? false)} />
                            {exposureRes.reason && (
                              <div style={{ fontSize: 11, color: "var(--color-ink-secondary)" }}>{exposureRes.reason}</div>
                            )}
                            {exposureRes.limitations?.length > 0 && (
                              <ul style={{ margin: "4px 0 0", paddingLeft: 16, fontSize: 11, color: "var(--color-ink-muted)" }}>
                                {exposureRes.limitations.map((lim, idx) => (
                                  <li key={idx}>{lim}</li>
                                ))}
                              </ul>
                            )}
                          </InspectorSection>
                        )}
                      </div>
                    )}

                    {inspectorTab === "evidence" && (
                      <InspectorSection title="Recent Audit Events">
                        {audits.length === 0 ? (
                          <EmptyState title="No Audit Events" description="Processing and review events will appear here." />
                        ) : (
                          audits.slice(0, 8).map((a) => (
                            <div key={a.id} className="kv-row" style={{ borderBottom: "1px solid var(--color-border)", padding: "4px 0" }}>
                              <span className="kv-label mono" style={{ fontSize: 10.5 }}>{a.action}</span>
                              <span className="kv-value mono" style={{ fontSize: 10.5, color: "var(--color-ink-muted)" }}>
                                {a.created_at.slice(11, 19)}
                              </span>
                            </div>
                          ))
                        )}
                      </InspectorSection>
                    )}

                    {inspectorTab === "ai" && (
                      <InspectorSection title="Incident AI Assessment">
                        {!selectedIncident ? (
                          <EmptyState
                            title="No Incident Selected"
                            description="Click an incident marker on the map or open Incident Operations to inspect 8-agent AI assessments."
                          />
                        ) : (
                          <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
                            <KeyValueRow label="Incident" value={selectedIncident.title} mono={false} />
                            <KeyValueRow label="Assessments" value={selectedIncident.assessments.length} />
                            <button className="btn btn-primary" onClick={() => setNav("incidents")}>
                              Open Investigation
                            </button>
                          </div>
                        )}
                      </InspectorSection>
                    )}
                  </aside>
                )}
              </div>

              {/* Multi-Temporal Observation Timeline */}
              {timelineOpen && (
                <div className="survey-panel" style={{ padding: 12 }}>
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 8, gap: 8, flexWrap: "wrap" }}>
                    <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                      <StatusDot tone="cyan" />
                      <h3 className="section-title" style={{ margin: 0 }}>Multi-Temporal Observation Timeline</h3>
                      <span className="badge badge-neutral">{scenes.length} indexed</span>
                    </div>
                    <span className="mono" style={{ fontSize: 11, color: "var(--color-ink-muted)" }}>
                      Select observation to focus map &amp; inspector
                    </span>
                  </div>
                  {scenes.length === 0 ? (
                    <EmptyState
                      title="No Local Scenes Indexed"
                      description="Place Sen1Floods11 S1Hand GeoTIFFs under ml/data/raw/Sen1Floods11 to populate the timeline."
                    />
                  ) : (
                    <div className="timeline-strip">
                      {scenes.slice(0, 18).map((s) => (
                        <button
                          key={s.id}
                          type="button"
                          className={`timeline-card ${selectedSceneId === s.id ? "active" : ""}`}
                          onClick={() => {
                            setSelectedSceneId(s.id);
                            setInspectorTab("observation");
                            setInspectorOpen(true);
                          }}
                        >
                          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 6 }}>
                            <span className="mono" style={{ fontSize: 10.5, color: "var(--color-cyan-bright)" }}>
                              {s.acquisition_at}
                            </span>
                            <span className="mono" style={{ fontSize: 10, color: "var(--color-ink-muted)" }}>
                              {s.platform}
                            </span>
                          </div>
                          <div className="mono" style={{ fontSize: 11.5, fontWeight: 600 }}>{s.id}</div>
                          <div className="mono" style={{ fontSize: 10, color: "var(--color-ink-secondary)" }}>
                            {s.resolution_m}m · {s.bands.join("/")} · {s.crs}
                          </div>
                        </button>
                      ))}
                    </div>
                  )}
                </div>
              )}

              {/* Contextual Lower Workspace Dock */}
              <div className="lower-dock">
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8 }}>
                  <div className="tab-bar" style={{ marginBottom: 0, borderBottom: "none" }}>
                    {(
                      [
                        ["activity", "Processing & Audit"],
                        ["metadata", "Selected Scene Bounds"],
                        ["quality", "Model Quality"],
                        ["disclosures", "Scientific Disclosures"],
                      ] as const
                    ).map(([k, label]) => (
                      <button
                        key={k}
                        className={`tab-btn ${lowerDockTab === k ? "active" : ""}`}
                        onClick={() => {
                          setLowerDockTab(k);
                          setLowerDockOpen(true);
                        }}
                      >
                        {label}
                      </button>
                    ))}
                  </div>
                  <button
                    className="btn btn-secondary"
                    style={{ height: 26, padding: "2px 10px", fontSize: 11 }}
                    onClick={() => setLowerDockOpen((v) => !v)}
                  >
                    {lowerDockOpen ? "Collapse" : "Expand"}
                  </button>
                </div>

                {lowerDockOpen && (
                  <div style={{ borderTop: "1px solid var(--color-border)", paddingTop: 10, marginTop: 4 }}>
                    {lowerDockTab === "activity" && (
                      <div className="survey-grid-3">
                        {audits.slice(0, 3).map((a) => (
                          <div key={a.id} className="inspector-section">
                            <div className="mono" style={{ fontSize: 11, fontWeight: 600 }}>{a.action}</div>
                            <div className="mono" style={{ fontSize: 10.5, color: "var(--color-ink-muted)" }}>
                              {a.created_at}
                            </div>
                          </div>
                        ))}
                        {audits.length === 0 && (
                          <div style={{ fontSize: 12, color: "var(--color-ink-secondary)" }}>No recent processing events recorded.</div>
                        )}
                      </div>
                    )}

                    {lowerDockTab === "metadata" && (
                      activeScene ? (
                        <div className="survey-grid-4">
                          <div className="inspector-section">
                            <KeyValueRow label="Bounding Box" value={activeScene.bbox.map((v) => v.toFixed(4)).join(", ")} />
                          </div>
                          <div className="inspector-section">
                            <KeyValueRow label="CRS" value={activeScene.crs} />
                          </div>
                          <div className="inspector-section">
                            <KeyValueRow label="Event Location" value={String(activeScene.metadata?.event_location ?? "Sen1Floods11")} mono={false} />
                          </div>
                          <div className="inspector-section">
                            <KeyValueRow label="Raster Overlays" value={`${rasterLayers.length} loaded`} />
                          </div>
                        </div>
                      ) : (
                        <div style={{ fontSize: 12, color: "var(--color-ink-secondary)" }}>Select a scene to inspect bounding coordinates.</div>
                      )
                    )}

                    {lowerDockTab === "quality" && (
                      <div className="survey-grid-4">
                        <div className="inspector-section">
                          <KeyValueRow label="Checkpoint" value={system?.cv_model.name ?? "unet_flood_baseline"} />
                        </div>
                        <div className="inspector-section">
                          <KeyValueRow label="Maturity" value={system?.cv_model.maturity_state ?? "untrained"} />
                        </div>
                        <div className="inspector-section">
                          <KeyValueRow label="Weights Digest" value={system?.cv_model.weights_digest ?? "n/a"} />
                        </div>
                        <div className="inspector-section">
                          <KeyValueRow label="Compute" value={system?.hardware.mps_available ? "Apple MPS" : "CPU"} />
                        </div>
                      </div>
                    )}

                    {lowerDockTab === "disclosures" && (
                      <div className="survey-grid-2" style={{ fontSize: 11.5, color: "var(--color-ink-secondary)" }}>
                        <div>
                          • Flood area uses approximate WGS84 mean-latitude geodesic scaling (`approximate_geodesic_mean_lat_epsg4326`).<br />
                          • Exposure analysis performs coarse bounding-box screening (`coarse_bbox_screening`), not exact polygon intersection.
                        </div>
                        <div>
                          • U-Net scores are uncalibrated softmax outputs; water depth, velocity, and casualties are never estimated.<br />
                          • Temporal comparison rejects misaligned grids rather than resampling automatically.
                        </div>
                      </div>
                    )}
                  </div>
                )}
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
            <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
              <div>
                <h2 className="page-title">Impact Assessment</h2>
                <p className="page-subtitle">
                  Consolidates flood-extent observations, coarse bounding-box exposure screening, and intersecting spatial layers. Flood depth, velocity, structural damage, and casualties are never inferred from segmentation masks alone.
                </p>
              </div>
              <div className="survey-grid-3">
                <KpiCard label="Indexed Incidents" value={incidents.length} sublabel="Select in Incident Operations" tone="cyan" />
                <KpiCard label="Local Spatial Layers" value={layers.length} sublabel="GeoJSON / GeoPackage / GeoTIFF" tone="muted" />
                <KpiCard label="Exposure Method" value="BBox Screening" sublabel="Coarse bounding-box only" tone="warning" />
              </div>
              <div className="survey-panel">
                <EmptyState
                  title="Incident-Level Impact Workspace"
                  description="Open an incident in Incident Operations and run the 8-Agent Assessment, or run coarse bounding-box exposure screening from the Command Centre."
                  action={
                    <button className="btn btn-primary" onClick={() => setNav("incidents")}>
                      Open Incident Operations
                    </button>
                  }
                />
              </div>
            </div>
          )}
          {nav === "resources" && <ResourceModule resources={resources} onRefresh={refreshAll} onError={setErrorMsg} />}
          {nav === "reports" && (
            <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
              <div>
                <h2 className="page-title">Reports &amp; Briefings</h2>
                <p className="page-subtitle">
                  Generate, review, approve, and export evidence-linked briefing reports in PDF, JSON, or Markdown from any incident workspace.
                </p>
              </div>
              <div className="survey-grid-3">
                <KpiCard label="Generated Reports" value={system?.counts.reports ?? 0} sublabel="Stored locally in SQLite" tone="cyan" />
                <KpiCard label="Assessments" value={system?.counts.assessments ?? 0} sublabel="Human review required" tone="warning" />
                <KpiCard label="Export Formats" value="PDF · MD · JSON" sublabel="Offline local generation" tone="success" />
              </div>
              <div className="survey-panel">
                <EmptyState
                  title="Incident Report & Approval Workflow"
                  description="Reports are generated and human-approved inside each incident workspace to guarantee evidence provenance."
                  action={
                    <button className="btn btn-primary" onClick={() => setNav("incidents")}>
                      Go to Incident Operations
                    </button>
                  }
                />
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
