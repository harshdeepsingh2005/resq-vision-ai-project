# Feature Verification Matrix (Baseline `986c19b`)

| Feature | Classification | Files / Evidence |
|---|---|---|
| Incident CRUD, Archive, Audit Log | Fully implemented and verified | `backend/app/api/routes.py`, `test_end_to_end.py` |
| Media Upload Validation (Magic Bytes, Size, Pixels) | Fully implemented and verified | `backend/app/services/storage.py`, `test_end_to_end.py` |
| Sen1Floods11 Download + U-Net Training (`0.7838` test mIoU) | Fully implemented and verified | `ml/src/training/train.py`, `ml/checkpoints/unet_flood_baseline.pt` |
| Sentinel-1 Catalogue, VV/VH Render & U-Net Segment | Fully implemented and verified | `satellite_service.py`, `test_sen1floods11_catalogue_render_unet_segment_and_map_export` |
| Sentinel-2 NDWI/MNDWI, DEM Slope/Hillshade, GPM Math | Implemented and verified (unit level) | `satellite_service.py`, `test_satellite_indices_dem_and_gpm` |
| Offline Natural Earth Basemap (Land/Coastlines/Boundaries) | Missing | `frontend/public/geo/` (to be added in Phase 1) |
| Multi-Layer MapLibre Layer Manager & Theme State Preservation | Partially implemented | `frontend/src/components/GeospatialMap.tsx` |
| Multi-Vertex AOI Polygon Drawing, Area/Perimeter & Export | Partially implemented | `frontend/src/components/GeospatialMap.tsx` |
| Pre/Post Temporal Change Detection & Multi-Sensor Providers | Missing | `backend/app/services/satellite/providers.py` (Phase 2) |
| Georeferenced GeoTIFF Mask Export + Pixel/NoData Coverage | Partially implemented | `ml/src/inference/predictor.py` (Phase 3) |
| Dataset & Checkpoint Integrity Verification Endpoints | Missing | `backend/app/api/routes.py` (Phase 4) |
| Population & Infrastructure Exposure Analysis | Missing | `backend/app/services/geospatial/exposure_service.py` (Phase 6) |
| Explicit Typed Agent Nodes & Persistent RAG Embeddings | Partially implemented | `orchestrator.py`, `knowledge_service.py` (Phase 7) |
