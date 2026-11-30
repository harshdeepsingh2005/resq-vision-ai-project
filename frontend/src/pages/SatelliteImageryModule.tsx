import React, { useEffect, useState } from "react";
import { ProvenanceBadge } from "../components/ProvenanceBadge";
import { api, type SatelliteScene } from "../services/api";

interface Props {
  scenes: SatelliteScene[];
  selectedSceneId: string | null;
  onSelectScene: (id: string) => void;
  onOverlayToMap: (overlay: { imageUrl: string; bbox: number[]; label: string }) => void;
  onError: (msg: string) => void;
}

export const SatelliteImageryModule: React.FC<Props> = ({
  scenes,
  selectedSceneId,
  onSelectScene,
  onOverlayToMap,
  onError,
}) => {
  const [search, setSearch] = useState("");
  const [preset, setPreset] = useState("s1_vv");
  const [contrast, setContrast] = useState(1.2);
  const [brightness, setBrightness] = useState(0.0);
  const [leftImg, setLeftImg] = useState<string | null>(null);
  const [rightImg, setRightImg] = useState<string | null>(null);
  const [swipePct, setSwipePct] = useState(50);
  const [segSummary, setSegSummary] = useState<{ areaKm2: number; digest: string; state: string; geotiffUrl?: string } | null>(null);
  const [providers, setProviders] = useState<Array<{ provider_id: string; platform: string; sensor: string; offline_ready: boolean; notes: string }>>([]);
  const [comparePre, setComparePre] = useState("");
  const [comparePost, setComparePost] = useState("");
  const [compareResult, setCompareResult] = useState<{ delta_km2: number; new_water_km2: number; receded_water_km2: number; caveat: string } | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api
      .listSatelliteProviders()
      .then((r) => setProviders(r.items))
      .catch((err) => onError(err instanceof Error ? err.message : "Failed to load satellite providers."));
  }, []);

  const filtered = scenes.filter(
    (s) =>
      s.id.toLowerCase().includes(search.toLowerCase()) ||
      String(s.metadata?.event_location ?? "").toLowerCase().includes(search.toLowerCase())
  );
  const activeScene = scenes.find((s) => s.id === selectedSceneId) ?? filtered[0] ?? null;

  const handleRender = async (targetPreset: string) => {
    if (!activeScene) return;
    setBusy(true);
    try {
      const res = await api.renderSatelliteScene(activeScene.id, targetPreset, contrast, brightness);
      setLeftImg(res.product.image_url);
      onOverlayToMap({
        imageUrl: res.product.image_url,
        bbox: res.product.bbox,
        label: `${activeScene.id} (${targetPreset})`,
      });
    } catch (err) {
      onError(err instanceof Error ? err.message : "Failed to render raster.");
    } finally {
      setBusy(false);
    }
  };

  const handleSegmentUNet = async () => {
    if (!activeScene) return;
    setBusy(true);
    try {
      const res = await api.segmentSatelliteScene(activeScene.id);
      setRightImg(res.image_url);
      setSegSummary({
        areaKm2: res.estimated_flood_area_km2,
        digest: res.prediction.model?.weights_digest ?? "unknown",
        state: res.prediction.model?.maturity_state ?? "evaluated",
        geotiffUrl: res.geotiff_url,
      });
      onOverlayToMap({
        imageUrl: res.image_url,
        bbox: res.bbox,
        label: `${activeScene.id} (U-Net Flood Mask)`,
      });
    } catch (err) {
      onError(err instanceof Error ? err.message : "Failed to run U-Net segmentation.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div>
      <h2 className="page-title">Satellite Imagery &amp; Catalogue</h2>
      <p className="page-subtitle">
        Local Sentinel-1 SAR scene catalogue from Sen1Floods11 (`446` chips available offline; indexed sample below). Render VV/VH/change rasters, run evaluated U-Net flood segmentation, and swipe-compare before/after masks.
      </p>

      <div className="workspace-3col">
        {/* Left: Scene Catalogue */}
        <aside className="survey-panel" style={{ maxHeight: 620, overflowY: "auto" }}>
          <h3 className="section-title">Scene Catalogue ({filtered.length})</h3>
          <input
            className="input"
            style={{ marginBottom: 10 }}
            placeholder="Filter by event/chip ID..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
          <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
            {filtered.map((s) => (
              <button
                key={s.id}
                type="button"
                onClick={() => {
                  onSelectScene(s.id);
                  setLeftImg(null);
                  setRightImg(null);
                  setSegSummary(null);
                }}
                style={{
                  textAlign: "left",
                  padding: "8px 10px",
                  borderRadius: 6,
                  border: activeScene?.id === s.id ? "1px solid var(--color-cyan)" : "1px solid var(--color-border)",
                  background: activeScene?.id === s.id ? "var(--color-cyan-tint)" : "var(--color-recessed)",
                  color: "var(--color-ink-primary)",
                  cursor: "pointer",
                }}
              >
                <div className="mono" style={{ fontSize: 11.5, fontWeight: 600 }}>{s.id}</div>
                <div className="mono" style={{ fontSize: 10.5, color: "var(--color-ink-secondary)" }}>
                  {s.platform} · {s.acquisition_at} · {s.bands.join("/")}
                </div>
              </button>
            ))}
          </div>
        </aside>

        {/* Centre: Raster & Swipe Viewer */}
        <section className="survey-panel">
          {!activeScene ? (
            <p style={{ margin: 0, color: "var(--color-ink-secondary)" }}>No satellite scenes indexed.</p>
          ) : (
            <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 8 }}>
                <div>
                  <strong className="mono">{activeScene.id}</strong>
                  <div className="mono" style={{ fontSize: 11, color: "var(--color-ink-secondary)" }}>
                    {activeScene.provider} · {activeScene.processing_level} · {activeScene.resolution_m}m · {activeScene.crs}
                  </div>
                </div>
                <div style={{ display: "flex", gap: 6 }}>
                  <ProvenanceBadge value={activeScene.status} />
                  <ProvenanceBadge value={activeScene.qc_status} />
                </div>
              </div>

              {/* Controls */}
              <div style={{ display: "flex", gap: 8, flexWrap: "wrap", alignItems: "center" }}>
                <select className="select" style={{ maxWidth: 210 }} value={preset} onChange={(e) => setPreset(e.target.value)}>
                  <option value="s1_vv">Sentinel-1 VV Backscatter</option>
                  <option value="s1_vh">Sentinel-1 VH Backscatter</option>
                  <option value="s1_pol_diff">SAR VV-VH Dual-Pol Diff</option>
                  <option value="s1_water_thresh">VH Threshold Water Mask</option>
                </select>
                <button className="btn btn-secondary" disabled={busy} onClick={() => handleRender(preset)}>
                  Render Base Raster
                </button>
                <button className="btn btn-primary" disabled={busy} onClick={handleSegmentUNet}>
                  Run U-Net Flood Mask
                </button>
              </div>

              <div style={{ display: "flex", gap: 16, flexWrap: "wrap", fontSize: 12 }}>
                <label style={{ display: "inline-flex", gap: 6, alignItems: "center" }}>
                  Contrast ({contrast.toFixed(1)})
                  <input type="range" min={0.4} max={2.5} step={0.1} value={contrast} onChange={(e) => setContrast(Number(e.target.value))} />
                </label>
                <label style={{ display: "inline-flex", gap: 6, alignItems: "center" }}>
                  Brightness ({brightness.toFixed(1)})
                  <input type="range" min={-0.4} max={0.4} step={0.05} value={brightness} onChange={(e) => setBrightness(Number(e.target.value))} />
                </label>
              </div>

              {/* Swipe Comparison Viewport */}
              <div
                style={{
                  position: "relative",
                  height: 380,
                  background: "var(--color-recessed)",
                  border: "1px solid var(--color-border)",
                  borderRadius: 6,
                  overflow: "hidden",
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "center",
                }}
              >
                {!leftImg && !rightImg ? (
                  <span style={{ color: "var(--color-ink-secondary)", fontSize: 13 }}>
                    Click <strong>Render Base Raster</strong> or <strong>Run U-Net Flood Mask</strong> to inspect this GeoTIFF.
                  </span>
                ) : (
                  <>
                    {leftImg && (
                      <img src={leftImg} alt="Base SAR raster" style={{ position: "absolute", inset: 0, width: "100%", height: "100%", objectFit: "contain" }} />
                    )}
                    {rightImg && (
                      <img
                        src={rightImg}
                        alt="U-Net flood mask"
                        style={{
                          position: "absolute",
                          inset: 0,
                          width: "100%",
                          height: "100%",
                          objectFit: "contain",
                          clipPath: leftImg ? `inset(0 0 0 ${swipePct}%)` : undefined,
                        }}
                      />
                    )}
                  </>
                )}
              </div>

              {leftImg && rightImg && (
                <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
                  <span className="mono" style={{ fontSize: 11 }}>Base Raster</span>
                  <input type="range" min={0} max={100} value={swipePct} onChange={(e) => setSwipePct(Number(e.target.value))} style={{ flex: 1 }} />
                  <span className="mono" style={{ fontSize: 11 }}>U-Net Flood Mask ({swipePct}%)</span>
                </div>
              )}
            </div>
          )}
        </section>

        {/* Right: Metadata & Provenance */}
        <aside className="survey-panel">
          <h3 className="section-title">Scene Provenance</h3>
          {activeScene && (
            <div className="mono" style={{ fontSize: 11, color: "var(--color-ink-secondary)", display: "flex", flexDirection: "column", gap: 6 }}>
              <div>dataset: {activeScene.dataset_id}</div>
              <div>sensor: {activeScene.sensor}</div>
              <div>orbit: {String(activeScene.metadata?.orbit ?? "N/A")}</div>
              <div>vh_thresh: {String(activeScene.metadata?.vh_thresh_db ?? "N/A")} dB</div>
              <div>checksum: {activeScene.checksum}</div>
              <div>bbox: {JSON.stringify(activeScene.bbox)}</div>
            </div>
          )}

          {segSummary && (
            <div style={{ marginTop: 16, paddingTop: 12, borderTop: "1px solid var(--color-border)" }}>
              <h4 className="section-title">U-Net Segmentation Output</h4>
              <div style={{ marginBottom: 6 }}>
                <ProvenanceBadge value={segSummary.state} />
              </div>
              <div className="mono" style={{ fontSize: 11.5 }}>
                <div>est_flood_area: <strong>{segSummary.areaKm2} km²</strong></div>
                <div>checkpoint: {segSummary.digest}</div>
              </div>
              {segSummary.geotiffUrl && (
                <a className="btn btn-secondary" style={{ height: 28, marginTop: 8 }} href={segSummary.geotiffUrl} download>
                  Export GeoTIFF Mask
                </a>
              )}
            </div>
          )}

          <div style={{ marginTop: 16, paddingTop: 12, borderTop: "1px solid var(--color-border)" }}>
            <h4 className="section-title">Temporal Comparison</h4>
            <div className="field-group">
              <label className="field-label">Pre-Event Scene</label>
              <select className="select" value={comparePre} onChange={(e) => setComparePre(e.target.value)}>
                <option value="">Select scene...</option>
                {scenes.map((s) => <option key={s.id} value={s.id}>{s.id}</option>)}
              </select>
            </div>
            <div className="field-group">
              <label className="field-label">Post-Event Scene</label>
              <select className="select" value={comparePost} onChange={(e) => setComparePost(e.target.value)}>
                <option value="">Select scene...</option>
                {scenes.map((s) => <option key={s.id} value={s.id}>{s.id}</option>)}
              </select>
            </div>
            <button
              className="btn btn-secondary"
              style={{ height: 28 }}
              disabled={!comparePre || !comparePost}
              onClick={async () => {
                try {
                  const res = await api.compareSatelliteScenes(comparePre, comparePost);
                  setCompareResult(res);
                } catch (err) {
                  onError(err instanceof Error ? err.message : "Comparison failed.");
                }
              }}
            >
              Compare Dates
            </button>
            {compareResult && (
              <div className="mono" style={{ fontSize: 11, marginTop: 8 }}>
                <div>delta: {compareResult.delta_km2} km²</div>
                <div>new_water: {compareResult.new_water_km2} km²</div>
                <div>receded: {compareResult.receded_water_km2} km²</div>
              </div>
            )}
          </div>
        </aside>
      </div>

      {providers.length > 0 && (
        <div className="survey-panel" style={{ marginTop: 14 }}>
          <h3 className="section-title">Multi-Satellite Provider Adapters</h3>
          <table className="survey-table">
            <thead>
              <tr>
                <th>Platform</th>
                <th>Sensor</th>
                <th>Offline Ready</th>
                <th>Notes</th>
              </tr>
            </thead>
            <tbody>
              {providers.map((p) => (
                <tr key={p.provider_id}>
                  <td><strong>{p.platform}</strong></td>
                  <td className="mono">{p.sensor}</td>
                  <td><ProvenanceBadge value={p.offline_ready ? "ready" : "awaiting_local_data"} /></td>
                  <td style={{ color: "var(--color-ink-secondary)" }}>{p.notes}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
};

