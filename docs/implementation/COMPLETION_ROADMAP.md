# Completion Roadmap

| Phase | Scope | Target Deliverable |
|---|---|---|
| 1 | Offline GIS Foundation | Natural Earth 110m offline GeoJSON basemap, multi-layer Layer Manager, multi-vertex AOI polygon drawing + area/perimeter, theme-safe MapLibre lifecycle, full GeoJSON export |
| 2 | Multi-Satellite Architecture | `SatelliteProvider` adapters (S1, S2, Landsat 8/9, Copernicus DEM, GPM IMERG, FIRMS), rename `s1_change` -> `s1_pol_diff` |
| 3 | Geospatial Correctness | Pixel area, valid vs NoData coverage %, georeferenced GeoTIFF mask export |
| 4 | CV Integrity | Dataset & checkpoint verification endpoints distinguishing 5 readiness stages |
| 5 | Temporal Intelligence | Pre-event vs post-event comparison endpoint & UI (`delta_km2`, `new_water_km2`, `receded_water_km2`) |
| 6 | Exposure Subsystem | Spatial intersection exposure service (`unavailable_no_dataset` when no local exposure file exists) |
| 7 | Agent & RAG Upgrades | Typed `AgentNodeResult` classes, explicit LLM status, persistent RAG embedding metadata |
| 8–10 | Integration, Tests & Final Report | Full pytest + Vite build + offline acceptance check + `FINAL_COMPLETION_REPORT.md` |

