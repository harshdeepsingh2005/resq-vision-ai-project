import React, { useEffect, useMemo, useState } from "react";
import { GeospatialMap, type RasterOverlayItem } from "../components/GeospatialMap";
import { ProvenanceBadge } from "../components/ProvenanceBadge";
import { EmptyState, KpiCard } from "../components/ui";
import { api, type Incident, type IndiaMlEvaluation, type IndiaStateItem, type SatelliteScene, type SystemStatus } from "../services/api";

interface Props {
  theme: "dark" | "light";
  status: SystemStatus | null;
  incidents: Incident[];
  scenes: SatelliteScene[];
  selectedIncidentId: string | null;
  selectedSceneId: string | null;
  rasterLayers: RasterOverlayItem[];
  onToggleRasterLayer: (id: string) => void;
  onChangeRasterOpacity: (id: string, opacity: number) => void;
  onSelectIncident: (id: string) => void;
  onSelectScene: (id: string) => void;
  onCreateAssamSample: () => Promise<void>;
  onOpenIncidentIntel: () => void;
  onOpenAiAssistant?: () => void;
}

export const NationalOverviewPage: React.FC<Props> = ({
  theme,
  status,
  incidents,
  scenes,
  selectedIncidentId,
  selectedSceneId,
  rasterLayers,
  onToggleRasterLayer,
  onChangeRasterOpacity,
  onSelectIncident,
  onSelectScene,
  onCreateAssamSample,
  onOpenIncidentIntel,
  onOpenAiAssistant,
}) => {
  const [states, setStates] = useState<IndiaStateItem[]>([]);
  const [stateSearch, setStateSearch] = useState("");
  const [focusBbox, setFocusBbox] = useState<number[] | null>(null);
  const [regionFilter, setRegionFilter] = useState<"all" | "india">("india");
  const [indiaEval, setIndiaEval] = useState<IndiaMlEvaluation | null>(null);
  const [creatingSample, setCreatingSample] = useState(false);
  const [liveWatch, setLiveWatch] = useState<Awaited<ReturnType<typeof api.getLiveIndiaWatch>> | null>(null);
  const [liveLoading, setLiveLoading] = useState(false);

  const loadLiveWatch = () => {
    setLiveLoading(true);
    api.getLiveIndiaWatch(8).then(setLiveWatch).catch(() => {}).finally(() => setLiveLoading(false));
  };

  useEffect(() => {
    api.getIndiaStates().then((r) => setStates(r.items)).catch(() => {});
    api.getIndiaMlEvaluation().then(setIndiaEval).catch(() => {});
    loadLiveWatch();
  }, []);

  const indiaScenes = useMemo(
    () => scenes.filter((s) => s.id.toLowerCase().includes("india") || String(s.metadata?.location || "").toLowerCase().includes("india")),
    [scenes]
  );

  const visibleScenes = regionFilter === "india" && indiaScenes.length > 0 ? indiaScenes : scenes;

  const filteredStates = useMemo(() => {
    const q = stateSearch.trim().toLowerCase();
    if (!q) return states;
    return states.filter((s) => s.name.toLowerCase().includes(q) || s.iso.toLowerCase().includes(q));
  }, [states, stateSearch]);

  const unseenDice = indiaEval?.available && indiaEval.india_unseen_28_chips
    ? Number((indiaEval.india_unseen_28_chips as Record<string, unknown>).class_1_dice ?? 0).toFixed(3)
    : "n/a";

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
      <div className="kpi-strip">
        <KpiCard
          label="Active Flood Alerts"
          value={incidents.length}
          sublabel={`${incidents.filter((i) => i.status === "open").length} needing review`}
          tone="cyan"
        />
        <KpiCard
          label="Satellite Scans"
          value={scenes.length}
          sublabel={`${indiaScenes.length} India regions covered`}
          tone="cyan"
        />
        <KpiCard
          label="Flood Detection AI"
          value={status?.cv_model?.weights_loaded ? "Ready" : "Unavailable"}
          sublabel={status?.cv_model?.weights_loaded ? `Assam accuracy ${unseenDice}` : "Model weights missing"}
          tone={status?.cv_model?.weights_loaded ? "success" : "warning"}
        />
        <KpiCard
          label="AI Assistant"
          value={status?.ollama?.reachable ? "Local AI" : "Guided Mode"}
          sublabel={status?.ollama?.reachable ? "Ask questions & analyze" : "Citation-backed answers"}
          tone={status?.ollama?.reachable ? "success" : "warning"}
        />
        <KpiCard
          label="Privacy Mode"
          value={status?.offline_mode ? "On-Device" : "Local"}
          sublabel="Runs locally without cloud upload"
          tone="muted"
        />
      </div>

      <div className="split-pane" style={{ gridTemplateColumns: "minmax(0, 1.65fr) 360px", gap: 14, alignItems: "start" }}>
        <div className="survey-panel" style={{ display: "flex", flexDirection: "column", gap: 10 }}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 8 }}>
            <div>
              <h2 className="section-title" style={{ margin: 0 }}>
                India Live Flood Watch
              </h2>
              <span style={{ fontSize: 12, color: "var(--color-ink-secondary)" }}>
                36 States & UTs · 735 Districts · Satellite flood detection & local safety guidance
              </span>
            </div>
            <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
              <button
                type="button"
                className={`btn ${regionFilter === "india" ? "btn-primary" : "btn-secondary"}`}
                style={{ height: 28 }}
                onClick={() => setRegionFilter("india")}
              >
                India Scenes ({indiaScenes.length})
              </button>
              <button
                type="button"
                className={`btn ${regionFilter === "all" ? "btn-primary" : "btn-secondary"}`}
                style={{ height: 28 }}
                onClick={() => setRegionFilter("all")}
              >
                All Indexed ({scenes.length})
              </button>
              {focusBbox && (
                <button type="button" className="btn btn-secondary" style={{ height: 28 }} onClick={() => setFocusBbox(null)}>
                  Reset India View
                </button>
              )}
            </div>
          </div>

          <GeospatialMap
            theme={theme}
            incidents={incidents}
            scenes={visibleScenes}
            selectedIncidentId={selectedIncidentId}
            selectedSceneId={selectedSceneId}
            rasterLayers={rasterLayers}
            onToggleRasterLayer={onToggleRasterLayer}
            onChangeRasterOpacity={onChangeRasterOpacity}
            onSelectIncident={onSelectIncident}
            onSelectScene={onSelectScene}
            focusBbox={focusBbox}
            height={470}
          />

          <div style={{ display: "flex", gap: 6, overflowX: "auto", paddingBottom: 4 }}>
            {visibleScenes.slice(0, 18).map((sc) => (
              <button
                key={sc.id}
                type="button"
                className={`btn ${selectedSceneId === sc.id ? "btn-primary" : "btn-secondary"}`}
                style={{ height: 28, whiteSpace: "nowrap", fontSize: 11 }}
                onClick={() => {
                  setFocusBbox(null);
                  onSelectScene(sc.id);
                }}
              >
                <span className="mono">{sc.id}</span> · {sc.acquisition_at.slice(0, 10)}
              </button>
            ))}
          </div>
        </div>

        <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
          <div className="survey-panel" style={{ display: "flex", flexDirection: "column", gap: 8 }}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8 }}>
              <h3 className="section-title" style={{ margin: 0 }}>Active Flood Incidents</h3>
              <button
                type="button"
                className="btn btn-incident"
                style={{ height: 28, fontSize: 11 }}
                disabled={creatingSample}
                onClick={async () => {
                  setCreatingSample(true);
                  try {
                    await onCreateAssamSample();
                  } finally {
                    setCreatingSample(false);
                  }
                }}
              >
                {creatingSample ? "Loading..." : "+ Try Assam Demo"}
              </button>
            </div>
            {incidents.length === 0 ? (
              <EmptyState
                title="No Active Flood Incidents"
                description="Load the Assam flood demo or create a new incident to inspect satellite flood overlays and ask ResQ AI for safety guidance."
              />
            ) : (
              <div style={{ display: "flex", flexDirection: "column", gap: 6, maxHeight: 200, overflowY: "auto" }}>
                {incidents.map((inc) => (
                  <button
                    key={inc.id}
                    type="button"
                    onClick={() => {
                      setFocusBbox(null);
                      onSelectIncident(inc.id);
                    }}
                    style={{
                      textAlign: "left",
                      padding: "8px 10px",
                      borderRadius: 6,
                      border: `1px solid ${inc.id === selectedIncidentId ? "var(--color-cyan)" : "var(--color-border)"}`,
                      background: inc.id === selectedIncidentId ? "var(--color-cyan-tint)" : "var(--color-surface-secondary)",
                      cursor: "pointer",
                      color: "var(--color-ink-primary)",
                    }}
                  >
                    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 6 }}>
                      <strong style={{ fontSize: 12.5 }}>{inc.title}</strong>
                      <ProvenanceBadge value={inc.status} />
                    </div>
                    <div className="mono" style={{ fontSize: 10.5, color: "var(--color-ink-secondary)", marginTop: 2 }}>
                      {inc.location.label} · {inc.location.latitude?.toFixed(3) ?? "n/a"}, {inc.location.longitude?.toFixed(3) ?? "n/a"}
                    </div>
                  </button>
                ))}
              </div>
            )}
            <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
              {selectedIncidentId && (
                <button type="button" className="btn btn-primary" style={{ flex: 1 }} onClick={onOpenIncidentIntel}>
                  Inspect Flood Details →
                </button>
              )}
              {onOpenAiAssistant && (
                <button type="button" className="btn btn-secondary" onClick={onOpenAiAssistant}>
                  Ask ResQ AI
                </button>
              )}
            </div>
          </div>

          <div className="survey-panel" style={{ display: "flex", flexDirection: "column", gap: 8 }}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
              <h3 className="section-title" style={{ margin: 0 }}>Indian States & UTs ({states.length})</h3>
              <span className="mono" style={{ fontSize: 10.5, color: "var(--color-ink-muted)" }}>Click to focus</span>
            </div>
            <input
              className="input-field"
              placeholder="Filter Assam, Bihar, Punjab, Kerala..."
              value={stateSearch}
              onChange={(e) => setStateSearch(e.target.value)}
            />
            <div style={{ display: "flex", flexDirection: "column", gap: 4, maxHeight: 195, overflowY: "auto" }}>
              {filteredStates.map((st) => (
                <button
                  key={st.shape_id || st.name}
                  type="button"
                  onClick={() => setFocusBbox(st.bbox)}
                  style={{
                    width: "100%",
                    display: "flex",
                    justifyContent: "space-between",
                    alignItems: "center",
                    padding: "6px 8px",
                    borderRadius: 4,
                    border: "1px solid var(--color-border)",
                    background: "var(--color-surface-secondary)",
                    color: "var(--color-ink-primary)",
                    cursor: "pointer",
                    fontSize: 12,
                  }}
                >
                  <span>{st.name}</span>
                  <span className="mono" style={{ fontSize: 10.5, color: "var(--color-ink-muted)" }}>{st.iso || "IN"}</span>
                </button>
              ))}
            </div>
          </div>

          <div className="survey-panel" style={{ display: "flex", flexDirection: "column", gap: 8 }}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 6 }}>
              <div>
                <h3 className="section-title" style={{ margin: 0 }}>Live State &amp; River Watch</h3>
                <span style={{ fontSize: 11, color: "var(--color-ink-secondary)" }}>
                  {liveWatch?.live_connected ? "Open-Meteo GloFAS + Rainfall" : "Checking live feed..."}
                </span>
              </div>
              <button
                type="button"
                className="btn btn-secondary"
                style={{ height: 26, fontSize: 11 }}
                disabled={liveLoading}
                onClick={loadLiveWatch}
              >
                {liveLoading ? "Checking..." : "Refresh Live"}
              </button>
            </div>
            {liveWatch && (
              <div style={{ display: "flex", flexDirection: "column", gap: 5, maxHeight: 220, overflowY: "auto" }}>
                {liveWatch.items.map((wp) => {
                  const toneClass =
                    wp.risk_level === "High"
                      ? "badge-danger"
                      : wp.risk_level === "Elevated"
                        ? "badge-uncertain"
                        : wp.risk_level === "Normal"
                          ? "badge-verified"
                          : "badge-neutral";
                  return (
                    <button
                      key={wp.id}
                      type="button"
                      onClick={() => setFocusBbox([wp.lon - 1.2, wp.lat - 1.0, wp.lon + 1.2, wp.lat + 1.0])}
                      style={{
                        textAlign: "left",
                        padding: "7px 9px",
                        borderRadius: 6,
                        border: "1px solid var(--color-border)",
                        background: "var(--color-surface-secondary)",
                        cursor: "pointer",
                        color: "var(--color-ink-primary)",
                      }}
                    >
                      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 6 }}>
                        <strong style={{ fontSize: 12 }}>{wp.state} · {wp.district}</strong>
                        <span className={`badge ${toneClass}`}>{wp.risk_level}</span>
                      </div>
                      <div className="mono" style={{ fontSize: 10.5, color: "var(--color-ink-secondary)", marginTop: 2 }}>
                        {wp.river} · {wp.river_discharge_m3s ?? "n/a"} m³/s · Rain 24h: {wp.rain_24h_mm ?? "n/a"} mm
                      </div>
                    </button>
                  );
                })}
              </div>
            )}
          </div>

          <div className="survey-panel" style={{ fontSize: 12, color: "var(--color-ink-secondary)" }}>
            <strong style={{ color: "var(--color-ink-primary)", display: "block", marginBottom: 4 }}>
              Coverage &amp; Safety Notice
            </strong>
            <ul style={{ margin: 0, paddingLeft: 16, display: "flex", flexDirection: "column", gap: 4 }}>
              <li>Includes {indiaScenes.length} Assam satellite flood scans plus global flood reference scenes.</li>
              <li>All AI answers run locally on your device and cite official NDMA, CWC, and NRSC guidance.</li>
              <li>Unconfirmed field details (water depth, road closures, casualties) are marked <span className="mono">UNKNOWN</span> rather than guessed.</li>
            </ul>
          </div>
        </div>
      </div>
    </div>
  );
};
