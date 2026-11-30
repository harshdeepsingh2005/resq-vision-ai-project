import React, { useEffect, useRef, useState } from "react";
import * as maplibregl from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import { api, type Incident, type SatelliteScene } from "../services/api";

interface ActiveOverlay {
  imageUrl: string;
  bbox: number[]; // [lonMin, latMin, lonMax, latMax]
  label: string;
}

interface Props {
  theme: "dark" | "light";
  incidents: Incident[];
  scenes: SatelliteScene[];
  selectedIncidentId: string | null;
  selectedSceneId: string | null;
  activeOverlay: ActiveOverlay | null;
  onSelectIncident: (id: string) => void;
  onSelectScene: (id: string) => void;
  height?: number | string;
}

function buildGraticuleGeoJSON() {
  const features: Array<{ type: "Feature"; geometry: { type: "LineString"; coordinates: number[][] }; properties: Record<string, unknown> }> = [];
  for (let lon = -180; lon <= 180; lon += 30) {
    features.push({
      type: "Feature",
      geometry: { type: "LineString", coordinates: [[lon, -80], [lon, 80]] },
      properties: { lon },
    });
  }
  for (let lat = -60; lat <= 60; lat += 20) {
    features.push({
      type: "Feature",
      geometry: { type: "LineString", coordinates: [[-180, lat], [180, lat]] },
      properties: { lat },
    });
  }
  return { type: "FeatureCollection" as const, features };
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

export const GeospatialMap: React.FC<Props> = ({
  theme,
  incidents,
  scenes,
  selectedIncidentId,
  selectedSceneId,
  activeOverlay,
  onSelectIncident,
  onSelectScene,
  height = 520,
}) => {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<maplibregl.Map | null>(null);

  const [cursorCoords, setCursorCoords] = useState<[number, number] | null>(null);
  const [toolMode, setToolMode] = useState<"pan" | "measure" | "aoi">("pan");
  const [measurePts, setMeasurePts] = useState<[number, number][]>([]);
  const [aoiPts, setAoiPts] = useState<[number, number][]>([]);
  const [showScenes, setShowScenes] = useState(true);
  const [showIncidents, setShowIncidents] = useState(true);
  const [showOverlay, setShowOverlay] = useState(true);
  const [overlayOpacity, setOverlayOpacity] = useState(0.8);
  const [exportUrl, setExportUrl] = useState<string | null>(null);

  const toolModeRef = useRef(toolMode);
  toolModeRef.current = toolMode;

  useEffect(() => {
    if (!containerRef.current) return;

    const bg = theme === "dark" ? "#070A12" : "#E2E8F0";
    const gridColor = theme === "dark" ? "#1E293B" : "#CBD5E1";

    const map = new maplibregl.Map({
      container: containerRef.current,
      style: {
        version: 8,
        sources: {
          graticule: { type: "geojson", data: buildGraticuleGeoJSON() as any },
          scenes: { type: "geojson", data: { type: "FeatureCollection", features: [] } },
          incidents: { type: "geojson", data: { type: "FeatureCollection", features: [] } },
          aoi: { type: "geojson", data: { type: "FeatureCollection", features: [] } },
          measure: { type: "geojson", data: { type: "FeatureCollection", features: [] } },
        },
        layers: [
          { id: "bg", type: "background", paint: { "background-color": bg } },
          { id: "graticule-lines", type: "line", source: "graticule", paint: { "line-color": gridColor, "line-width": 1 } },
          {
            id: "scene-fills",
            type: "fill",
            source: "scenes",
            paint: { "fill-color": "#06B6D4", "fill-opacity": 0.14 },
          },
          {
            id: "scene-outlines",
            type: "line",
            source: "scenes",
            paint: { "line-color": "#22D3EE", "line-width": 1.6 },
          },
          {
            id: "aoi-fill",
            type: "fill",
            source: "aoi",
            paint: { "fill-color": "#F59E0B", "fill-opacity": 0.16 },
          },
          {
            id: "aoi-line",
            type: "line",
            source: "aoi",
            paint: { "line-color": "#F59E0B", "line-width": 2, "line-dasharray": [2, 2] },
          },
          {
            id: "measure-line",
            type: "line",
            source: "measure",
            paint: { "line-color": "#84CC16", "line-width": 2.5 },
          },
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
      center: [20, 15],
      zoom: 1.4,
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
        setAoiPts((prev) => (prev.length >= 2 ? [pt] : [...prev, pt]));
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

    mapRef.current = map;
    return () => {
      map.remove();
      mapRef.current = null;
    };
  }, [theme]);

  // Sync scenes & incidents GeoJSON
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;

    const applyData = () => {
      const sceneSrc = map.getSource("scenes") as maplibregl.GeoJSONSource | undefined;
      if (sceneSrc) {
        const features = showScenes
          ? scenes
              .filter((s) => s.bbox.length === 4 && s.footprint && (s.footprint as any).coordinates)
              .map((s) => ({
                type: "Feature",
                geometry: s.footprint,
                properties: { id: s.id, platform: s.platform, date: s.acquisition_at },
              }))
          : [];
        sceneSrc.setData({ type: "FeatureCollection", features } as any);
      }

      const incSrc = map.getSource("incidents") as maplibregl.GeoJSONSource | undefined;
      if (incSrc) {
        const features = showIncidents
          ? incidents
              .filter((i) => i.location.latitude !== null && i.location.longitude !== null)
              .map((i) => ({
                type: "Feature",
                geometry: { type: "Point", coordinates: [i.location.longitude!, i.location.latitude!] },
                properties: { id: i.id, title: i.title, hazard: i.hazard_type },
              }))
          : [];
        incSrc.setData({ type: "FeatureCollection", features } as any);
      }
    };

    if (map.isStyleLoaded()) applyData();
    else map.once("load", applyData);
  }, [scenes, incidents, showScenes, showIncidents]);

  // Sync AOI & Measure overlays
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !map.isStyleLoaded()) return;

    const aoiSrc = map.getSource("aoi") as maplibregl.GeoJSONSource | undefined;
    if (aoiSrc) {
      if (aoiPts.length === 2) {
        const minX = Math.min(aoiPts[0][0], aoiPts[1][0]);
        const maxX = Math.max(aoiPts[0][0], aoiPts[1][0]);
        const minY = Math.min(aoiPts[0][1], aoiPts[1][1]);
        const maxY = Math.max(aoiPts[0][1], aoiPts[1][1]);
        aoiSrc.setData({
          type: "FeatureCollection",
          features: [{
            type: "Feature",
            geometry: { type: "Polygon", coordinates: [[[minX, minY], [maxX, minY], [maxX, maxY], [minX, maxY], [minX, minY]]] },
            properties: {},
          }],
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
  }, [aoiPts, measurePts]);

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
  }, [selectedIncidentId, selectedSceneId]);

  // Sync active raster image overlay
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;

    const applyOverlay = () => {
      if (map.getLayer("active-raster-layer")) map.removeLayer("active-raster-layer");
      if (map.getSource("active-raster")) map.removeSource("active-raster");

      if (!activeOverlay || !showOverlay || activeOverlay.bbox.length !== 4) return;
      const [lonMin, latMin, lonMax, latMax] = activeOverlay.bbox;
      map.addSource("active-raster", {
        type: "image",
        url: activeOverlay.imageUrl,
        coordinates: [
          [lonMin, latMax],
          [lonMax, latMax],
          [lonMax, latMin],
          [lonMin, latMin],
        ],
      });
      map.addLayer({
        id: "active-raster-layer",
        type: "raster",
        source: "active-raster",
        paint: { "raster-opacity": overlayOpacity },
      });
    };

    if (map.isStyleLoaded()) applyOverlay();
    else map.once("load", applyOverlay);
  }, [activeOverlay, showOverlay, overlayOpacity]);

  const totalDistKm = measurePts.reduce((acc, pt, idx) => {
    if (idx === 0) return 0;
    return acc + haversineKm(measurePts[idx - 1], pt);
  }, 0);

  const handleExport = async () => {
    const res = await api.exportMapGeoJSON({
      type: "FeatureCollection",
      incident_id: selectedIncidentId,
      features: scenes
        .filter((s) => s.bbox.length === 4)
        .map((s) => ({ type: "Feature", geometry: s.footprint, properties: { id: s.id, date: s.acquisition_at } })),
    });
    setExportUrl(res.download_url);
  };

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
      {/* Map Toolbar */}
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 8 }}>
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
            onClick={() => {
              setToolMode("aoi");
              setAoiPts([]);
            }}
          >
            Draw AOI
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

        <div style={{ display: "flex", gap: 10, alignItems: "center", fontSize: 11.5 }}>
          <label style={{ display: "inline-flex", gap: 4, alignItems: "center" }}>
            <input type="checkbox" checked={showIncidents} onChange={(e) => setShowIncidents(e.target.checked)} />
            Incidents
          </label>
          <label style={{ display: "inline-flex", gap: 4, alignItems: "center" }}>
            <input type="checkbox" checked={showScenes} onChange={(e) => setShowScenes(e.target.checked)} />
            Sentinel-1 Scenes
          </label>
          {activeOverlay && (
            <label style={{ display: "inline-flex", gap: 6, alignItems: "center" }}>
              <input type="checkbox" checked={showOverlay} onChange={(e) => setShowOverlay(e.target.checked)} />
              Raster
              <input
                type="range"
                min={0.1}
                max={1}
                step={0.1}
                value={overlayOpacity}
                onChange={(e) => setOverlayOpacity(Number(e.target.value))}
                style={{ width: 64 }}
              />
            </label>
          )}
        </div>
      </div>

      {/* MapLibre Canvas */}
      <div style={{ position: "relative", height, border: "1px solid var(--color-border)", borderRadius: 8, overflow: "hidden" }}>
        <div ref={containerRef} style={{ width: "100%", height: "100%" }} />
        <div
          className="mono"
          style={{
            position: "absolute",
            bottom: 8,
            left: 8,
            background: "var(--header-bg)",
            border: "1px solid var(--color-border)",
            borderRadius: 4,
            padding: "3px 8px",
            fontSize: 11,
            color: "var(--color-ink-secondary)",
            pointerEvents: "none",
          }}
        >
          CRS: EPSG:4326 · Offline Vector/Raster ·{" "}
          {cursorCoords ? `Lon ${cursorCoords[0]}, Lat ${cursorCoords[1]}` : "Hover map for coords"}
        </div>
      </div>
    </div>
  );
};
