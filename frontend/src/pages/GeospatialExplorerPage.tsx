import React, { useEffect, useState } from "react";
import { GeospatialMap, type RasterOverlayItem } from "../components/GeospatialMap";
import { ProvenanceBadge } from "../components/ProvenanceBadge";
import { EmptyState } from "../components/ui";
import {
  api,
  type Incident,
  type IndiaContextResponse,
  type SatelliteScene,
} from "../services/api";

interface Props {
  theme: "dark" | "light";
  incidents: Incident[];
  scenes: SatelliteScene[];
  selectedIncidentId: string | null;
  selectedSceneId: string | null;
  rasterLayers: RasterOverlayItem[];
  onToggleRasterLayer: (id: string) => void;
  onChangeRasterOpacity: (id: string, opacity: number) => void;
  onSelectIncident: (id: string) => void;
  onSelectScene: (id: string) => void;
}

export const GeospatialExplorerPage: React.FC<Props> = ({
  theme,
  incidents,
  scenes,
  selectedIncidentId,
  selectedSceneId,
  rasterLayers,
  onToggleRasterLayer,
  onChangeRasterOpacity,
  onSelectIncident,
  onSelectScene,
}) => {
  const [latInput, setLatInput] = useState("26.55");
  const [lonInput, setLonInput] = useState("93.20");
  const [aoiBbox, setAoiBbox] = useState<number[] | null>(null);
  const [indiaCtx, setIndiaCtx] = useState<IndiaContextResponse | null>(null);
  const [liveFlood, setLiveFlood] = useState<Awaited<ReturnType<typeof api.checkLiveFlood>> | null>(null);
  const [exposureLayer, setExposureLayer] = useState<
    "india_osm_critical_infra" | "india_settlements" | "india_districts" | "india_rivers"
  >("india_osm_critical_infra");
  const [exposureRes, setExposureRes] = useState<Awaited<ReturnType<typeof api.analyzeExposure>> | null>(null);
  const [layers, setLayers] = useState<Array<{ id: string; name: string; layer_type: string; crs: string; source_name: string; bbox: number[] }>>([]);
  const [layerName, setLayerName] = useState("Assam Field Boundary");
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const loadLayers = () => {
    api.listGeospatialLayers().then((r) => setLayers(r.items)).catch(() => {});
  };

  useEffect(() => {
    loadLayers();
    handlePointQuery(26.55, 93.20);
  }, []);

  const handlePointQuery = async (lat: number, lon: number) => {
    setErrorMsg(null);
    try {
      const [res, liveRes] = await Promise.all([
        api.queryIndiaContext({ latitude: lat, longitude: lon, river_buffer_km: 25, settlement_buffer_km: 35 }),
        api.checkLiveFlood(lat, lon).catch(() => null),
      ]);
      setIndiaCtx(res);
      if (liveRes) setLiveFlood(liveRes);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to query India GIS context");
    }
  };

  const handleAnalyzeExposure = async () => {
    setErrorMsg(null);
    const activeScene = selectedSceneId ? scenes.find((s) => s.id === selectedSceneId) : null;
    const targetBbox = aoiBbox && aoiBbox.length === 4
      ? aoiBbox
      : activeScene && activeScene.bbox.length === 4
        ? activeScene.bbox
        : [Number(lonInput) - 0.15, Number(latInput) - 0.15, Number(lonInput) + 0.15, Number(latInput) + 0.15];

    try {
      const res = await api.analyzeExposure(targetBbox, undefined, exposureLayer);
      setExposureRes(res);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Exposure analysis failed");
    }
  };

  const handleUploadLayer = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setErrorMsg(null);
    try {
      await api.uploadGeospatialLayer(layerName || file.name, file, selectedIncidentId ?? undefined);
      loadLayers();
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "GeoJSON upload failed");
    }
  };

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
      {errorMsg && (
        <div className="survey-panel" style={{ borderColor: "var(--color-coral)", background: "var(--color-coral-tint)", padding: "8px 12px" }}>
          {errorMsg}
        </div>
      )}

      <div className="split-pane" style={{ gridTemplateColumns: "minmax(0, 1.55fr) 390px", gap: 14, alignItems: "start" }}>
        <div className="survey-panel" style={{ display: "flex", flexDirection: "column", gap: 10 }}>
          <div>
            <h2 className="section-title" style={{ margin: 0 }}>Live Flood &amp; Infrastructure Map</h2>
            <span style={{ fontSize: 12, color: "var(--color-ink-secondary)" }}>
              Click anywhere on India to check nearby rivers, towns, and districts, or draw a box to scan an area
            </span>
          </div>

          <GeospatialMap
            theme={theme}
            incidents={incidents}
            scenes={scenes}
            selectedIncidentId={selectedIncidentId}
            selectedSceneId={selectedSceneId}
            rasterLayers={rasterLayers}
            onToggleRasterLayer={onToggleRasterLayer}
            onChangeRasterOpacity={onChangeRasterOpacity}
            onSelectIncident={onSelectIncident}
            onSelectScene={onSelectScene}
            onAoiBboxChange={setAoiBbox}
            onPointSelect={(lat, lon) => {
              setLatInput(String(lat));
              setLonInput(String(lon));
              handlePointQuery(lat, lon);
            }}
            height={510}
          />
        </div>

        <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
          <div className="survey-panel" style={{ display: "flex", flexDirection: "column", gap: 8 }}>
            <h3 className="section-title" style={{ margin: 0 }}>Location Lookup</h3>
            <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr auto", gap: 6 }}>
              <input className="input-field mono" value={latInput} onChange={(e) => setLatInput(e.target.value)} placeholder="Lat" />
              <input className="input-field mono" value={lonInput} onChange={(e) => setLonInput(e.target.value)} placeholder="Lon" />
              <button
                type="button"
                className="btn btn-primary"
                onClick={() => handlePointQuery(Number(latInput), Number(lonInput))}
              >
                Check Location
              </button>
            </div>
            {indiaCtx ? (
              <div style={{ fontSize: 12, display: "flex", flexDirection: "column", gap: 4, padding: 8, background: "var(--color-surface-secondary)", borderRadius: 6, border: "1px solid var(--color-border)" }}>
                <div className="mono" style={{ fontSize: 10.5, color: "var(--color-cyan-bright)" }}>
                  {indiaCtx.method} · {indiaCtx.metric_crs || indiaCtx.crs} · In India ADM1: {String(indiaCtx.in_india_admin)}
                </div>
                <div><strong>States:</strong> {indiaCtx.states.join(", ") || "None"}</div>
                <div><strong>Districts:</strong> {indiaCtx.districts.join(", ") || "None"}</div>
                <div>
                  <strong>Nearby Rivers:</strong>{" "}
                  {indiaCtx.nearby_rivers.length > 0
                    ? indiaCtx.nearby_rivers.slice(0, 4).map((r) => `${r.name} (${r.distance_km} km)`).join(", ")
                    : "None in 25 km buffer"}
                </div>
                {liveFlood && (
                  <div style={{ marginTop: 4, paddingTop: 6, borderTop: "1px solid var(--color-border)" }}>
                    <strong>Live Flood Check:</strong> {liveFlood.risk_level} — River {liveFlood.river_discharge_m3s ?? "n/a"} m³/s · Rain 24h: {liveFlood.rain_24h_mm ?? "n/a"} mm
                  </div>
                )}
                <div>
                  <strong>Settlements:</strong>{" "}
                  {indiaCtx.nearby_settlements.length > 0
                    ? indiaCtx.nearby_settlements.slice(0, 4).map((s) => `${s.name} (${s.distance_km} km)`).join(", ")
                    : "None in 35 km buffer"}
                </div>
              </div>
            ) : (
              <EmptyState title="Click Map" description="Click any coordinate on the India map to inspect State, District, and River proximity." />
            )}
          </div>

          <div className="survey-panel" style={{ display: "flex", flexDirection: "column", gap: 8 }}>
            <h3 className="section-title" style={{ margin: 0 }}>Polygon Exposure Analysis</h3>
            <div style={{ display: "grid", gridTemplateColumns: "1fr auto", gap: 6 }}>
              <select
                className="input-field"
                value={exposureLayer}
                onChange={(e) =>
                  setExposureLayer(
                    e.target.value as "india_osm_critical_infra" | "india_settlements" | "india_districts" | "india_rivers"
                  )
                }
              >
                <option value="india_osm_critical_infra">OSM Infrastructure (Hospitals/Roads/Towns)</option>
                <option value="india_settlements">India Settlements (Natural Earth)</option>
                <option value="india_districts">India ADM2 Districts (735)</option>
                <option value="india_rivers">India HydroRIVERS</option>
              </select>
              <button type="button" className="btn btn-primary" onClick={handleAnalyzeExposure}>
                Run Exposure
              </button>
            </div>
            <div className="mono" style={{ fontSize: 10.5, color: "var(--color-ink-muted)" }}>
              Target box: {aoiBbox ? `AOI [${aoiBbox.map((v) => v.toFixed(2)).join(", ")}]` : selectedSceneId ? `Scene ${selectedSceneId}` : `±0.15° around (${latInput}, ${lonInput})`}
            </div>
            {exposureRes && (
              <div style={{ padding: 8, background: "var(--color-surface-secondary)", borderRadius: 6, border: "1px solid var(--color-border)", fontSize: 12, display: "flex", flexDirection: "column", gap: 4 }}>
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                  <span className="mono" style={{ fontSize: 10.5 }}>Affected Features: <strong>{exposureRes.affected_count ?? "unknown"}</strong></span>
                  <ProvenanceBadge value={exposureRes.status} />
                </div>
                <div className="mono" style={{ fontSize: 10.5, color: exposureRes.population_estimate !== null ? "var(--badge-verified-text)" : "var(--color-ink-secondary)" }}>
                  Population estimate:{" "}
                  {exposureRes.population_estimate !== null
                    ? `${exposureRes.population_estimate.toLocaleString()} (${exposureRes.population_method || "WorldPop"})`
                    : "UNKNOWN (no census layer)"}
                </div>
                {(exposureRes.affected_features ?? []).slice(0, 6).map((f, idx) => (
                  <div key={idx} className="mono" style={{ fontSize: 10.5 }}>
                    • {f.name} ({f.category})
                  </div>
                ))}
                {exposureRes.limitations.slice(0, 2).map((lim, idx) => (
                  <div key={idx} style={{ fontSize: 11, color: "var(--badge-uncertain-text)" }}>
                    {lim}
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="survey-panel" style={{ display: "flex", flexDirection: "column", gap: 8 }}>
            <h3 className="section-title" style={{ margin: 0 }}>Custom Vector Layers ({layers.length})</h3>
            <input className="input-field" value={layerName} onChange={(e) => setLayerName(e.target.value)} placeholder="Layer name" />
            <input type="file" accept=".geojson,.json" onChange={handleUploadLayer} style={{ fontSize: 11 }} />
            <div style={{ display: "flex", flexDirection: "column", gap: 4, maxHeight: 130, overflowY: "auto" }}>
              {layers.map((l) => (
                <div key={l.id} style={{ padding: "5px 8px", border: "1px solid var(--color-border)", borderRadius: 4, fontSize: 11 }}>
                  <strong>{l.name}</strong> <span className="mono" style={{ color: "var(--color-ink-muted)" }}>· {l.crs} · {l.source_name}</span>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
