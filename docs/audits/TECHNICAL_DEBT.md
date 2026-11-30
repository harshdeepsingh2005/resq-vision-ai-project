# Technical Debt Register (Baseline `986c19b`)

1. **`s1_change` Misnomer:** `satellite_service.py` labels `VV - VH` as `s1_change`. Must be renamed to `s1_pol_diff` and separated from true multi-date temporal comparison.
2. **Single `activeOverlay` Map State:** `App.tsx` and `GeospatialMap.tsx` only support one active raster overlay at a time instead of an ordered, multi-layer stack.
3. **Theme Switch Map Reset:** Changing `theme` in `GeospatialMap.tsx` destroys and recreates the `maplibregl.Map` instance, losing active AOI/measurement geometries and needing explicit layer restoration.
4. **PNG-Only CV Export:** CV segmentation exports PNG overlays without a companion georeferenced `.tif` mask preserving `ModelPixelScaleTag` and `ModelTiepointTag`.
5. **RAG Embedding Persistence:** `sync_knowledge_corpus` leaves `embedding_json=[]` and does not record `embedding_model` or `vector_retrieval_available` status.

