import React, { useEffect, useRef, useState } from "react";
import * as maplibregl from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import { api, type Incident, type SatelliteScene } from "../services/api";

export interface RasterOverlayItem {
  id: string;
  imageUrl: string;
  bbox: number[]; // [lonMin, latMin, lonMax, latMax]
  label: string;
  source: string;
  visible: boolean;
  opacity: number;
}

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
  onAoiBboxChange?: (bbox: number[] | null) => void;
  height?: number | string;
}

function haversineKm(a: [number, number], b: [number, number]): number {
  const R = 6371;
  const dLat = ((b[1] - a[1]) * Math.PI) / 180;
  const dLon = ((b[0] - a[0]) * Math.PI) / 180;
  const lat1 = (a[1] * Math.PI) / 180;
  const lat2 = (b[1] * Math.PI) / 180;
  const x = Math.sin(dLat / 2) ** 2 + Math.cos(lat1) * Math.cos(lat2) * Math.sin(dLon / 2) ** 2;
  return 2 * R * Math.atan2(Math.sqrt(x), Math.sqrt(1 - x));
}

function polygonAreaAndPerimeter(pts: [number, number][]): { areaKm2: number; perimeterKm: number } {
  if (pts.length < 2) return { areaKm2: 0, perimeterKm: 0 };
  let perimeter = 0;
  for (let i = 1; i < pts.length; i++) {
    perimeter += haversineKm(pts[i - 1], pts[i]);
  }
  if (pts.length < 3) return { areaKm2: 0, perimeterKm: perimeter };
  perimeter += haversineKm(pts[pts.length - 1], pts[0]);

  const meanLat = pts.reduce((s, p) => s + p[1], 0) / pts.length;
  const kmLat = 111.32;
  const kmLon = 111.32 * Math.cos((meanLat * Math.PI) / 180);
  const xy = pts.map(([lon, lat]) => [lon * kmLon, lat * kmLat]);
  let area = 0;
  for (let i = 0; i < xy.length; i++) {
    const [x1, y1] = xy[i];
    const [x2, y2] = xy[(i + 1) % xy.length];
    area += x1 * y2 - x2 * y1;
  }
  return { areaKm2: Math.abs(area) / 2, perimeterKm: perimeter };
}

