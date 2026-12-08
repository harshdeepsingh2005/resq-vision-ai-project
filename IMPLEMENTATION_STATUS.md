> **Historical Snapshot (`2026-11-30`, ResQ-Vision AI baseline):** Preserved for audit history. For the current ResQ India implementation status, see [docs/IMPLEMENTATION_STATUS.md](docs/IMPLEMENTATION_STATUS.md).

# Implementation Status & Known Limitations

## Implemented & Verified
- **10-Module Dual-Theme UI:** All 10 navigation modules + 3-column Incident Investigation Workspace + Dark/Light mode (`tsc -b && vite build` passed).
- **FastAPI Backend & SQLite Schema:** All entities (`incidents`, `media`, `datasets`, `dataset_samples`, `model_versions`, `training_runs`, `experiments`, `cv_analyses`, `cv_reviews`, `knowledge_sources`, `knowledge_chunks`, `assessments`, `agent_events`, `evidence_items`, `geospatial_layers`, `resource_inventory`, `reports`, `human_review_decisions`, `audit_events`).
- **8-Agent Workflow & Safety Gates:** Tested end-to-end (`4 passed` in `pytest`).
- **Geospatial Inspection:** GeoJSON, GeoPackage (`.gpkg`), GeoTIFF IFD tags, bounding-box intersections, and Haversine distances.
- **Reports:** Markdown, JSON, and valid PDF 1.4 export with human approval workflow.

## Missing External Assets (Honest Disclosure)
- **Flood Dataset & Trained Weights:** `Sen1Floods11` / `FloodNet` / `WorldFloods` are not downloaded in the repository, and `ml/checkpoints/unet_flood_baseline.pt` has not been trained yet. The system explicitly labels CV predictions as `untrained` until you train on a real dataset.
- **Local Ollama Embedding Model:** `qwen2.5-coder:7b-instruct-q4_K_M` is installed locally; if `nomic-embed-text` is not pulled, RAG automatically uses local TF-IDF retrieval without error.

