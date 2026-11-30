# ResQ-Vision AI — Disaster Intelligence Operations Centre

**Multimodal Disaster Intelligence and Agentic Emergency Response Platform**  
*Human-supervised, offline-first academic research prototype (Deep Learning for Computer Vision + Large Language Models & Agentic AI).*

> **Safety Notice:** ResQ-Vision AI is strictly an advisory decision-support workstation. It does **not** dispatch emergency responders, issue public evacuation orders, or certify routes as safe.

## Key Capabilities

- **10-Module Operations Workstation (Dark & Light Modes):** Command Centre, Incident Operations (3-column investigation workspace), Geospatial Intelligence, Vision Laboratory, AI Intelligence Workbench, Impact Assessment, Resource Intelligence, Reports & Briefings, Research Laboratory, and System Administration.
- **Computer Vision (`ml/`):** Compact PyTorch U-Net for flood-extent semantic segmentation (`rgb` and `sar_dual_pol` preprocessing, leakage-checked event-split manifest validation, IoU/Dice/F1/Confusion Matrix evaluation, and explicit `untrained` / `trained` / `evaluated` maturity tracking).
- **Offline Geospatial Intelligence:** Local GeoJSON, OGC GeoPackage (`.gpkg`), and GeoTIFF IFD metadata inspection, WGS84 bounding-box intersections, and straight-line proximity calculations with zero external map-tile or geocoding dependencies.
- **8-Agent Workflow & Local RAG (`backend/`):** Sequential 8-node workflow (`input_validation` → `vision_interpretation` → `evidence_analysis` → `rag_research` → `geospatial_analysis` → `impact_assessment` → `response_planning` → `safety_validation`) backed by local Ollama (`127.0.0.1:11434`) and local Markdown/PDF RAG indexing with TF-IDF + Ollama vector hybrid search.
- **Evidence-Linked Reports:** Versioned report generation with human approval gates and **PDF**, **JSON**, and **Markdown** exports.

## Running Locally

```bash
# 1. Activate Python environment & start backend + frontend
. .venv/bin/activate
./scripts/run_dev.sh
```

- **Frontend:** http://localhost:5173
- **Backend API:** http://127.0.0.1:8000/docs

## Running Tests

```bash
.venv/bin/python -m pytest -v backend/tests/test_end_to_end.py
cd frontend && npm run build
```

## Documentation Index

- [AUDIT_REPORT.md](AUDIT_REPORT.md) / [EXISTING_FEATURES.md](EXISTING_FEATURES.md) / [TECHNICAL_DEBT.md](TECHNICAL_DEBT.md)
- [IMPLEMENTATION_STATUS.md](IMPLEMENTATION_STATUS.md)
- [DEMO_GUIDE.md](DEMO_GUIDE.md)
- [docs/OFFLINE_INSTALL.md](docs/OFFLINE_INSTALL.md)
- [docs/MODEL_CARD.md](docs/MODEL_CARD.md) & [docs/DATASET_CARD.md](docs/DATASET_CARD.md)
- [DESIGN.md](DESIGN.md) & [PRODUCT.md](PRODUCT.md)