export const GeospatialMap: React.FC<Props> = ({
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
  onAoiBboxChange,
  height = 500,
}) => {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<maplibregl.Map | null>(null);
  const mapLoadedRef = useRef(false);
  const loadedRasterIdsRef = useRef<string[]>([]);

  const [cursorCoords, setCursorCoords] = useState<[number, number] | null>(null);
  const [toolMode, setToolMode] = useState<"pan" | "measure" | "aoi">("pan");
  const [measurePts, setMeasurePts] = useState<[number, number][]>([]);
  const [aoiPts, setAoiPts] = useState<[number, number][]>(() => {
    try {
      const saved = localStorage.getItem("resq_aoi_pts");
      return saved ? JSON.parse(saved) : [];
    } catch {
      return [];
    }
  });
  const [aoiClosed, setAoiClosed] = useState(false);

  const [layerVis, setLayerVis] = useState({
    land: true,
    countries: true,
    lakes: true,
    rivers: true,
    scenes: true,
    incidents: true,
  });
  const [layerPanelOpen, setLayerPanelOpen] = useState(false);
  const [exportUrl, setExportUrl] = useState<string | null>(null);

  const toolModeRef = useRef(toolMode);
  toolModeRef.current = toolMode;

  useEffect(() => {
    try {
      localStorage.setItem("resq_aoi_pts", JSON.stringify(aoiPts));
    } catch {
      // ignore storage errors
    }
    if (onAoiBboxChange) {
      if (aoiPts.length >= 3) {
        const xs = aoiPts.map((p) => p[0]);
        const ys = aoiPts.map((p) => p[1]);
        onAoiBboxChange([Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)]);
      } else {
        onAoiBboxChange(null);
      }
    }
  }, [aoiPts]);

  // Initialize MapLibre ONCE (never destroy on theme change!)
  useEffect(() => {
    if (!containerRef.current) return;

    const map = new maplibregl.Map({
      container: containerRef.current,
      style: {
        version: 8,
        sources: {
          ne_land: { type: "geojson", data: "/geo/ne_110m_land.geojson" },
          ne_countries: { type: "geojson", data: "/geo/ne_110m_countries.geojson" },
          ne_lakes: { type: "geojson", data: "/geo/ne_110m_lakes.geojson" },
          ne_rivers: { type: "geojson", data: "/geo/ne_110m_rivers.geojson" },
          scenes: { type: "geojson", data: { type: "FeatureCollection", features: [] } },
          incidents: { type: "geojson", data: { type: "FeatureCollection", features: [] } },
          aoi: { type: "geojson", data: { type: "FeatureCollection", features: [] } },
          measure: { type: "geojson", data: { type: "FeatureCollection", features: [] } },
        },
        layers: [
          { id: "bg", type: "background", paint: { "background-color": "#06101E" } },
          { id: "base-land", type: "fill", source: "ne_land", paint: { "fill-color": "#111A2B" } },
          { id: "base-lakes", type: "fill", source: "ne_lakes", paint: { "fill-color": "#092338" } },
          { id: "base-rivers", type: "line", source: "ne_rivers", paint: { "line-color": "#164E63", "line-width": 1 } },
          { id: "base-countries", type: "line", source: "ne_countries", paint: { "line-color": "#263449", "line-width": 1 } },
          { id: "scene-fills", type: "fill", source: "scenes", paint: { "fill-color": "#06B6D4", "fill-opacity": 0.16 } },
          { id: "scene-outlines", type: "line", source: "scenes", paint: { "line-color": "#22D3EE", "line-width": 1.6 } },
          { id: "aoi-fill", type: "fill", source: "aoi", paint: { "fill-color": "#F59E0B", "fill-opacity": 0.18 } },
          { id: "aoi-line", type: "line", source: "aoi", paint: { "line-color": "#F59E0B", "line-width": 2 } },
          { id: "measure-line", type: "line", source: "measure", paint: { "line-color": "#84CC16", "line-width": 2.5 } },
          {
            id: "incident-points",
            type: "circle",
            source: "incidents",
            paint: {
              "circle-radius": 7,
              "circle-color": "#FF4D6D",
              "circle-stroke-width": 2,
              "circle-stroke-color": "#FFFFFF",
            },
          },
        ],
      },
      center: [15, 18],
      zoom: 1.5,
      attributionControl: false,
    });

    map.addControl(new maplibregl.NavigationControl(), "top-right");
    map.addControl(new maplibregl.ScaleControl({ unit: "metric" }), "bottom-right");
    map.addControl(new maplibregl.FullscreenControl(), "top-right");

    map.on("mousemove", (e: maplibregl.MapMouseEvent) => {
      setCursorCoords([Number(e.lngLat.lng.toFixed(5)), Number(e.lngLat.lat.toFixed(5))]);
    });

    map.on("click", (e: maplibregl.MapMouseEvent) => {
      const pt: [number, number] = [e.lngLat.lng, e.lngLat.lat];
      if (toolModeRef.current === "measure") {
        setMeasurePts((prev) => [...prev, pt]);
        return;
      }
      if (toolModeRef.current === "aoi") {
        setAoiClosed(false);
        setAoiPts((prev) => [...prev, pt]);
        return;
      }
      const incHits = map.queryRenderedFeatures(e.point, { layers: ["incident-points"] });
      if (incHits.length > 0 && incHits[0].properties?.id) {
        onSelectIncident(String(incHits[0].properties.id));
        return;
      }
      const sceneHits = map.queryRenderedFeatures(e.point, { layers: ["scene-fills"] });
      if (sceneHits.length > 0 && sceneHits[0].properties?.id) {
        onSelectScene(String(sceneHits[0].properties.id));
      }
    });

    map.on("load", () => {
      mapLoadedRef.current = true;
    });

    map.on("error", (e: maplibregl.ErrorEvent) => {
      console.error("MapLibre error:", e?.error ?? e);
    });

    const ro = new ResizeObserver(() => map.resize());
    ro.observe(containerRef.current);

    mapRef.current = map;
    return () => {
      mapLoadedRef.current = false;
      ro.disconnect();
      map.remove();
      mapRef.current = null;
    };
  }, []);

  // Theme updates in-place (preserves all layers, bounds, AOI, and measurements!)
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    const applyTheme = () => {
      const dark = theme === "dark";
      map.setPaintProperty("bg", "background-color", dark ? "#050911" : "#CBD5E1");
      map.setPaintProperty("base-land", "fill-color", dark ? "#101827" : "#F8FAFC");
      map.setPaintProperty("base-lakes", "fill-color", dark ? "#0B253A" : "#BAE6FD");
      map.setPaintProperty("base-rivers", "line-color", dark ? "#155E75" : "#38BDF8");
      map.setPaintProperty("base-countries", "line-color", dark ? "#263449" : "#94A3B8");
    };
    if (mapLoadedRef.current || map.isStyleLoaded()) applyTheme();
    else map.once("load", applyTheme);
  }, [theme]);

  // Layer visibility sync
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    const syncVis = () => {
      map.setLayoutProperty("base-land", "visibility", layerVis.land ? "visible" : "none");
      map.setLayoutProperty("base-lakes", "visibility", layerVis.lakes ? "visible" : "none");
      map.setLayoutProperty("base-rivers", "visibility", layerVis.rivers ? "visible" : "none");
      map.setLayoutProperty("base-countries", "visibility", layerVis.countries ? "visible" : "none");
      map.setLayoutProperty("scene-fills", "visibility", layerVis.scenes ? "visible" : "none");
      map.setLayoutProperty("scene-outlines", "visibility", layerVis.scenes ? "visible" : "none");
      map.setLayoutProperty("incident-points", "visibility", layerVis.incidents ? "visible" : "none");
    };
    if (mapLoadedRef.current || map.isStyleLoaded()) syncVis();
    else map.once("load", syncVis);
  }, [layerVis]);

  // Sync scenes & incidents GeoJSON
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;

    const applyData = () => {
      const sceneSrc = map.getSource("scenes") as maplibregl.GeoJSONSource | undefined;
      if (sceneSrc) {
        const features = scenes
          .filter((s) => s.bbox.length === 4 && s.footprint && (s.footprint as any).coordinates)
          .map((s) => ({
            type: "Feature",
            geometry: s.footprint,
            properties: { id: s.id, platform: s.platform, date: s.acquisition_at },
          }));
        sceneSrc.setData({ type: "FeatureCollection", features } as any);
      }

      const incSrc = map.getSource("incidents") as maplibregl.GeoJSONSource | undefined;
      if (incSrc) {
        const features = incidents
          .filter((i) => i.location.latitude !== null && i.location.longitude !== null)
          .map((i) => ({
            type: "Feature",
            geometry: { type: "Point", coordinates: [i.location.longitude!, i.location.latitude!] },
            properties: { id: i.id, title: i.title, hazard: i.hazard_type },
          }));
        incSrc.setData({ type: "FeatureCollection", features } as any);
      }
    };

    if (mapLoadedRef.current || map.isStyleLoaded()) applyData();
    else map.once("load", applyData);
  }, [scenes, incidents]);

  // Sync multi-vertex AOI & Measure overlays
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;

    const syncOverlays = () => {
      const aoiSrc = map.getSource("aoi") as maplibregl.GeoJSONSource | undefined;
      if (aoiSrc) {
        if (aoiPts.length >= 3) {
          const ring = [...aoiPts, aoiPts[0]];
          aoiSrc.setData({
            type: "FeatureCollection",
            features: [{ type: "Feature", geometry: { type: "Polygon", coordinates: [ring] }, properties: {} }],
          });
        } else if (aoiPts.length === 2) {
          aoiSrc.setData({
            type: "FeatureCollection",
            features: [{ type: "Feature", geometry: { type: "LineString", coordinates: aoiPts }, properties: {} }],
          });
        } else {
          aoiSrc.setData({ type: "FeatureCollection", features: [] });
        }
      }

      const mSrc = map.getSource("measure") as maplibregl.GeoJSONSource | undefined;
      if (mSrc) {
        mSrc.setData({
          type: "FeatureCollection",
          features: measurePts.length >= 2
            ? [{ type: "Feature", geometry: { type: "LineString", coordinates: measurePts }, properties: {} }]
            : [],
        });
      }
    };

    if (mapLoadedRef.current || map.isStyleLoaded()) syncOverlays();
    else map.once("load", syncOverlays);
  }, [aoiPts, aoiClosed, measurePts]);

  // Zoom to selected incident or scene
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    if (selectedSceneId) {
      const s = scenes.find((x) => x.id === selectedSceneId);
      if (s && s.bbox.length === 4) {
        map.fitBounds([[s.bbox[0], s.bbox[1]], [s.bbox[2], s.bbox[3]]], { padding: 48, duration: 500 });
        return;
      }
    }
    if (selectedIncidentId) {
      const inc = incidents.find((x) => x.id === selectedIncidentId);
      if (inc && inc.location.latitude !== null && inc.location.longitude !== null) {
        map.flyTo({ center: [inc.location.longitude, inc.location.latitude], zoom: 11, duration: 500 });
      }
    }
  }, [selectedIncidentId, selectedSceneId, scenes, incidents]);

  // Sync multiple independent raster layers
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;

    const syncRasters = () => {
      for (const oldId of loadedRasterIdsRef.current) {
        if (map.getLayer(`raster-layer-${oldId}`)) map.removeLayer(`raster-layer-${oldId}`);
        if (map.getSource(`raster-src-${oldId}`)) map.removeSource(`raster-src-${oldId}`);
      }
      loadedRasterIdsRef.current = [];

      for (const layer of rasterLayers) {
        if (!layer.visible || layer.bbox.length !== 4) continue;
        const [lonMin, latMin, lonMax, latMax] = layer.bbox;
        map.addSource(`raster-src-${layer.id}`, {
          type: "image",
          url: layer.imageUrl,
          coordinates: [
            [lonMin, latMax],
            [lonMax, latMax],
            [lonMax, latMin],
            [lonMin, latMin],
          ],
        });
        map.addLayer(
          {
            id: `raster-layer-${layer.id}`,
            type: "raster",
            source: `raster-src-${layer.id}`,
            paint: { "raster-opacity": layer.opacity },
          },
          "scene-fills"
        );
        loadedRasterIdsRef.current.push(layer.id);
      }
    };

    if (mapLoadedRef.current || map.isStyleLoaded()) syncRasters();
    else map.once("load", syncRasters);
  }, [rasterLayers]);

  const totalDistKm = measurePts.reduce((acc, pt, idx) => (idx === 0 ? 0 : acc + haversineKm(measurePts[idx - 1], pt)), 0);
  const aoiStats = polygonAreaAndPerimeter(aoiPts);

  const handleExport = async () => {
    const features: Array<Record<string, unknown>> = [
      ...scenes
        .filter((s) => s.bbox.length === 4)
        .map((s) => ({ type: "Feature", geometry: s.footprint, properties: { kind: "satellite_scene", id: s.id, date: s.acquisition_at } })),
      ...incidents
        .filter((i) => i.location.latitude !== null && i.location.longitude !== null)
        .map((i) => ({
          type: "Feature",
          geometry: { type: "Point", coordinates: [i.location.longitude!, i.location.latitude!] },
          properties: { kind: "incident", id: i.id, title: i.title },
        })),
    ];
    if (aoiPts.length >= 3) {
      features.push({
        type: "Feature",
        geometry: { type: "Polygon", coordinates: [[...aoiPts, aoiPts[0]]] },
        properties: { kind: "user_aoi", area_km2: Number(aoiStats.areaKm2.toFixed(3)), perimeter_km: Number(aoiStats.perimeterKm.toFixed(3)) },
      });
    }
    if (measurePts.length >= 2) {
      features.push({
        type: "Feature",
        geometry: { type: "LineString", coordinates: measurePts },
        properties: { kind: "measurement", distance_km: Number(totalDistKm.toFixed(3)) },
      });
    }
    const res = await api.exportMapGeoJSON({ type: "FeatureCollection", incident_id: selectedIncidentId, features });
    setExportUrl(res.download_url);
  };

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 6 }}>
        <div style={{ display: "flex", gap: 6, flexWrap: "wrap", alignItems: "center" }}>
          <button className={`btn ${toolMode === "pan" ? "btn-primary" : "btn-secondary"}`} style={{ height: 28 }} onClick={() => setToolMode("pan")}>
            Pan / Identify
          </button>
          <button
            className={`btn ${toolMode === "measure" ? "btn-primary" : "btn-secondary"}`}
            style={{ height: 28 }}
            onClick={() => {
              setToolMode("measure");
              setMeasurePts([]);
            }}
          >
            Measure ({totalDistKm.toFixed(2)} km)
          </button>
          <button
            className={`btn ${toolMode === "aoi" ? "btn-primary" : "btn-secondary"}`}
            style={{ height: 28 }}
            onClick={() => setToolMode("aoi")}
          >
            Draw AOI ({aoiPts.length} pts)
          </button>
          {aoiPts.length > 0 && (
            <>
              <button className="btn btn-secondary" style={{ height: 28 }} onClick={() => setAoiPts((p) => p.slice(0, -1))}>
                Undo Vertex
              </button>
              <button className="btn btn-secondary" style={{ height: 28 }} onClick={() => setAoiPts([])}>
                Clear AOI
              </button>
            </>
          )}
          <button className="btn btn-secondary" style={{ height: 28 }} onClick={() => setLayerPanelOpen((v) => !v)}>
            Layers ({rasterLayers.filter((l) => l.visible).length} raster)
          </button>
          <button className="btn btn-secondary" style={{ height: 28 }} onClick={handleExport}>
            Export GeoJSON
          </button>
          {exportUrl && (
            <a className="mono" style={{ fontSize: 11, color: "var(--color-cyan-bright)" }} href={exportUrl} download>
              Download Ready
            </a>
          )}
        </div>
      </div>

      {layerPanelOpen && (
        <div className="survey-panel" style={{ padding: 10, fontSize: 12, display: "flex", flexDirection: "column", gap: 8 }}>
          <div style={{ display: "flex", gap: 12, flexWrap: "wrap" }}>
            <strong className="mono" style={{ fontSize: 11 }}>Base Geography (Natural Earth 1:110m):</strong>
            {(["land", "countries", "lakes", "rivers", "scenes", "incidents"] as const).map((k) => (
              <label key={k} style={{ display: "inline-flex", gap: 4, alignItems: "center" }}>
                <input type="checkbox" checked={layerVis[k]} onChange={(e) => setLayerVis((p) => ({ ...p, [k]: e.target.checked }))} />
                {k}
              </label>
            ))}
          </div>
          {rasterLayers.length > 0 && (
            <div style={{ display: "flex", flexDirection: "column", gap: 4, borderTop: "1px solid var(--color-border)", paddingTop: 6 }}>
              <strong className="mono" style={{ fontSize: 11 }}>Active Raster Layers:</strong>
              {rasterLayers.map((rl) => (
                <div key={rl.id} style={{ display: "flex", alignItems: "center", gap: 10 }}>
                  <input type="checkbox" checked={rl.visible} onChange={() => onToggleRasterLayer(rl.id)} />
                  <span className="mono" style={{ fontSize: 11, flex: 1 }}>{rl.label} ({rl.source})</span>
                  <input
                    type="range"
                    min={0.1}
                    max={1}
                    step={0.1}
                    value={rl.opacity}
                    onChange={(e) => onChangeRasterOpacity(rl.id, Number(e.target.value))}
                    style={{ width: 80 }}
                  />
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      <div style={{ position: "relative", height, background: "var(--map-frame-bg)", border: "1px solid var(--color-border)", borderRadius: 6, overflow: "hidden" }}>
        <div ref={containerRef} style={{ width: "100%", height: "100%" }} />
        <div
          className="mono"
          style={{
            position: "absolute",
            bottom: 8,
            left: 8,
            background: "var(--header-bg)",
            border: "1px solid var(--color-border-strong)",
            borderRadius: 4,
            padding: "4px 9px",
            fontSize: 10.5,
            color: "var(--color-ink-secondary)",
            pointerEvents: "none",
          }}
        >
          CRS: EPSG:4326 · Offline Natural Earth 1:110m ·{" "}
          {cursorCoords ? `Lon ${cursorCoords[0]}, Lat ${cursorCoords[1]}` : "Hover map for coords"}
          {aoiPts.length >= 3 ? ` · AOI: ${aoiStats.areaKm2.toFixed(1)} km² (${aoiStats.perimeterKm.toFixed(1)} km)` : ""}
        </div>
      </div>
    </div>
  );
};
