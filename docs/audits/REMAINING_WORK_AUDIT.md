# Remaining Work Audit — ResQ-Vision AI

**Audited Commit:** `986c19b` (`main`)  
**Baseline Verification:** `6 passed` (`backend/tests/test_end_to_end.py`), `npm run build` exited `0`.

## Genuine Remaining Gaps Identified

1. **Offline GIS Foundation (`GeospatialMap.tsx`):**
   - Currently renders only a dark/light background + GeoJSON graticule lines—lacks real offline land, coastlines, and administrative boundary polygons.
   - Uses a single `activeOverlay` prop instead of a multi-layer Layer Manager supporting independent visibility, opacity, ordering, and legends across multiple simultaneous raster/vector layers.
   - Recreating the `maplibregl.Map` on `theme` change drops runtime AOI/measurement state unless re-synced properly.
   - AOI drawing is limited to a 2-click bounding box rather than multi-vertex polygon creation/editing/deletion with geodesic area and perimeter calculation.
   - Map GeoJSON export currently exports scene footprints only, omitting user-drawn AOI polygons and measurement lines.

2. **Satellite Architecture & Scientific Naming (`satellite_service.py`):**
   - `s1_change` currently computes `VV - VH` (dual-polarization difference), which must be renamed to `s1_pol_diff` so it is not mislabeled as temporal change detection.
   - True pre-event vs post-event temporal comparison (`POST /api/v1/satellite/compare`) is missing.
   - Provider abstraction (`SatelliteProvider` adapters for Sentinel-1, Sentinel-2, Landsat 8/9, Copernicus DEM, NASA GPM IMERG, NASA FIRMS) needs explicit adapter classes rather than standalone helper functions.
   - CV segmentation on GeoTIFFs exports PNG overlays only, without preserving a georeferenced `.tif` mask export.

3. **Dataset, Checkpoint & Exposure Integrity:**
   - Dataset readiness only checks if `sen1floods11_manifest.csv` exists; needs full file, dimension, band, NoData, and checksum validation (`catalogue_only` → `manifest_exists` → `downloaded` → `validated` → `ready_for_training`).
   - Checkpoint verification endpoint is missing.
   - Population/infrastructure exposure subsystem (`POST /api/v1/exposure/analyze`) is missing (must return `unavailable_no_dataset` when no local exposure GeoJSON is present, never fabricated counts).

4. **Agent & RAG Architecture (`orchestrator.py`, `knowledge_service.py`):**
   - `KnowledgeChunk.embedding_json` is populated as `[]` on sync and needs persistent Ollama embedding metadata + explicit `vector_retrieval_available` status.
   - Agent orchestrator needs explicit node objects with typed `AgentNodeResult` and clear LLM runtime status (`model_installed`, `runtime_reachable`, `inference_successful`, `deterministic_fallback_used`).

