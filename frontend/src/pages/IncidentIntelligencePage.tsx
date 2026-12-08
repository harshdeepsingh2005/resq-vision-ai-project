import React, { useEffect, useMemo, useState } from "react";
import { ClaimVerificationPanel } from "../components/ClaimVerificationPanel";
import { GeospatialMap, type RasterOverlayItem } from "../components/GeospatialMap";
import { ProvenanceBadge } from "../components/ProvenanceBadge";
import { EmptyState } from "../components/ui";
import {
  api,
  type ClaimItem,
  type Incident,
  type IncidentDetail,
  type IndiaContextResponse,
  type SatelliteScene,
} from "../services/api";

interface Props {
  theme: "dark" | "light";
  incidents: Incident[];
  scenes: SatelliteScene[];
  selectedIncidentId: string | null;
  selectedSceneId: string | null;
  incidentDetail: IncidentDetail | null;
  rasterLayers: RasterOverlayItem[];
  onToggleRasterLayer: (id: string) => void;
  onChangeRasterOpacity: (id: string, opacity: number) => void;
  onAddRasterLayer: (layer: RasterOverlayItem) => void;
  onSelectIncident: (id: string) => void;
  onSelectScene: (id: string) => void;
  onRefreshIncident: () => Promise<void>;
  onCreateIncident: (payload: {
    title: string;
    hazard_type: string;
    description: string;
    location: { label: string; latitude: number | null; longitude: number | null; verification_status: string };
  }) => Promise<void>;
  onNavigateReports: () => void;
}

