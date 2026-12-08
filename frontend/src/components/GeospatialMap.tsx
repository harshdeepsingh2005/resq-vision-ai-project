import React, { useEffect, useMemo, useRef, useState } from "react";
import * as maplibregl from "maplibre-gl";
import maplibreWorkerUrl from "maplibre-gl/dist/maplibre-gl-worker.mjs?url";
import "maplibre-gl/dist/maplibre-gl.css";
import { MapboxOverlay } from "@deck.gl/mapbox";
import { ScatterplotLayer } from "@deck.gl/layers";
import { api, type Incident, type SatelliteScene } from "../services/api";

// Ensure Vite dev and production builds resolve MapLibre's bundled worker asset offline.
maplibregl.setWorkerUrl(maplibreWorkerUrl);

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
  focusBbox?: number[] | null;
  onPointSelect?: (lat: number, lon: number) => void;
  initialCenter?: [number, number];
  initialZoom?: number;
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

type GeoFeatureCollection = { features?: Array<{ geometry?: { type?: string; coordinates?: unknown } }> };

function ringsToSvgPath(rings: number[][][]): string {
  return rings
    .map((ring) =>
      ring.map(([lon, lat], i) => `${i === 0 ? "M" : "L"}${lon.toFixed(3)},${(-lat).toFixed(3)}`).join("") + "Z"
    )
    .join(" ");
}

