# ResQ India — Evidence-Grounded Disaster Intelligence

**Multimodal Geospatial Flood Impact Assessment & Decision-Support Workstation**  
*Human-supervised, offline-first academic research prototype (PyTorch U-Net + 5-Agent Claim-Verified LLM/RAG Pipeline + Pan-India GIS).*

> **Safety Notice:** ResQ India is strictly an advisory decision-support prototype. Human review is mandatory. It does **not** replace NDMA/SDMA/DDMA statutory systems, dispatch emergency responders, issue public evacuation orders, or certify routes as safe.

---

## Key Capabilities

- **6-Section Product & Research UI (`frontend/`):** `Flood Watch`, `Ask ResQ AI` (conversational RAG + live river/prediction copilot), `Flood Incidents`, `Live Map`, `Reports`, and `Model Benchmarks` built with React, TypeScript, Tailwind CSS, MapLibre GL JS, and Deck.gl (with WebGL-less 2D SVG/HTML raster fallback and warm Light/Dark themes).
- **Pan-India GIS & Exposure (`backend/app/services/geospatial/`):** Shapely & `EPSG:7755` metric intersections over 36 Indian States/UTs, 735 Districts, 54 HydroRIVERS channels, 213 Natural Earth settlements, 916 OSM infrastructure features (`india_osm_critical_infra.geojson`), and WorldPop 1 km India population raster support (when mounted).
- **Multi-Sensor Satellite & Terrain (`backend/app/services/satellite/`, `ml/`):** Compact PyTorch U-Net (`ml/checkpoints/unet_flood_baseline.pt`, digest `4e6a509f7517d458`, `evaluated` on Sen1Floods11 + 68 Assam India S1Hand chips) with DEM slope & pre-flood water filtering, transparent RGBA flood overlays, GeoTIFF mask export, strict affine temporal comparison (`auto_resample` opt-in), and optional SanDisk external dataset integration (`S2Hand`, `JRCWaterHand`, Copernicus DEM GLO-30, multi-date Sentinel-2 L2A).
- **5-Agent Claim-Verified Workflow & Hybrid RAG (`backend/app/services/agents/`, `rag/`):** Sequential typed pipeline (`evidence_extraction` → `geospatial_context` → `impact_assessment` → `evidence_verification` → `report_synthesis`) classifying claims as `VERIFIED`, `INFERRED`, `CONFLICTING`, `UNVERIFIED`, or `UNKNOWN`, backed by local Ollama (`127.0.0.1:11434`) with deterministic offline fallback and `pgvector` + TF-IDF hybrid RAG over NDMA/CWC/NRSC/UNDRR/WMO references.
- **Controlled Research & Ablation Suite (`experiments/`):** Reproducible Arm A (`Standalone`) vs Arm B (`+RAG`) vs Arm C (`5-Agent Verified`) + 4 ablations (`w/o RAG`, `w/o Geospatial`, `w/o Verifier`, `Single-Agent Mode`).

---

## Running Locally

```zsh
# Backend (Terminal 1)
.venv/bin/uvicorn backend.app.main:app --host 127.0.0.1 --port 8000

# Frontend (Terminal 2)
cd frontend && npm run dev -- --host 127.0.0.1 --port 5173
```

- **Frontend:** http://127.0.0.1:5173/
- **Backend API Docs:** http://127.0.0.1:8000/docs

---

## Running Tests & Benchmarks

```zsh
# Full backend test suite (19 tests)
.venv/bin/python -m pytest -v backend/tests/

# Frontend TypeScript check & production build
cd frontend && npm run build

# Reproducible Arm A/B/C + Ablation benchmarks
.venv/bin/python experiments/run_research_benchmarks.py
```

---

## Documentation Index

**Authoritative Current Documentation (`docs/`):**
- [docs/IMPLEMENTATION_STATUS.md](docs/IMPLEMENTATION_STATUS.md) — **Single source of truth** for current verified status & limitations
- [docs/RESQ_INDIA_ARCHITECTURE.md](docs/RESQ_INDIA_ARCHITECTURE.md) — System & 5-agent architecture
- [docs/RESEARCH_PROTOCOL.md](docs/RESEARCH_PROTOCOL.md) — Hypotheses, experimental arms, and recorded results
- [docs/DATA_SOURCES.md](docs/DATA_SOURCES.md) — Local & external datasets, licences, and governance
- [docs/MODEL_CARD.md](docs/MODEL_CARD.md) & [docs/DATASET_CARD.md](docs/DATASET_CARD.md)

**Historical Baseline Snapshots (`cdb6448`, `2026-11-30`):**
- [AUDIT_REPORT.md](AUDIT_REPORT.md), [EXISTING_FEATURES.md](EXISTING_FEATURES.md), [TECHNICAL_DEBT.md](TECHNICAL_DEBT.md), [IMPLEMENTATION_STATUS.md](IMPLEMENTATION_STATUS.md)