export const IncidentIntelligencePage: React.FC<Props> = ({
  theme,
  incidents,
  scenes,
  selectedIncidentId,
  selectedSceneId,
  incidentDetail,
  rasterLayers,
  onToggleRasterLayer,
  onChangeRasterOpacity,
  onAddRasterLayer,
  onSelectIncident,
  onSelectScene,
  onRefreshIncident,
  onCreateIncident,
  onNavigateReports,
}) => {
  const [rightTab, setRightTab] = useState<"claims" | "summary" | "review">("claims");
  const [claims, setClaims] = useState<ClaimItem[]>([]);
  const [indiaCtx, setIndiaCtx] = useState<IndiaContextResponse | null>(null);
  const [busyMsg, setBusyMsg] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [busyClaimId, setBusyClaimId] = useState<string | null>(null);

  // Create incident drawer
  const [showNewForm, setShowNewForm] = useState(false);
  const [newTitle, setNewTitle] = useState("Assam Brahmaputra Corridor Flood Assessment");
  const [newDesc, setNewDesc] = useState(
    "Post-monsoon Sentinel-1 SAR flooding inspection along Brahmaputra / Nagaon valley corridor."
  );
  const [newLabel, setNewLabel] = useState("Nagaon, Assam, India");
  const [newLat, setNewLat] = useState("26.55");
  const [newLon, setNewLon] = useState("93.20");

  // SAR Render / Temporal Comparison / Reference & Terrain Layers
  const [preset, setPreset] = useState("s2_true_color");
  const [contrast, setContrast] = useState(1.2);
  const [preSceneId, setPreSceneId] = useState("");
  const [postSceneId, setPostSceneId] = useState("");
  const [autoResample, setAutoResample] = useState(false);
  const [compareResult, setCompareResult] = useState<Awaited<ReturnType<typeof api.compareSatelliteScenes>> | null>(null);
  const [segResult, setSegResult] = useState<Awaited<ReturnType<typeof api.segmentSatelliteScene>> | null>(null);
  const [terrainInfo, setTerrainInfo] = useState<Awaited<ReturnType<typeof api.getSceneComparisonLayers>>["terrain"] | null>(null);

  // Assessment review notes
  const [assessNote, setAssessNote] = useState("");
  const [reportCreatedUrl, setReportCreatedUrl] = useState<string | null>(null);

  const selectedIncident = useMemo(
    () => incidents.find((i) => i.id === selectedIncidentId) ?? null,
    [incidents, selectedIncidentId]
  );

  const latestAssessment = incidentDetail?.assessments?.[0] ?? null;

  useEffect(() => {
    const indiaList = scenes.filter((s) => s.id.toLowerCase().includes("india"));
    if (!selectedSceneId && (indiaList.length > 0 || scenes.length > 0)) {
      onSelectScene((indiaList[0] ?? scenes[0]).id);
    }
    if (indiaList.length >= 2 && !preSceneId && !postSceneId) {
      setPreSceneId(indiaList[0].id);
      setPostSceneId(indiaList[1].id);
    } else if (scenes.length >= 2 && !preSceneId && !postSceneId) {
      setPreSceneId(scenes[0].id);
      setPostSceneId(scenes[1].id);
    }
  }, [scenes]);

  const loadClaims = async (id: string) => {
    try {
      const res = await api.listIncidentClaims(id);
      setClaims(res.items);
    } catch {
      setClaims([]);
    }
  };

  useEffect(() => {
    if (!selectedIncidentId) {
      setClaims([]);
      setIndiaCtx(null);
      return;
    }
    loadClaims(selectedIncidentId);
  }, [selectedIncidentId, incidentDetail?.assessments?.length]);

  useEffect(() => {
    if (!selectedIncident) return;
    if (selectedIncident.location.latitude !== null && selectedIncident.location.longitude !== null) {
      api
        .queryIndiaContext({
          latitude: selectedIncident.location.latitude,
          longitude: selectedIncident.location.longitude,
        })
        .then(setIndiaCtx)
        .catch(() => setIndiaCtx(null));
    }
  }, [selectedIncident?.id]);

  const handleUploadMedia = async (ev: React.ChangeEvent<HTMLInputElement>) => {
    const file = ev.target.files?.[0];
    if (!file || !selectedIncidentId) return;
    setErrorMsg(null);
    setBusyMsg("Uploading imagery...");
    try {
      const media = await api.uploadMedia(selectedIncidentId, file);
      setBusyMsg(`Uploaded ${media.original_filename}. Running U-Net segmentation...`);
      await api.runCVAnalysis(media.id);
      await onRefreshIncident();
      setBusyMsg(null);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Media upload/segmentation failed");
      setBusyMsg(null);
    }
  };

  const handleRenderScene = async () => {
    if (!selectedSceneId) return;
    setErrorMsg(null);
    setBusyMsg(`Rendering satellite imagery (${preset})...`);
    try {
      const res = await api.renderSatelliteScene(selectedSceneId, preset, contrast, 0.0);
      onAddRasterLayer({
        id: res.product.id,
        imageUrl: res.product.image_url,
        bbox: res.product.bbox,
        label: `${selectedSceneId} · ${preset}`,
        source: preset.startsWith("s2_") ? "Sentinel-2 Optical" : "Sentinel-1 SAR",
        visible: true,
        opacity: 0.92,
      });
      setBusyMsg(null);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Imagery render failed");
      setBusyMsg(null);
    }
  };

  const handleLoadReferenceLayers = async () => {
    if (!selectedSceneId) return;
    setErrorMsg(null);
    setBusyMsg("Loading Ground Truth, JRC Permanent Water & Copernicus DEM Terrain...");
    try {
      const comp = await api.getSceneComparisonLayers(selectedSceneId);
      setTerrainInfo(comp.terrain);
      if (comp.terrain?.available && comp.terrain.hillshade_url && comp.terrain.bbox) {
        onAddRasterLayer({
          id: `dem_${selectedSceneId}`,
          imageUrl: comp.terrain.hillshade_url,
          bbox: comp.terrain.bbox,
          label: `${selectedSceneId} · Copernicus DEM Hillshade`,
          source: "Copernicus GLO-30",
          visible: true,
          opacity: 0.45,
        });
      }
      for (const rl of comp.reference_layers) {
        onAddRasterLayer({
          id: rl.product_id,
          imageUrl: rl.image_url,
          bbox: rl.bbox,
          label: `${selectedSceneId} · ${rl.label} (${rl.area_km2.toFixed(2)} km²)`,
          source: rl.kind,
          visible: rl.kind === "ground_truth_label",
          opacity: 0.65,
        });
      }
      setBusyMsg(null);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Reference layers failed");
      setBusyMsg(null);
    }
  };

  const handleSegmentScene = async () => {
    if (!selectedSceneId) return;
    setErrorMsg(null);
    setBusyMsg("Rendering satellite imagery & running U-Net Flood Segmentation...");
    try {
      try {
        const s2Base = await api.renderSatelliteScene(selectedSceneId, "s2_true_color", contrast, 0.0);
        onAddRasterLayer({
          id: s2Base.product.id,
          imageUrl: s2Base.product.image_url,
          bbox: s2Base.product.bbox,
          label: `${selectedSceneId} · Sentinel-2 Optical RGB`,
          source: "Sentinel-2 Optical",
          visible: true,
          opacity: 1.0,
        });
      } catch {
        const baseSar = await api.renderSatelliteScene(selectedSceneId, "s1_pol_diff", contrast, 0.0);
        onAddRasterLayer({
          id: baseSar.product.id,
          imageUrl: baseSar.product.image_url,
          bbox: baseSar.product.bbox,
          label: `${selectedSceneId} · SAR False Color`,
          source: "Sentinel-1 SAR",
          visible: true,
          opacity: 0.95,
        });
      }
      const res = await api.segmentSatelliteScene(selectedSceneId);
      setSegResult(res);
      onAddRasterLayer({
        id: res.product_id,
        imageUrl: res.image_url,
        bbox: res.bbox,
        label: `${selectedSceneId} · U-Net Flood Mask`,
        source: "U-Net SAR",
        visible: true,
        opacity: 0.85,
      });
      setBusyMsg(null);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "SAR segmentation failed");
      setBusyMsg(null);
    }
  };

  const handleRunAssessment = async () => {
    if (!selectedIncidentId) return;
    setErrorMsg(null);
    setBusyMsg("Executing 5-Agent Evidence-Grounded Assessment...");
    try {
      const analysisIds = (incidentDetail?.analyses ?? []).map((a) => a.id);
      const sceneIds = selectedSceneId ? [selectedSceneId] : [];
      await api.startAssessment(selectedIncidentId, analysisIds, "arm_c_multi_agent", sceneIds);
      await onRefreshIncident();
      await loadClaims(selectedIncidentId);
      setRightTab("claims");
      setBusyMsg(null);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Assessment execution failed");
      setBusyMsg(null);
    }
  };

  const handleTemporalCompare = async () => {
    if (!preSceneId || !postSceneId) return;
    setErrorMsg(null);
    setBusyMsg("Comparing Pre/Post SAR scenes...");
    try {
      const res = await api.compareSatelliteScenes(preSceneId, postSceneId, autoResample);
      setCompareResult(res);
      setBusyMsg(null);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Temporal comparison failed");
      setBusyMsg(null);
    }
  };

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
      {(errorMsg || busyMsg) && (
        <div
          className="survey-panel"
          style={{
            padding: "8px 12px",
            borderColor: errorMsg ? "var(--color-coral)" : "var(--color-cyan)",
            background: errorMsg ? "var(--color-coral-tint)" : "var(--color-cyan-tint)",
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
          }}
        >
          <span style={{ fontSize: 12 }}>{errorMsg || busyMsg}</span>
          {errorMsg && (
            <button type="button" className="btn btn-secondary" style={{ height: 24, fontSize: 11 }} onClick={() => setErrorMsg(null)}>
              Dismiss
            </button>
          )}
        </div>
      )}

      <div className="incident-intel-grid">
        {/* LEFT COLUMN: Incident Selection, India Context & Evidence Ingestion */}
        <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
          <div className="survey-panel" style={{ display: "flex", flexDirection: "column", gap: 8 }}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
              <h3 className="section-title" style={{ margin: 0 }}>Incident Context</h3>
              <button type="button" className="btn btn-secondary" style={{ height: 26, fontSize: 11 }} onClick={() => setShowNewForm((v) => !v)}>
                {showNewForm ? "Close" : "+ New"}
              </button>
            </div>

            {showNewForm && (
              <div style={{ display: "flex", flexDirection: "column", gap: 6, padding: 8, background: "var(--color-recessed)", borderRadius: 6, border: "1px solid var(--color-border)" }}>
                <input className="input-field" value={newTitle} onChange={(e) => setNewTitle(e.target.value)} placeholder="Incident title" />
                <textarea className="input-field" rows={2} value={newDesc} onChange={(e) => setNewDesc(e.target.value)} placeholder="Description" />
                <input className="input-field" value={newLabel} onChange={(e) => setNewLabel(e.target.value)} placeholder="District, State" />
                <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 6 }}>
                  <input className="input-field mono" value={newLat} onChange={(e) => setNewLat(e.target.value)} placeholder="Latitude" />
                  <input className="input-field mono" value={newLon} onChange={(e) => setNewLon(e.target.value)} placeholder="Longitude" />
                </div>
                <button
                  type="button"
                  className="btn btn-incident"
                  onClick={async () => {
                    await onCreateIncident({
                      title: newTitle,
                      hazard_type: "flood",
                      description: newDesc,
                      location: {
                        label: newLabel,
                        latitude: Number(newLat) || null,
                        longitude: Number(newLon) || null,
                        verification_status: "user_confirmed",
                      },
                    });
                    setShowNewForm(false);
                  }}
                >
                  Create Flood Incident
                </button>
              </div>
            )}

            <select
              className="input-field"
              value={selectedIncidentId ?? ""}
              onChange={(e) => onSelectIncident(e.target.value)}
            >
              <option value="">Select incident...</option>
              {incidents.map((inc) => (
                <option key={inc.id} value={inc.id}>
                  {inc.title} ({inc.location.label})
                </option>
              ))}
            </select>

            {selectedIncident && (
              <div style={{ display: "flex", flexDirection: "column", gap: 4, fontSize: 12 }}>
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                  <span className="mono" style={{ fontSize: 10.5, color: "var(--color-ink-muted)" }}>
                    {selectedIncident.id.slice(0, 8)}
                  </span>
                  <ProvenanceBadge value={selectedIncident.status} />
                </div>
                <p style={{ margin: 0, color: "var(--color-ink-secondary)", fontSize: 11.5 }}>{selectedIncident.description}</p>
                {indiaCtx && (
                  <div style={{ marginTop: 4, padding: 8, borderRadius: 6, background: "var(--color-surface-secondary)", border: "1px solid var(--color-border)", fontSize: 11 }}>
                    <strong className="mono" style={{ fontSize: 10.5, color: "var(--color-cyan-bright)" }}>INDIA GIS CONTEXT ({indiaCtx.metric_crs || "EPSG:7755"})</strong>
                    <div>States: {indiaCtx.states.join(", ") || "Outside ADM1"}</div>
                    <div>Districts: {indiaCtx.districts.join(", ") || "None intersecting"}</div>
                    <div>
                      Rivers: {indiaCtx.nearby_rivers.slice(0, 3).map((r) => `${r.name} (${r.distance_km} km)`).join(", ") || "None within buffer"}
                    </div>
                    <div>
                      Settlements: {indiaCtx.nearby_settlements.slice(0, 3).map((s) => `${s.name} (${s.distance_km} km)`).join(", ") || "None within buffer"}
                    </div>
                  </div>
                )}
              </div>
            )}
          </div>

          <div className="survey-panel" style={{ display: "flex", flexDirection: "column", gap: 8 }}>
            <h3 className="section-title" style={{ margin: 0 }}>Satellite & Imagery Analysis</h3>
            <label className="mono" style={{ fontSize: 10.5, color: "var(--color-ink-muted)" }}>Sentinel-1 Scene</label>
            <select
              className="input-field mono"
              value={selectedSceneId ?? ""}
              onChange={(e) => onSelectScene(e.target.value)}
            >
              <option value="">Select SAR scene...</option>
              {scenes.slice(0, 60).map((sc) => (
                <option key={sc.id} value={sc.id}>
                  {sc.id} ({sc.acquisition_at.slice(0, 10)})
                </option>
              ))}
            </select>

            <div style={{ display: "grid", gridTemplateColumns: "1fr 78px", gap: 6 }}>
              <select className="input-field" value={preset} onChange={(e) => setPreset(e.target.value)}>
                <option value="s2_true_color">Sentinel-2 Optical RGB</option>
                <option value="s2_false_color">Sentinel-2 NIR False Color</option>
                <option value="s2_ndwi">Sentinel-2 NDWI Water</option>
                <option value="s2_mndwi">Sentinel-2 MNDWI Water</option>
                <option value="s1_pol_diff">SAR False Color (VV/VH)</option>
                <option value="s1_vv">SAR VV Backscatter (dB)</option>
                <option value="s1_vh">SAR VH Backscatter (dB)</option>
                <option value="s1_water_thresh">SAR VH Water Threshold</option>
              </select>
              <input
                type="number"
                step={0.1}
                min={0.5}
                max={3.0}
                className="input-field mono"
                value={contrast}
                onChange={(e) => setContrast(Number(e.target.value))}
                title="Contrast"
              />
            </div>

            <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 6 }}>
              <button type="button" className="btn btn-secondary" disabled={!selectedSceneId} onClick={handleRenderScene}>
                Render Layer
              </button>
              <button type="button" className="btn btn-primary" disabled={!selectedSceneId} onClick={handleSegmentScene}>
                Run U-Net Mask
              </button>
            </div>
            <button type="button" className="btn btn-secondary" disabled={!selectedSceneId} onClick={handleLoadReferenceLayers}>
              Load DEM, JRC & Ground Truth
            </button>

            {terrainInfo?.available && (
              <div style={{ fontSize: 11, padding: 8, borderRadius: 6, background: "var(--color-surface-secondary)", border: "1px solid var(--color-border)" }}>
                <strong className="mono" style={{ fontSize: 10.5, color: "var(--color-cyan-bright)" }}>COPERNICUS DEM GLO-30</strong>
                <div className="mono">Elev: {terrainInfo.elevation_min_m}m .. {terrainInfo.elevation_max_m}m (mean {terrainInfo.elevation_mean_m}m)</div>
                <div className="mono">Mean Slope: {terrainInfo.slope_mean_deg}° (max {terrainInfo.slope_max_deg}°)</div>
              </div>
            )}

            {segResult && (
              <div style={{ fontSize: 11, padding: 8, borderRadius: 6, background: "var(--color-surface-secondary)", border: "1px solid var(--color-border)" }}>
                <div className="mono" style={{ color: "var(--color-cyan-bright)" }}>
                  Flood Area: {segResult.estimated_flood_area_km2.toFixed(3)} km²
                </div>
                <div className="mono" style={{ color: "var(--color-ink-muted)" }}>
                  Method: {segResult.area_calculation_method || "geodesic_pixel_area"} · {segResult.crs}
                </div>
                {segResult.geotiff_url && (
                  <a className="mono" style={{ color: "var(--color-cyan-bright)", fontSize: 11 }} href={segResult.geotiff_url} download>
                    Export Mask GeoTIFF ↓
                  </a>
                )}
              </div>
            )}

            <div style={{ borderTop: "1px solid var(--color-border)", paddingTop: 8, display: "flex", flexDirection: "column", gap: 6 }}>
              <label className="mono" style={{ fontSize: 10.5, color: "var(--color-ink-muted)" }}>Upload Field / Drone Image</label>
              <input type="file" accept="image/*,.tif,.tiff" onChange={handleUploadMedia} disabled={!selectedIncidentId} style={{ fontSize: 11 }} />
              <div className="mono" style={{ fontSize: 10.5, color: "var(--color-ink-secondary)" }}>
                Attached media: {incidentDetail?.media?.length ?? 0} · CV runs: {incidentDetail?.analyses?.length ?? 0}
              </div>
            </div>

            <button
              type="button"
              className="btn btn-incident"
              disabled={!selectedIncidentId}
              onClick={handleRunAssessment}
            >
              Run 5-Agent Assessment
            </button>
          </div>
        </div>

        {/* CENTRE COLUMN: Interactive Map + Temporal Change Detection */}
        <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
          <div className="survey-panel" style={{ display: "flex", flexDirection: "column", gap: 10 }}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 6 }}>
              <div>
                <h2 className="section-title" style={{ margin: 0 }}>Evidence Map Workspace</h2>
                <span className="mono" style={{ fontSize: 10.5, color: "var(--color-ink-muted)" }}>
                  Sentinel-1 SAR footprints, U-Net flood raster overlays & Indian administrative districts
                </span>
              </div>
              {rasterLayers.length > 0 && (
                <span className="badge badge-model">{rasterLayers.filter((l) => l.visible).length} raster active</span>
              )}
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
              height={460}
            />
          </div>

          <div className="survey-panel" style={{ display: "flex", flexDirection: "column", gap: 8 }}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 6 }}>
              <h3 className="section-title" style={{ margin: 0 }}>Before / After Temporal SAR Comparison</h3>
              <label style={{ fontSize: 11.5, display: "inline-flex", alignItems: "center", gap: 5 }}>
                <input type="checkbox" checked={autoResample} onChange={(e) => setAutoResample(e.target.checked)} />
                Auto-resample if grid differs
              </label>
            </div>
            <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr auto", gap: 8 }}>
              <select className="input-field mono" value={preSceneId} onChange={(e) => setPreSceneId(e.target.value)}>
                {scenes.slice(0, 60).map((s) => (
                  <option key={`pre-${s.id}`} value={s.id}>Pre: {s.id}</option>
                ))}
              </select>
              <select className="input-field mono" value={postSceneId} onChange={(e) => setPostSceneId(e.target.value)}>
                {scenes.slice(0, 60).map((s) => (
                  <option key={`post-${s.id}`} value={s.id}>Post: {s.id}</option>
                ))}
              </select>
              <button type="button" className="btn btn-secondary" onClick={handleTemporalCompare}>
                Compare Dates
              </button>
            </div>
            {compareResult && (
              <div style={{ display: "grid", gridTemplateColumns: "repeat(4, minmax(0, 1fr))", gap: 8, paddingTop: 4 }}>
                <div style={{ padding: 8, background: "var(--color-surface-secondary)", borderRadius: 4, border: "1px solid var(--color-border)" }}>
                  <div className="mono" style={{ fontSize: 10, color: "var(--color-ink-muted)" }}>PRE WATER</div>
                  <div className="mono" style={{ fontSize: 15, fontWeight: 700 }}>{compareResult.pre_water_km2.toFixed(2)} km²</div>
                </div>
                <div style={{ padding: 8, background: "var(--color-surface-secondary)", borderRadius: 4, border: "1px solid var(--color-border)" }}>
                  <div className="mono" style={{ fontSize: 10, color: "var(--color-ink-muted)" }}>POST WATER</div>
                  <div className="mono" style={{ fontSize: 15, fontWeight: 700 }}>{compareResult.post_water_km2.toFixed(2)} km²</div>
                </div>
                <div style={{ padding: 8, background: "var(--color-surface-secondary)", borderRadius: 4, border: "1px solid var(--color-border)" }}>
                  <div className="mono" style={{ fontSize: 10, color: "var(--color-ink-muted)" }}>NEW FLOOD</div>
                  <div className="mono" style={{ fontSize: 15, fontWeight: 700, color: "var(--color-accent-bright)" }}>+{compareResult.new_water_km2.toFixed(2)} km²</div>
                </div>
                <div style={{ padding: 8, background: "var(--color-surface-secondary)", borderRadius: 4, border: "1px solid var(--color-border)" }}>
                  <div className="mono" style={{ fontSize: 10, color: "var(--color-ink-muted)" }}>DELTA</div>
                  <div className="mono" style={{ fontSize: 15, fontWeight: 700 }}>{compareResult.delta_km2 >= 0 ? "+" : ""}{compareResult.delta_km2.toFixed(2)} km²</div>
                </div>
                <div className="mono" style={{ gridColumn: "1 / -1", fontSize: 10.5, color: "var(--color-ink-secondary)" }}>
                  {compareResult.caveat} {compareResult.resampled ? "· Bilinear/nearest auto-resampling applied." : ""}
                </div>
              </div>
            )}
          </div>
        </div>

        {/* RIGHT COLUMN: Claim Verification, Grounded Summary & Human Sign-Off */}
        <div className="survey-panel" style={{ display: "flex", flexDirection: "column", gap: 10 }}>
          <div style={{ display: "flex", gap: 6, borderBottom: "1px solid var(--color-border)", paddingBottom: 8 }}>
            {(
              [
                ["claims", `Claims (${claims.length})`],
                ["summary", "Summary & Plan"],
                ["review", "Review & Report"],
              ] as const
            ).map(([k, label]) => (
              <button
                key={k}
                type="button"
                className={`tab-btn ${rightTab === k ? "active" : ""}`}
                onClick={() => setRightTab(k)}
              >
                {label}
              </button>
            ))}
          </div>

          {rightTab === "claims" && (
            <ClaimVerificationPanel
              claims={claims}
              busyClaimId={busyClaimId}
              onReviewClaim={async (claimId, decision, notes, editedText) => {
                setBusyClaimId(claimId);
                try {
                  await api.reviewClaim(claimId, decision, notes, editedText);
                  if (selectedIncidentId) await loadClaims(selectedIncidentId);
                } finally {
                  setBusyClaimId(null);
                }
              }}
            />
          )}

          {rightTab === "summary" && (
            !latestAssessment ? (
              <EmptyState
                title="No Assessment Run"
                description="Click 'Run 5-Agent Assessment' on the left panel to generate evidence synthesis and response options."
              />
            ) : (
              <div style={{ display: "flex", flexDirection: "column", gap: 10, fontSize: 12 }}>
                <div>
                  <span className="mono" style={{ fontSize: 10.5, color: "var(--color-ink-muted)" }}>
                    {latestAssessment.result?.runtime_info?.ollama_used ? "LOCAL OLLAMA" : "DETERMINISTIC ENGINE"}
                  </span>
                  <p style={{ margin: "4px 0 0", lineHeight: 1.5 }}>{latestAssessment.result?.assessment?.summary}</p>
                </div>

                {(latestAssessment.result?.assessment?.conflicts ?? []).length > 0 && (
                  <div style={{ padding: 8, borderRadius: 6, background: "var(--color-coral-tint)", border: "1px solid var(--color-coral)" }}>
                    <strong className="mono" style={{ fontSize: 10.5, color: "var(--badge-danger-text)" }}>DETECTED CONFLICTS</strong>
                    <ul style={{ margin: "4px 0 0", paddingLeft: 16 }}>
                      {latestAssessment.result.assessment!.conflicts.map((c, idx) => (
                        <li key={idx}>{c}</li>
                      ))}
                    </ul>
                  </div>
                )}

                {(latestAssessment.result?.assessment?.missing_information ?? []).length > 0 && (
                  <div style={{ padding: 8, borderRadius: 6, background: "var(--color-surface-secondary)", border: "1px solid var(--color-border)" }}>
                    <strong className="mono" style={{ fontSize: 10.5, color: "var(--color-ink-muted)" }}>EXPLICIT UNKNOWNS</strong>
                    <ul style={{ margin: "4px 0 0", paddingLeft: 16, color: "var(--color-ink-secondary)" }}>
                      {latestAssessment.result.assessment!.missing_information.map((m, idx) => (
                        <li key={idx}>{m}</li>
                      ))}
                    </ul>
                  </div>
                )}

                {(latestAssessment.result?.response_plan?.options ?? []).length > 0 && (
                  <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
                    <strong className="mono" style={{ fontSize: 10.5, color: "var(--color-cyan-bright)" }}>ADVISORY RESPONSE OPTIONS</strong>
                    {latestAssessment.result.response_plan!.options.map((opt, idx) => (
                      <div key={idx} style={{ padding: 8, borderRadius: 6, background: "var(--color-surface-secondary)", border: "1px solid var(--color-border)" }}>
                        <div style={{ fontWeight: 600 }}>{opt.title} <span className="mono" style={{ fontSize: 10.5, color: "var(--color-amber)" }}>[{opt.priority}]</span></div>
                        <div style={{ fontSize: 11.5, color: "var(--color-ink-secondary)" }}>{opt.purpose}</div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )
          )}

          {rightTab === "review" && (
            !latestAssessment ? (
              <EmptyState title="Nothing to Review" description="Generate an assessment first before signing off or creating an exported report." />
            ) : (
              <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                  <span className="mono" style={{ fontSize: 11 }}>Assessment Status</span>
                  <ProvenanceBadge value={latestAssessment.human_review_status} />
                </div>
                <textarea
                  className="input-field"
                  rows={3}
                  placeholder="Human reviewer notes & verification observations..."
                  value={assessNote}
                  onChange={(e) => setAssessNote(e.target.value)}
                />
                <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 8 }}>
                  <button
                    type="button"
                    className="btn btn-secondary"
                    style={{ borderColor: "var(--color-verified)", color: "var(--badge-verified-text)" }}
                    onClick={async () => {
                      await api.reviewAssessment(latestAssessment.id, "approved", assessNote);
                      await onRefreshIncident();
                    }}
                  >
                    Approve Assessment
                  </button>
                  <button
                    type="button"
                    className="btn btn-secondary"
                    style={{ borderColor: "var(--color-coral)", color: "var(--badge-danger-text)" }}
                    onClick={async () => {
                      await api.reviewAssessment(latestAssessment.id, "rejected", assessNote);
                      await onRefreshIncident();
                    }}
                  >
                    Reject Assessment
                  </button>
                </div>

                <div style={{ borderTop: "1px solid var(--color-border)", paddingTop: 10, display: "flex", flexDirection: "column", gap: 8 }}>
                  <button
                    type="button"
                    className="btn btn-primary"
                    disabled={!selectedIncidentId}
                    onClick={async () => {
                      if (!selectedIncidentId) return;
                      const rep = await api.createReport(selectedIncidentId, latestAssessment.id);
                      setReportCreatedUrl(rep.download_url);
                      await onRefreshIncident();
                    }}
                  >
                    Generate Epistemic Report
                  </button>
                  {reportCreatedUrl && (
                    <a className="mono" style={{ fontSize: 11, color: "var(--color-cyan-bright)" }} href={reportCreatedUrl} target="_blank" rel="noreferrer">
                      Download Markdown Report ↓
                    </a>
                  )}
                  <button type="button" className="btn btn-secondary" onClick={onNavigateReports}>
                    Open All Reports & Audit Log →
                  </button>
                </div>
              </div>
            )
          )}
        </div>
      </div>
    </div>
  );
};
