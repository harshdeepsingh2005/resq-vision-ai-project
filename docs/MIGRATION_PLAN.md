# ResQ India — Migration Plan

This document specifies the phase-by-phase, non-destructive transformation from the current ResQ-Vision codebase (`c7c1ae3`) into **ResQ India — Evidence-Grounded Disaster Intelligence**.

---

## Pre-Migration Safeguards & Constraints

1. **Hardware & Storage Budget:** MacBook Air M4, 16 GB unified memory, macOS, ~19 GiB free disk (`/System/Volumes/Data`). Never install heavy Docker clusters or download multi-gigabyte uncurated archives blindly.
2. **Non-Destructive Database Policy:** Back up `runtime/resqvision.db` (`cp runtime/resqvision.db runtime/resqvision.db.bak`) before any schema evolution. Keep SQLite compatibility for lightweight unit tests (`pytest` isolated fixtures) while adopting PostgreSQL 18 + PostGIS + pgvector for the main geospatial/vector database.
3. **Offline-First Policy:** No external map tiles, cloud LLM APIs, or live scraping of restricted portals (`NDEM`, protected `CWC`/`Bhuvan` endpoints).
4. **Regression Gate:** Every phase ends by running backend tests, frontend typecheck + production build, and verifying real output (zero mocked results claimed as real).

---

## Phased Execution Sequence

### Phase 0 — Repository Audit & Architecture Documentation (Current Phase)
- **Deliverables:**
  - `docs/RESQ_INDIA_ARCHITECTURE.md`
  - `docs/MIGRATION_PLAN.md`
  - `docs/IMPLEMENTATION_STATUS.md`
  - `docs/RESEARCH_PROTOCOL.md`
  - `docs/DATA_SOURCES.md`
- **Exit Gate:** All files classified accurately (`RETAIN`/`REFACTOR`/`REPLACE`/`REMOVE`/`NOT YET IMPLEMENTED`); zero fabricated claims.

### Phase 1 — India Data Pipeline & Geospatial Database
- **Backend & System Dependencies:**
  - Verify/install Homebrew `postgis`, `pgvector`, and Python packages (`rasterio`, `shapely`, `geopandas`, `psycopg[binary]`, `pgvector`) into `.venv` (verifying binary wheels for arm64 macOS and disk usage before install).
  - Add Alembic migrations (or idempotent SQL/DDL migration scripts) and back up `runtime/resqvision.db`.
- **India Spatial Context & Data:**
  - Add Pan-India state & district boundary GeoJSON/PostGIS layer (with explicit source & licence recorded in `DATA_SOURCES.md`).
  - Add India river network layer (derived from open HydroRIVERS / Natural Earth / OSM India open extracts) and flood-atlas historical reference metadata (`NRSC Flood Affected Area Atlas 1998–2022`).
  - Update `import_sen1floods11_scenes()` to prioritise/index all **68 local India (Assam) Sen1Floods11 S1Hand chips** alongside validation fixtures rather than stopping after 40 alphabetical `Ghana_*` chips.
  - Fix `sen1floods11_manifest.csv` event-grouping semantics so `validate_manifest()` works cleanly without false positives or genuine event leakage across splits.
  - Replace `coarse_bbox_screening` with `Shapely`/`PostGIS` true geometry intersections (`analyze_exposure()` & GIS context queries) while keeping explicit missing-layer disclosures.
- **Verification Gate:** Spatial intersection unit tests (Assam polygon vs river/district vs non-intersecting polygon), India scene indexing check, GeoTIFF CRS/resampling tests (`rasterio`).

### Phase 2 — Evidence Model & Hybrid pgvector RAG
- **Schema & Contracts:**
  - Implement canonical Claim & Uncertainty schema (`claim_id`, `claim_text`, `claim_category`, `source_references`, `source_timestamps`, `geographic_reference`, `evidence_type`, `verification_status` in `{VERIFIED, INFERRED, CONFLICTING, UNVERIFIED, UNKNOWN}`, `uncertainty_note`, `reviewer_decision`).
  - Migrate `KnowledgeChunk` vector storage to `pgvector` (keeping deterministic TF-IDF fallback when PostgreSQL/Ollama embeddings are unavailable).
- **India Knowledge Corpus:**
  - Expand `knowledge/source_register.csv` with verifiable Indian disaster-management & hydrology texts (`NDMA Flood Guidelines`, `CWC Flood Forecasting reference`, `NRSC Flood Atlas documentation`, `UNDRR`, `WMO`) and section/page metadata; install `pypdf` for reliable PDF extraction.
- **Verification Gate:** Retrieval evaluation (`Recall@k`, `MRR`) unit tests on curated India flood queries; verify vector + lexical parity.

