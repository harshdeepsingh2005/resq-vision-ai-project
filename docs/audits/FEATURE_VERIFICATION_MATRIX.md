# Feature Verification Matrix (Latest)

| Feature | Classification | Evidence |
|---|---|---|
| Incident CRUD, Media Validation, Audit Log | Fully implemented and verified | `test_end_to_end_workstation_8_agents_and_exports` |
| Offline Natural Earth 1:110m Basemap & Layer Manager | Fully implemented and verified | `frontend/public/geo/*.geojson`, `GeospatialMap.tsx`, `npm run build` |
| Multi-Vertex AOI Drawing, Area/Perimeter & GeoJSON Export | Fully implemented and verified | `GeospatialMap.tsx`, `test_sen1floods11_catalogue_render_unet_segment_and_map_export` |
| Sen1Floods11 S1 SAR Catalogue, Geodesic Area & U-Net GeoTIFF | Fully implemented and verified | `satellite_service.py`, `test_sen1floods11_catalogue_render_unet_segment_and_map_export` |
| Strict Dataset & Checkpoint Verification | Fully implemented and verified | `test_manifest_validation_edge_cases`, `test_providers_dataset_checkpoint_temporal_and_exposure` |
| Temporal Comparison & Exposure Intersection | Fully implemented and verified | `test_providers_dataset_checkpoint_temporal_and_exposure` |
| Sentinel-2 / Landsat / DEM / GPM Algorithms & Providers | Implemented (unit verified; awaiting local raster imports) | `test_satellite_indices_dem_and_gpm`, `providers.py` |
| 8-Agent Workflow & Local RAG | Fully implemented and verified (TF-IDF + deterministic fallback in sandbox) | `test_end_to_end_workstation_8_agents_and_exports` |
| FloodNet & Landslide4Sense Datasets | Unavailable (not downloaded per disk/user plan) | `DATASET_CARD.md` |