function geometryToSvgPath(geom?: { type?: string; coordinates?: unknown }): string {
  if (!geom?.type || !geom.coordinates) return "";
  if (geom.type === "Polygon") return ringsToSvgPath(geom.coordinates as number[][][]);
  if (geom.type === "MultiPolygon") {
    return (geom.coordinates as number[][][][]).map(ringsToSvgPath).join(" ");
  }
  if (geom.type === "LineString") {
    const pts = geom.coordinates as number[][];
    return pts.map(([lon, lat], i) => `${i === 0 ? "M" : "L"}${lon.toFixed(3)},${(-lat).toFixed(3)}`).join("");
  }
  if (geom.type === "MultiLineString") {
    return (geom.coordinates as number[][][])
      .map((line) => line.map(([lon, lat], i) => `${i === 0 ? "M" : "L"}${lon.toFixed(3)},${(-lat).toFixed(3)}`).join(""))
      .join(" ");
  }
  return "";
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
  focusBbox,
  onPointSelect,
  initialCenter = [81.5, 22.8],
  initialZoom = 4.1,
  height = 500,
}) => {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<maplibregl.Map | null>(null);
  const deckOverlayRef = useRef<MapboxOverlay | null>(null);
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
    indiaStates: true,
    indiaDistricts: false,
    indiaRivers: true,
    indiaSettlements: true,
    scenes: true,
    incidents: true,
  });
  const [layerPanelOpen, setLayerPanelOpen] = useState(false);
  const [basemapMode, setBasemapMode] = useState<"hybrid" | "satellite" | "vector">("hybrid");
  const [showAssamMosaic, setShowAssamMosaic] = useState(true);
  const [mosaics, setMosaics] = useState<Array<{ id: string; imageUrl: string; bbox: number[]; label: string }>>([]);
  const [exportUrl, setExportUrl] = useState<string | null>(null);
  const [webglFallback, setWebglFallback] = useState(false);
  const [fallbackZoom, setFallbackZoom] = useState(1);
  const [frameAspect, setFrameAspect] = useState(1.45);
  const frameRef = useRef<HTMLDivElement | null>(null);
  const [settlementPts, setSettlementPts] = useState<Array<{ coords: [number, number]; name: string }>>([]);
  const [baseGeo, setBaseGeo] = useState<{
    land: string[];
    lakes: string[];
    rivers: string[];
    countries: string[];
    indiaStates: string[];
    indiaRivers: string[];
  }>({ land: [], lakes: [], rivers: [], countries: [], indiaStates: [], indiaRivers: [] });
  const svgRef = useRef<SVGSVGElement | null>(null);

  const toolModeRef = useRef(toolMode);
  toolModeRef.current = toolMode;
  const onPointSelectRef = useRef(onPointSelect);
  onPointSelectRef.current = onPointSelect;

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

    let map: maplibregl.Map;
    try {
      map = new maplibregl.Map({
        container: containerRef.current,
        style: {
          version: 8,
          sources: {
            esri_satellite: {
              type: "raster",
              tiles: [
                "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
              ],
              tileSize: 256,
              maxzoom: 18,
            },
            ne_land: { type: "geojson", data: "/geo/ne_110m_land.geojson" },
            ne_countries: { type: "geojson", data: "/geo/ne_110m_countries.geojson" },
            ne_lakes: { type: "geojson", data: "/geo/ne_110m_lakes.geojson" },
            ne_rivers: { type: "geojson", data: "/geo/ne_110m_rivers.geojson" },
            india_states: { type: "geojson", data: "/geo/india/india_states.geojson" },
            india_districts: { type: "geojson", data: "/geo/india/india_districts.geojson" },
            india_rivers: { type: "geojson", data: "/geo/india/india_rivers.geojson" },
            india_settlements: { type: "geojson", data: "/geo/india/india_settlements.geojson" },
            scenes: { type: "geojson", data: { type: "FeatureCollection", features: [] } },
            incidents: { type: "geojson", data: { type: "FeatureCollection", features: [] } },
            aoi: { type: "geojson", data: { type: "FeatureCollection", features: [] } },
            measure: { type: "geojson", data: { type: "FeatureCollection", features: [] } },
          },
          layers: [
            { id: "bg", type: "background", paint: { "background-color": "#050911" } },
            { id: "base-land", type: "fill", source: "ne_land", paint: { "fill-color": "#101827" } },
            { id: "base-lakes", type: "fill", source: "ne_lakes", paint: { "fill-color": "#0B253A" } },
            { id: "base-rivers", type: "line", source: "ne_rivers", paint: { "line-color": "#155E75", "line-width": 1 } },
            { id: "base-countries", type: "line", source: "ne_countries", paint: { "line-color": "#263449", "line-width": 1 } },
            { id: "sat-world-imagery", type: "raster", source: "esri_satellite", paint: { "raster-opacity": 0.92 } },
            { id: "india-states-fill", type: "fill", source: "india_states", paint: { "fill-color": "#142038", "fill-opacity": 0.12 } },
            { id: "india-districts-outline", type: "line", source: "india_districts", layout: { visibility: "none" }, paint: { "line-color": "#94A3B8", "line-width": 0.7, "line-opacity": 0.6 } },
            { id: "india-states-outline", type: "line", source: "india_states", paint: { "line-color": "#38BDF8", "line-width": 1.25, "line-opacity": 0.78 } },
            { id: "india-rivers-line", type: "line", source: "india_rivers", paint: { "line-color": "#0EA5E9", "line-width": 1.35, "line-opacity": 0.85 } },
            {
              id: "india-settlements-points",
              type: "circle",
              source: "india_settlements",
              paint: {
                "circle-radius": 2.5,
                "circle-color": "#94A3B8",
                "circle-opacity": 0.75,
              },
            },
            { id: "scene-fills", type: "fill", source: "scenes", paint: { "fill-color": "#0EA5E9", "fill-opacity": 0.18 } },
            { id: "scene-outlines", type: "line", source: "scenes", paint: { "line-color": "#38BDF8", "line-width": 1.6 } },
            { id: "aoi-fill", type: "fill", source: "aoi", paint: { "fill-color": "#F59E0B", "fill-opacity": 0.18 } },
            { id: "aoi-line", type: "line", source: "aoi", paint: { "line-color": "#F59E0B", "line-width": 2 } },
            { id: "measure-line", type: "line", source: "measure", paint: { "line-color": "#22C55E", "line-width": 2.5 } },
            {
              id: "incident-points",
              type: "circle",
              source: "incidents",
              paint: {
                "circle-radius": 7,
                "circle-color": "#EA580C",
                "circle-stroke-width": 2,
                "circle-stroke-color": "#FFFFFF",
              },
            },
          ],
        },
        center: initialCenter,
        zoom: initialZoom,
        attributionControl: false,
      });
    } catch (err) {
      console.warn("WebGL2 map unavailable, activating 2D SVG offline fallback:", err);
      setWebglFallback(true);
      return;
    }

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
        return;
      }
      onPointSelectRef.current?.(Number(e.lngLat.lat.toFixed(5)), Number(e.lngLat.lng.toFixed(5)));
    });

    map.on("load", () => {
      mapLoadedRef.current = true;
      try {
        const overlay = new MapboxOverlay({ interleaved: false, layers: [] });
        map.addControl(overlay as unknown as maplibregl.IControl);
        deckOverlayRef.current = overlay;
      } catch (err) {
        console.warn("Deck.gl MapboxOverlay unavailable:", err);
      }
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
      if (deckOverlayRef.current) {
        try {
          deckOverlayRef.current.finalize();
        } catch {
          // ignore
        }
        deckOverlayRef.current = null;
      }
      map.remove();
      mapRef.current = null;
    };
  }, []);

  // Load offline GeoJSONs for Deck.gl settlement points & SVG fallback mode
  useEffect(() => {
    let cancelled = false;
    api
      .getSatelliteMosaics()
      .then((res) => {
        if (cancelled) return;
        const list: Array<{ id: string; imageUrl: string; bbox: number[]; label: string }> = [];
        if (res.mosaics?.assam_s1_mosaic) {
          list.push({
            id: "mosaic_assam_s1",
            imageUrl: res.mosaics.assam_s1_mosaic.image_url,
            bbox: res.mosaics.assam_s1_mosaic.bbox,
            label: "Assam S1 SAR Mosaic (68 chips)",
          });
        }
        if (res.mosaics?.assam_s2_mosaic) {
          list.push({
            id: "mosaic_assam_s2",
            imageUrl: res.mosaics.assam_s2_mosaic.image_url,
            bbox: res.mosaics.assam_s2_mosaic.bbox,
            label: "Assam S2 Optical Mosaic (68 chips)",
          });
        }
        setMosaics(list);
      })
      .catch(() => {});

    fetch("/geo/india/india_settlements.geojson")
      .then((r) => r.json())
      .then((fc: { features?: Array<{ properties?: Record<string, unknown>; geometry?: { type?: string; coordinates?: number[] } }> }) => {
        if (cancelled) return;
        const pts = (fc.features ?? [])
          .filter((f) => f.geometry?.type === "Point" && Array.isArray(f.geometry.coordinates))
          .map((f) => {
            const c = f.geometry!.coordinates as number[];
            return {
              coords: [c[0], c[1]] as [number, number],
              name: String(f.properties?.name || f.properties?.NAME || "Settlement"),
            };
          });
        setSettlementPts(pts);
      })
      .catch(() => {});

    if (!webglFallback) {
      return () => {
        cancelled = true;
      };
    }

    const frameEl = frameRef.current;
    let frameRo: ResizeObserver | null = null;
    if (frameEl) {
      const updateAspect = () => {
        const rect = frameEl.getBoundingClientRect();
        if (rect.width > 0 && rect.height > 0) {
          setFrameAspect(rect.width / rect.height);
        }
      };
      updateAspect();
      frameRo = new ResizeObserver(updateAspect);
      frameRo.observe(frameEl);
    }

    const toPaths = (fc: GeoFeatureCollection) =>
      (fc.features ?? []).map((f) => geometryToSvgPath(f.geometry)).filter(Boolean);
    Promise.all([
      fetch("/geo/ne_110m_land.geojson").then((r) => r.json()),
      fetch("/geo/ne_110m_lakes.geojson").then((r) => r.json()),
      fetch("/geo/ne_110m_rivers.geojson").then((r) => r.json()),
      fetch("/geo/ne_110m_countries.geojson").then((r) => r.json()),
      fetch("/geo/india/india_states.geojson").then((r) => r.json()),
      fetch("/geo/india/india_rivers.geojson").then((r) => r.json()),
    ])
      .then(([land, lakes, rivers, countries, indiaStates, indiaRivers]) => {
        if (!cancelled) {
          setBaseGeo({
            land: toPaths(land),
            lakes: toPaths(lakes),
            rivers: toPaths(rivers),
            countries: toPaths(countries),
            indiaStates: toPaths(indiaStates),
            indiaRivers: toPaths(indiaRivers),
          });
        }
      })
      .catch((err) => console.warn("Failed to load fallback GeoJSON layers:", err));
    return () => {
      cancelled = true;
      frameRo?.disconnect();
    };
  }, [webglFallback]);

  // Sync Deck.gl high-precision scatter layers when WebGL2 map is active
  useEffect(() => {
    const overlay = deckOverlayRef.current;
    if (!overlay || webglFallback) return;
    try {
      const layers = [
        new ScatterplotLayer({
          id: "deck-india-settlements",
          data: layerVis.indiaSettlements ? settlementPts : [],
          getPosition: (d: { coords: [number, number] }) => d.coords,
          getFillColor: [148, 163, 184, 150],
          getRadius: 4000,
          radiusMinPixels: 2,
          radiusMaxPixels: 6,
          pickable: true,
        }),
        new ScatterplotLayer({
          id: "deck-incidents-halo",
          data: layerVis.incidents ? incidents.filter((i) => i.location.latitude !== null && i.location.longitude !== null) : [],
          getPosition: (d: Incident) => [d.location.longitude!, d.location.latitude!],
          getFillColor: (d: Incident) => (d.id === selectedIncidentId ? [251, 146, 60, 210] : [234, 88, 12, 160]),
          getLineColor: [255, 255, 255, 220],
          stroked: true,
          lineWidthMinPixels: 1.5,
          getRadius: 14000,
          radiusMinPixels: 6,
          radiusMaxPixels: 12,
          pickable: true,
          onClick: (info: { object?: Incident }) => {
            if (info.object?.id) onSelectIncident(info.object.id);
          },
        }),
      ];
      overlay.setProps({ layers });
    } catch (err) {
      console.warn("Deck.gl layer update skipped:", err);
    }
  }, [incidents, settlementPts, selectedIncidentId, layerVis.indiaSettlements, layerVis.incidents, webglFallback]);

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
      map.setPaintProperty("india-states-fill", "fill-color", dark ? "#142038" : "#F1F5F9");
      map.setPaintProperty("india-states-outline", "line-color", dark ? "#38BDF8" : "#0284C7");
      map.setPaintProperty("india-districts-outline", "line-color", dark ? "#223352" : "#CBD5E1");
      map.setPaintProperty("india-rivers-line", "line-color", dark ? "#0EA5E9" : "#0284C7");
    };
    if (mapLoadedRef.current || map.isStyleLoaded()) applyTheme();
    else map.once("load", applyTheme);
  }, [theme]);

  // Layer visibility sync
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    const syncVis = () => {
      map.setLayoutProperty("sat-world-imagery", "visibility", basemapMode === "vector" ? "none" : "visible");
      map.setPaintProperty("india-states-fill", "fill-opacity", basemapMode === "vector" ? 0.42 : basemapMode === "satellite" ? 0.0 : 0.08);
      map.setLayoutProperty("base-land", "visibility", layerVis.land && basemapMode === "vector" ? "visible" : "none");
      map.setLayoutProperty("base-lakes", "visibility", layerVis.lakes && basemapMode === "vector" ? "visible" : "none");
      map.setLayoutProperty("base-rivers", "visibility", layerVis.rivers ? "visible" : "none");
      map.setLayoutProperty("base-countries", "visibility", layerVis.countries ? "visible" : "none");
      map.setLayoutProperty("india-states-fill", "visibility", layerVis.indiaStates ? "visible" : "none");
      map.setLayoutProperty("india-states-outline", "visibility", layerVis.indiaStates && basemapMode !== "satellite" ? "visible" : "none");
      map.setLayoutProperty("india-districts-outline", "visibility", layerVis.indiaDistricts ? "visible" : "none");
      map.setLayoutProperty("india-rivers-line", "visibility", layerVis.indiaRivers && basemapMode !== "satellite" ? "visible" : "none");
      map.setLayoutProperty("india-settlements-points", "visibility", layerVis.indiaSettlements ? "visible" : "none");
      map.setLayoutProperty("scene-fills", "visibility", layerVis.scenes ? "visible" : "none");
      map.setLayoutProperty("scene-outlines", "visibility", layerVis.scenes ? "visible" : "none");
      map.setLayoutProperty("incident-points", "visibility", layerVis.incidents ? "visible" : "none");
    };
    if (mapLoadedRef.current || map.isStyleLoaded()) syncVis();
    else map.once("load", syncVis);
  }, [layerVis, basemapMode]);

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

  // Zoom to explicit focusBbox, selected scene, or selected incident
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    if (focusBbox && focusBbox.length === 4) {
      map.fitBounds([[focusBbox[0], focusBbox[1]], [focusBbox[2], focusBbox[3]]], { padding: 48, duration: 500 });
      return;
    }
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
        map.flyTo({ center: [inc.location.longitude, inc.location.latitude], zoom: 9, duration: 500 });
      }
    }
  }, [focusBbox, selectedIncidentId, selectedSceneId, scenes, incidents]);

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

      const combined = [
        ...(showAssamMosaic
          ? mosaics.map((m) => ({
              id: m.id,
              imageUrl: m.imageUrl,
              bbox: m.bbox,
              opacity: m.id.includes("s2") ? 0.92 : 0.72,
              visible: true,
            }))
          : []),
        ...rasterLayers.filter((l) => l.visible),
      ];

      for (const layer of combined) {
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
  }, [rasterLayers, mosaics, showAssamMosaic]);

  const totalDistKm = measurePts.reduce((acc, pt, idx) => (idx === 0 ? 0 : acc + haversineKm(measurePts[idx - 1], pt)), 0);
  const aoiStats = polygonAreaAndPerimeter(aoiPts);

  const fallbackView = useMemo(() => {
    let cx = initialCenter[0];
    let cy = initialCenter[1];
    let spanW = 42 / fallbackZoom;
    let spanH = 34 / fallbackZoom;
    const selScene = selectedSceneId ? scenes.find((x) => x.id === selectedSceneId) : null;
    if (focusBbox && focusBbox.length === 4) {
      const [lonMin, latMin, lonMax, latMax] = focusBbox;
      cx = (lonMin + lonMax) / 2;
      cy = (latMin + latMax) / 2;
      spanW = Math.max((lonMax - lonMin) * 1.6, 2.5) / fallbackZoom;
      spanH = Math.max((latMax - latMin) * 1.6, 2.0) / fallbackZoom;
    } else if (selScene && selScene.bbox.length === 4) {
      const [lonMin, latMin, lonMax, latMax] = selScene.bbox;
      cx = (lonMin + lonMax) / 2;
      cy = (latMin + latMax) / 2;
      spanW = Math.max((lonMax - lonMin) * 2.2, 0.06) / fallbackZoom;
      spanH = Math.max((latMax - latMin) * 2.2, 0.05) / fallbackZoom;
    } else if (selectedIncidentId) {
      const inc = incidents.find((x) => x.id === selectedIncidentId);
      if (inc && inc.location.latitude !== null && inc.location.longitude !== null) {
        cx = inc.location.longitude;
        cy = inc.location.latitude;
        spanW = 14 / fallbackZoom;
        spanH = 9 / fallbackZoom;
      }
    }
    if (spanW / spanH < frameAspect) {
      spanW = spanH * frameAspect;
    } else {
      spanH = spanW / frameAspect;
    }
    const vx = cx - spanW / 2;
    const vy = -cy - spanH / 2;
    return {
      viewBox: `${vx} ${vy} ${spanW} ${spanH}`,
      vx,
      vy,
      vw: spanW,
      vh: spanH,
      px: spanW / 700,
    };
  }, [focusBbox, selectedSceneId, selectedIncidentId, scenes, incidents, fallbackZoom, initialCenter, frameAspect]);

  const clientToLngLat = (e: React.MouseEvent<SVGSVGElement>): [number, number] | null => {
    const svg = svgRef.current;
    if (!svg) return null;
    const ctm = svg.getScreenCTM();
    if (!ctm) return null;
    const pt = svg.createSVGPoint();
    pt.x = e.clientX;
    pt.y = e.clientY;
    const mapped = pt.matrixTransform(ctm.inverse());
    return [Number(mapped.x.toFixed(5)), Number((-mapped.y).toFixed(5))];
  };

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
          <div style={{ display: "inline-flex", border: "1px solid var(--color-border-strong)", borderRadius: 4, overflow: "hidden" }}>
            {(
              [
                ["hybrid", "Satellite+GIS"],
                ["satellite", "Satellite"],
                ["vector", "Dark Vector"],
              ] as const
            ).map(([m, label]) => (
              <button
                key={m}
                type="button"
                className={`btn ${basemapMode === m ? "btn-primary" : "btn-secondary"}`}
                style={{ height: 26, borderRadius: 0, border: "none", fontSize: 11, padding: "0 8px" }}
                onClick={() => setBasemapMode(m)}
              >
                {label}
              </button>
            ))}
          </div>
          {mosaics.length > 0 && (
            <label style={{ display: "inline-flex", gap: 4, alignItems: "center", fontSize: 11 }}>
              <input type="checkbox" checked={showAssamMosaic} onChange={(e) => setShowAssamMosaic(e.target.checked)} />
              Assam S1/S2 Mosaic
            </label>
          )}
          {exportUrl && (
            <a className="mono" style={{ fontSize: 11, color: "var(--color-cyan-bright)" }} href={exportUrl} download>
              Download Ready
            </a>
          )}
        </div>
      </div>

      {layerPanelOpen && (
        <div className="survey-panel" style={{ padding: 10, fontSize: 12, display: "flex", flexDirection: "column", gap: 8 }}>
          <div style={{ display: "flex", gap: 12, flexWrap: "wrap", alignItems: "center" }}>
            <strong className="mono" style={{ fontSize: 11 }}>India & Base Layers:</strong>
            {(
              [
                ["indiaStates", "India States (36)"],
                ["indiaDistricts", "Districts (735)"],
                ["indiaRivers", "India Rivers"],
                ["indiaSettlements", "Settlements"],
                ["scenes", "SAR Scenes"],
                ["incidents", "Incidents"],
                ["land", "Land"],
                ["countries", "Countries"],
              ] as const
            ).map(([k, label]) => (
              <label key={k} style={{ display: "inline-flex", gap: 4, alignItems: "center" }}>
                <input type="checkbox" checked={layerVis[k]} onChange={(e) => setLayerVis((p) => ({ ...p, [k]: e.target.checked }))} />
                {label}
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

      <div ref={frameRef} style={{ position: "relative", height, background: "var(--map-frame-bg)", border: "1px solid var(--color-border)", borderRadius: 6, overflow: "hidden" }}>
        {!webglFallback ? (
          <div ref={containerRef} style={{ width: "100%", height: "100%" }} />
        ) : (
          <>
            {/* Vector Basemap SVG */}
            <svg
              viewBox={fallbackView.viewBox}
              preserveAspectRatio="none"
              style={{
                position: "absolute",
                inset: 0,
                width: "100%",
                height: "100%",
                display: "block",
                background: theme === "dark" ? "#050911" : "#CBD5E1",
                pointerEvents: "none",
              }}
            >
              {layerVis.land && baseGeo.land.map((d, i) => (
                <path key={`l-${i}`} d={d} fill={theme === "dark" ? "#101827" : "#F8FAFC"} stroke="none" />
              ))}
              {layerVis.lakes && baseGeo.lakes.map((d, i) => (
                <path key={`lk-${i}`} d={d} fill={theme === "dark" ? "#0B253A" : "#BAE6FD"} stroke="none" />
              ))}
              {layerVis.rivers && baseGeo.rivers.map((d, i) => (
                <path key={`r-${i}`} d={d} fill="none" stroke={theme === "dark" ? "#155E75" : "#38BDF8"} strokeWidth={fallbackView.px * 1.1} />
              ))}
              {layerVis.countries && baseGeo.countries.map((d, i) => (
                <path key={`c-${i}`} d={d} fill="none" stroke={theme === "dark" ? "#263449" : "#94A3B8"} strokeWidth={fallbackView.px * 1.0} />
              ))}
              {layerVis.indiaStates && baseGeo.indiaStates.map((d, i) => (
                <path key={`is-${i}`} d={d} fill={theme === "dark" ? "#142038" : "#EEF2FF"} fillOpacity={showAssamMosaic ? 0.35 : 0.85} stroke={theme === "dark" ? "#38BDF8" : "#0284C7"} strokeWidth={fallbackView.px * 1.15} strokeOpacity={0.75} />
              ))}
              {layerVis.indiaRivers && baseGeo.indiaRivers.map((d, i) => (
                <path key={`ir-${i}`} d={d} fill="none" stroke={theme === "dark" ? "#0EA5E9" : "#0284C7"} strokeWidth={fallbackView.px * 1.25} strokeOpacity={0.8} />
              ))}
              {layerVis.indiaSettlements && settlementPts.map((st, i) => (
                <circle key={`ist-${i}`} cx={st.coords[0]} cy={-st.coords[1]} r={fallbackView.px * 2.3} fill="#94A3B8" fillOpacity={0.7} />
              ))}
            </svg>

            {/* Georeferenced Raster Imagery & Flood Mask Overlays (Native HTML Img for 100% browser parity) */}
            <div style={{ position: "absolute", inset: 0, overflow: "hidden", pointerEvents: "none" }}>
              {[
                ...(showAssamMosaic
                  ? mosaics.map((m) => ({
                      id: m.id,
                      imageUrl: m.imageUrl,
                      bbox: m.bbox,
                      opacity: m.id.includes("s2") ? 0.92 : 0.68,
                    }))
                  : []),
                ...rasterLayers
                  .filter((rl) => rl.visible && rl.bbox.length === 4)
                  .map((rl) => ({ id: rl.id, imageUrl: rl.imageUrl, bbox: rl.bbox, opacity: rl.opacity })),
              ].map((rl) => {
                const [lonMin, latMin, lonMax, latMax] = rl.bbox;
                const leftPct = ((lonMin - fallbackView.vx) / fallbackView.vw) * 100;
                const topPct = ((-latMax - fallbackView.vy) / fallbackView.vh) * 100;
                const widthPct = ((lonMax - lonMin) / fallbackView.vw) * 100;
                const heightPct = ((latMax - latMin) / fallbackView.vh) * 100;
                if (widthPct <= 0 || heightPct <= 0 || leftPct > 120 || topPct > 120 || leftPct + widthPct < -20 || topPct + heightPct < -20) {
                  return null;
                }
                return (
                  <img
                    key={rl.id}
                    src={rl.imageUrl}
                    alt=""
                    style={{
                      position: "absolute",
                      left: `${leftPct}%`,
                      top: `${topPct}%`,
                      width: `${widthPct}%`,
                      height: `${heightPct}%`,
                      opacity: rl.opacity,
                      maxWidth: "none",
                      imageRendering: "pixelated",
                    }}
                  />
                );
              })}
            </div>

            {/* Interactive Vector Overlays SVG (Scenes, AOI, Measure, Incidents) */}
            <svg
              ref={svgRef}
              viewBox={fallbackView.viewBox}
              preserveAspectRatio="none"
              style={{
                position: "absolute",
                inset: 0,
                width: "100%",
                height: "100%",
                display: "block",
                background: "transparent",
                cursor: toolMode === "pan" ? "grab" : "crosshair",
              }}
              onMouseMove={(e) => {
                const coords = clientToLngLat(e);
                if (coords) setCursorCoords(coords);
              }}
              onClick={(e) => {
                const coords = clientToLngLat(e);
                if (!coords) return;
                if (toolMode === "measure") setMeasurePts((prev) => [...prev, coords]);
                else if (toolMode === "aoi") {
                  setAoiClosed(false);
                  setAoiPts((prev) => [...prev, coords]);
                } else {
                  onPointSelectRef.current?.(coords[1], coords[0]);
                }
              }}
            >
              {layerVis.scenes &&
                scenes
                  .filter((s) => s.bbox.length === 4)
                  .map((s) => {
                    const [lonMin, latMin, lonMax, latMax] = s.bbox;
                    const active = s.id === selectedSceneId;
                    const minDim = fallbackView.px * 8;
                    const w = Math.max(lonMax - lonMin, minDim);
                    const h = Math.max(latMax - latMin, minDim);
                    return (
                      <rect
                        key={s.id}
                        x={lonMin}
                        y={-latMax}
                        width={w}
                        height={h}
                        fill={active ? "rgba(34, 211, 238, 0.38)" : "rgba(6, 182, 212, 0.18)"}
                        stroke={active ? "#67E8F9" : "#22D3EE"}
                        strokeWidth={fallbackView.px * (active ? 2.4 : 1.3)}
                        style={{ cursor: "pointer" }}
                        onClick={(ev) => {
                          ev.stopPropagation();
                          onSelectScene(s.id);
                        }}
                      />
                    );
                  })}
              {aoiPts.length >= 2 && (
                <polygon
                  points={aoiPts.map(([lon, lat]) => `${lon},${-lat}`).join(" ")}
                  fill="rgba(245, 158, 11, 0.18)"
                  stroke="#F59E0B"
                  strokeWidth={fallbackView.px * 2}
                />
              )}
              {measurePts.length >= 2 && (
                <polyline
                  points={measurePts.map(([lon, lat]) => `${lon},${-lat}`).join(" ")}
                  fill="none"
                  stroke="#84CC16"
                  strokeWidth={fallbackView.px * 2.5}
                />
              )}
              {layerVis.incidents &&
                incidents
                  .filter((inc) => inc.location.latitude !== null && inc.location.longitude !== null)
                  .map((inc) => (
                    <circle
                      key={inc.id}
                      cx={inc.location.longitude!}
                      cy={-inc.location.latitude!}
                      r={fallbackView.px * 6}
                      fill="#FF4D6D"
                      stroke="#FFFFFF"
                      strokeWidth={fallbackView.px * 1.8}
                      style={{ cursor: "pointer" }}
                      onClick={(ev) => {
                        ev.stopPropagation();
                        onSelectIncident(inc.id);
                      }}
                    />
                  ))}
            </svg>
            <div style={{ position: "absolute", top: 10, right: 10, display: "flex", flexDirection: "column", gap: 4 }}>
              <button className="btn btn-secondary" style={{ width: 28, height: 28, padding: 0 }} onClick={() => setFallbackZoom((z) => Math.min(z * 1.6, 12))} title="Zoom in">+</button>
              <button className="btn btn-secondary" style={{ width: 28, height: 28, padding: 0 }} onClick={() => setFallbackZoom((z) => Math.max(z / 1.6, 0.5))} title="Zoom out">-</button>
              <button className="btn btn-secondary" style={{ width: 28, height: 28, padding: 0, fontSize: 10 }} onClick={() => setFallbackZoom(1)} title="Reset zoom">1x</button>
            </div>
          </>
        )}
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
          CRS: EPSG:4326 · Offline India GIS & Natural Earth{webglFallback ? " (2D SVG Fallback)" : " · Deck.gl"} ·{" "}
          {cursorCoords ? `Lon ${cursorCoords[0]}, Lat ${cursorCoords[1]}` : "Hover map for coords"}
          {aoiPts.length >= 3 ? ` · AOI: ${aoiStats.areaKm2.toFixed(1)} km² (${aoiStats.perimeterKm.toFixed(1)} km)` : ""}
        </div>
      </div>
    </div>
  );
};