### Phase 3 — 5-Agent Evidence-Grounded Reasoning & Verification
- **Backend Refactor:**
  - Split `backend/app/api/routes.py` (1,367 lines) into modular domain routers under `backend/app/api/`.
  - Refactor `backend/app/services/agents/orchestrator.py` into 5 distinct, strongly typed agents:
    1. `evidence_extraction.py`
    2. `geospatial_context.py` (deterministic GIS tools only)
    3. `impact_assessment.py`
    4. `evidence_verification.py` (claim-level support, contradiction detection, citation verification)
    5. `report_synthesis.py`
  - Implement controlled execution modes for **Arm A (Standalone LLM)**, **Arm B (LLM + RAG)**, and **Arm C (Proposed 5-Agent Evidence-Grounded System)** plus ablation flags (`no_rag`, `no_verifier`, `no_geo`).
  - Upgrade `report_service.py` PDF/JSON/GeoJSON exports to include claim-level verification tables and human review decisions.
- **Verification Gate:** Per-agent schema/unit tests, contradiction detection tests, fabricated citation rejection tests, end-to-end 5-agent workflow test.

### Phase 4 — Computer Vision Training & Inference Integration
- **ML Pipeline:**
  - Verify Apple Silicon `mps` availability on host runtime (`ml/src/inference/predictor.py`, `ml/src/training/train.py`).
  - Evaluate `ml/checkpoints/unet_flood_baseline.pt` separately on the held-out **India (Assam)** Sen1Floods11 test subset (`IoU`, `Dice`, `Precision`, `Recall`).
  - Implement raster co-registration / resampling (`rasterio.warp.reproject`) for pre-event vs post-event comparison where aligned scenes or Sentinel-2 optical pairs are imported.
  - Integrate structured experiment tracking (`ExperimentRun` JSON artifacts + `mlflow` if lightweight local install succeeds cleanly).
- **Verification Gate:** Per-region India evaluation metrics recorded strictly from real test runs; temporal co-registration tests.

### Phase 5 — Frontend Redesign (Hybrid Command Centre + Research Lab)
- **Tooling Setup:**
  - Install `tailwindcss` and `@deck.gl/core` / `@deck.gl/layers` / `@deck.gl/mapbox` in `frontend/package.json`.
  - Keep MapLibre worker asset bundling (`setWorkerUrl`) and 2D fallback compatibility.
- **6-Section Redesign (`App.tsx` split into clean pages/components):**
  1. **National Overview**: Pan-India MapLibre+Deck.gl map, state/district navigation, flood layers, incident filter, data-source readiness matrix.
  2. **Incident Intelligence (3-Column Centrepiece)**: Left (metadata, timeline, data sources), Centre (interactive MapLibre+Deck.gl map, S1/S2 imagery, flood mask overlays, GIS layers, before/after swipe/opacity), Right (AI assessment split by Verified / Inferred / Conflicting / Unknown claims, citations, human review controls).
  3. **Geospatial Explorer**: Multi-layer map, raster overlays, India admin boundaries, river networks, settlement intersections, spatial query inspector.
  4. **AI Investigation**: Interactive local LLM investigation, retrieval provenance, 5-agent execution trace, citation inspection, conflicting-source view, Arm A/B/C comparison trigger.
  5. **Research Laboratory**: Dataset manifests & validation, U-Net metrics (overall + Assam/India), Arm A/B/C & ablation experiment comparison tables (real recorded runs only).
  6. **Reports & Audit**: Human review queue, source provenance history, export to PDF/JSON/GeoJSON, immutable audit trail.
- **Visual Verification Gate:** TypeScript + `vite build` + visual inspection in headless/real browser across dark navy command theme and all 6 sections.

### Phase 6 — Research Evaluation & Experiments
- **Evaluation Harness:**
  - Build reproducible evaluation dataset/benchmark cases (India flood incidents + gold evidence statements + known contradictions + spatial ground truth).
  - Run controlled comparisons: **Arm A vs Arm B vs Arm C** and ablations (`w/o RAG`, `w/o Verification Agent`, `w/o Geospatial Context`, `Single-agent vs 5-agent`).
  - Record exact latency, token counts, RAM/RSS, `Supported Claim Rate`, `Unsupported Claim Rate`, `Citation Precision/Coverage`, `Contradiction Detection`, and `Spatial Consistency`.
- **Verification Gate:** All metrics exported as immutable JSON/CSV under `experiments/results/` with exact reproduction CLI commands.

### Phase 7 — Final Verification & Research Paper / Viva Deliverables
- Re-run full automated test suite (unit + integration + E2E), frontend production build, offline-mode verification, and end-to-end 12-step Definition of Done walkthrough on a real Indian flood incident.
- Update `docs/IMPLEMENTATION_STATUS.md` and prepare manuscript/documentation tables directly from verified experiment files.
