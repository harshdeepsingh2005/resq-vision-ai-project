> **Historical Snapshot (`cdb6448`, `2026-11-30`):** Preserved for audit history. For current verified status, see [docs/IMPLEMENTATION_STATUS.md](docs/IMPLEMENTATION_STATUS.md).

# Technical Debt Register (Baseline `cdb6448`)

1. **Untrained CV Weights Risk:** `FloodSegmentationPredictor` silently initializes random weights when `unet_flood_baseline.pt` is absent. While it sets `untrained_baseline_weights` in `quality_flags`, the UI needs a prominent uncalibrated/untrained banner and a clear distinction between `untrained`, `trained`, `evaluated`, and `human_reviewed` states.
2. **Missing Database Entities & Migrations:** `08_DATABASE_SCHEMA.md` and Phase 5 require `datasets`, `dataset_samples`, `training_runs`, `experiments`, `evidence_items`, `geospatial_layers`, and `human_review_decisions` plus migration discipline.
3. **Monolithic `frontend/src/App.tsx` (611 lines):** All views, forms, and tabs live in one file, making a 10-module workstation unmaintainable. Must be decomposed into modular feature views (`CommandCentre`, `IncidentOperations`, `GeospatialIntelligence`, `VisionLab`, `AIWorkbench`, `ImpactAssessment`, `ResourceIntelligence`, `ReportsBriefings`, `ResearchLab`, `SystemAdmin`) and a shared component library.
4. **No Local Vector Embeddings:** `knowledge_service.py` uses TF-IDF only; needs Ollama local embeddings (`nomic-embed-text` or configured embedding model) with cosine vector search and graceful TF-IDF fallback when embedding model is not pulled.
5. **No PDF / JSON Report Export:** `report_service.py` writes `.md` only; needs valid binary PDF generation and structured JSON export.
6. **No Offline Geospatial Parsers:** `geo_service.py` lacks GeoJSON/GeoPackage (`.gpkg` SQLite) and TIFF/GeoTIFF IFD metadata inspection.
7. **Limited Test Coverage:** Only 2 tests exist in `backend/tests/test_end_to_end.py`; no dedicated unit tests for geospatial, dataset validation, RAG vector/citation integrity, or PDF/JSON export.

