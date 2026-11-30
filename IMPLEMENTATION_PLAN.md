# Implementation Plan — ResQ-Vision AI Overhaul

## Phase 1: Database & Backend Architecture (Phase 5)
- Expand `backend/app/models/entities.py` with `Dataset`, `DatasetSample`, `TrainingRun`, `Experiment`, `EvidenceItem`, `GeospatialLayer`, and `HumanReviewDecision`.
- Add Alembic-compatible schema initialization & migration script (`backend/app/db/migrations.py`).
- Expand `/api/v1` routes for datasets, training runs, experiments, geospatial layers, resource CRUD, Ollama runtime/models, system diagnostics, and PDF/JSON report exports.

## Phase 2: Computer Vision & Geospatial Rebuild (Phase 3)
- Upgrade `ml/` with Sen1Floods11 / FloodNet / WorldFloods manifest & validation support, SAR 2-channel + RGB 3-channel preprocessing, confusion matrix + F1/IoU/Dice/Precision/Recall metrics, and model state classification (`untrained` | `trained` | `evaluated` | `human_reviewed`).
- Upgrade `backend/app/services/geospatial/geo_service.py` with GeoJSON, GeoPackage (`.gpkg`), and TIFF/GeoTIFF metadata parsing, spatial area & bounding-box intersection calculations, and CRS reporting.

## Phase 3: Local LLM, RAG & 8-Agent Orchestration (Phase 4 & 6)
- Upgrade `knowledge_service.py` with local PDF text extraction (pure-Python/installed parser), Ollama `/api/embeddings` vector indexing with TF-IDF hybrid fallback, and source validation.
- Implement the 8-agent workflow (`input_validation`, `vision_interpretation`, `evidence_analysis`, `rag_research`, `geospatial_analysis`, `impact_assessment`, `response_planning`, `safety_validation`) with typed shared state, persisted `AgentExecution`/`AgentEvent` records, Ollama model verification, and strict safety/provenance enforcement.

## Phase 4: Enterprise Geospatial Workstation UI/UX (Phase 1 & 2)
- Build dual-theme (`dark` + `light`) CSS token system in `frontend/src/styles/tokens.css` and `app.css`.
- Implement all 10 navigation modules and the 3-column adjustable split-panel Incident Investigation Workspace.

## Phase 5: Comprehensive Testing & Documentation (Phase 7 & 8)
- Expand `backend/tests/` for ML, CV, Geospatial, RAG, Agents, Safety, Reports, and API CRUD.
- Verify frontend `tsc -b && vite build`, live server endpoints, and write `README.md`, `DEMO_GUIDE.md`, `IMPLEMENTATION_STATUS.md`, and `docs/`.

