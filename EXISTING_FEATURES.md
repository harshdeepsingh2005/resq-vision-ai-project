> **Historical Snapshot (`cdb6448`, `2026-11-30`):** Preserved for audit history. For current verified status, see [docs/IMPLEMENTATION_STATUS.md](docs/IMPLEMENTATION_STATUS.md).

# Existing Features Inventory (Baseline `cdb6448`)

| Feature / Module | Classification | Notes |
|---|---|---|
| Incident CRUD & Archive (`POST/GET/PATCH /incidents`) | Implemented and verified | Tested in `test_end_to_end.py` |
| Media Upload Validation (PNG/JPEG/TIFF magic bytes, size, pixel limit) | Implemented and verified | Tested in `test_end_to_end.py` |
| PyTorch `UNet` Architecture (`ml/src/models/unet.py`) | Implemented and verified | Forward shape & finite output verified |
| U-Net Training & Evaluation (`train.py`, `evaluate.py`) | Implemented but unverified | Code present; never executed against a real dataset; no checkpoint on disk |
| CV Overlay Generation & Immutable `CVReview` | Implemented and verified | Tested in `test_end_to_end.py` |
| Sen1Floods11 / FloodNet / SAR Preprocessing | Missing | No dataset ingestion or dual-pol SAR handling |
| Vision Laboratory & Experiment Tracking | Missing | No `datasets`, `training_runs`, or `experiments` entities/UI |
| Geospatial Intelligence (GeoTIFF, GeoJSON, GeoPackage, Intersections) | Partially implemented | Only Haversine distance + static SVG crosshair exist |
| Local RAG Corpus & TF-IDF Search (`knowledge/`) | Implemented and verified | 3 Markdown docs indexed; active-source filtering works |
| Local Embeddings & PDF Document Ingestion | Missing | No Ollama `/api/embeddings` vector index or PDF extraction |
| 8-Agent Orchestrator & Ollama Health/Inventory | Partially implemented | 6-node workflow exists; lacks Ollama model check, Vision/Impact nodes, and latency/token telemetry |
| Resource Inventory & Proximity Analysis | Partially implemented | `ResourceInventory` table & `GET /resources` exist; no CRUD UI or proximity UI |
| Reports Export (PDF + JSON + Markdown) | Partially implemented | Markdown export & approval exist; PDF and JSON exports are missing |
| 10-Module Workstation UI + Dark/Light Theme | Missing | Only 3-section dark UI exists |
| Split-Panel Investigation Workspace | Partially implemented | 7 flat tabs exist; lacks resizable/3-column investigation layout |
| System Administration (Storage, Memory, Hardware, Logs) | Missing | Only `/api/v1/health` exists |

