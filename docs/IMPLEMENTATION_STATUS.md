# ResQ India — Current Implementation Status

**Last Verified:** 2026-12-08  
**Verification Standard:** Every status entry below reflects actual code, database state, test output, Obscura browser screenshots, and executed experiment JSON files on this workstation.

---

## 1. Verified Implemented & Working Capabilities

| Capability | Verification Evidence | Remaining Scope / Caveats |
|---|---|---|
| **FastAPI Backend, SQLite + PostgreSQL/pgvector & Alembic** | Dual-compatible Alembic schema (`943fb81f0eea`, `2388c7c9fd28`) applied to both SQLite (`runtime/resqvision.db`) and PostgreSQL 18 (`resq_india` with `pgvector 0.8.7`). `pytest` (`19 passed` in `10.47s`). | Local desktop runs SQLite by default (`DATABASE_URL`); PostgreSQL + `pgvector` runs on `localhost:5432`. Auth uses local analyst session (`user-local-analyst`). |
| **Pan-India GIS Layers & Shapely/EPSG:7755 Engine** | `ml/data/india_gis/` & `frontend/public/geo/india/` contain 36 ADM1 States/UTs (`DataMeet` CC BY 2.5 IN), 735 ADM2 Districts (`geoBoundaries` ODbL 1.0), 54 rivers (`HydroRIVERS` PD), and 213 settlements (`Natural Earth` PD). `query_india_spatial_context` & Shapely `exposure_service` verified in `test_phase1_india_gis.py`. | Natural Earth `places` points carry `pop_max` gazetteer metadata only — no gridded census population raster (WorldPop/GHSL) is bundled, so population exposure returns `UNKNOWN` (`null`). |
| **Sen1Floods11 India Indexing, Rasterio Resampling & U-Net Eval** | `120` Sentinel-1 SAR scenes seeded (`68` Assam India `2016-08-12` S1Hand chips prioritized first in `/api/v1/satellite/scenes`). Zero-leakage `sen1floods11_india_holdout_manifest.csv` (`446` samples: `277` train / `86` val / `83` test). `ml/reports/india_assam_evaluation.json`: `68` chips (`mean_iou: 0.7274`, `class_1_dice: 0.6919`); `28` unseen Assam chips (`mean_iou: 0.8001`, `class_1_dice: 0.8090`, `weights_digest: 284e0a212a79e215`). | Inference ran on CPU (`mps_available: false` in current PyTorch env). Pre/post temporal differencing defaults to strict grid matching with opt-in `auto_resample=true` bilinear/nearest `rasterio.warp.reproject`. |
| **India Disaster RAG Corpus & Retrieval Metrics** | `6` sources (`18` chunks across NDMA, CWC, NRSC Flood Atlas, UNDRR, WMO) indexed with `pypdf` section parser + `pgvector`/TF-IDF hybrid search. Gold retrieval evaluation (`6` queries): `Recall@1 = 0.8333`, `Recall@3 = 0.8333`, `Recall@5 = 1.0000`, `MRR = 0.875`. | Corpus comprises structured analytical markdown references authored from official methodologies; full external NDMA/CWC PDF archives are not bundled in repo. |
| **5-Agent Reasoning, Claim Verification & Human Sign-Off** | Modular pipeline (`evidence_extraction` -> `geospatial_context` -> `impact_assessment` -> `evidence_verification` -> `report_synthesis`) supports Arm A / B / C and 4 ablations (`test_phase3_agents.py`, `investigation.py`). Per-claim `Approve`/`Edit`/`Reject` workflow + Markdown/JSON/PDF report export. | Contradiction checks cover narrative-vs-CV and narrative-vs-India-ADM1 state consistency (`CONFLICTING`); open semantic fact-checking still depends on Ollama or human review. |
| **ResQ India 6-Section Frontend (Tailwind + MapLibre + Deck.gl)** | `cd frontend && npm run build` (`tsc -b && vite build`) succeeded (`6.41s`). Verified live across all 6 routes (`National Overview`, `Incident Intelligence` 3-col workstation, `Geospatial Explorer`, `AI Investigation`, `Research Laboratory`, `Reports & Audit`) on desktop (`1440x900`) and mobile (`390x844`) + Light/Dark modes in Obscura (`200`/`201` on all requests). | Obscura headless lacks WebGL2, verifying the 2D SVG Pan-India fallback cleanly; WebGL2 Deck.gl `MapboxOverlay` acceleration is wrapped in `try/catch` for Chromium WebGL2 browsers. |
| **Controlled Benchmark & Live Ollama Suite (Phase 6)** | `experiments/run_research_benchmarks.py --live-ollama` completed cleanly, producing `experiments/results/benchmark_summary.json` and `.csv`, tested in `test_phase6_research_eval.py`. | Evaluated on `3` curated Indian flood scenarios (Assam, Bihar seeded conflict, Punjab sparse telemetry); full empirical validation across Bihar/Punjab Sentinel-1 imagery requires acquiring external scenes. |

---

## 2. Explicit Scope Boundaries & Unacquired Assets

Due to the local ~15–18 GiB disk constraint and offline-first compliance policy:
- **Sentinel-2 Optical (`S2Hand`), `FloodNet`, and `Landslide4Sense` imagery archives** are registered as dataset manifests (`not_downloaded` / unavailable locally) and are not stored on disk.
- **Live external telemetry** (CWC gauge hydrographs, IMD rainfall grids, NASA FIRMS, Copernicus DEM tiles, WorldPop census rasters) is intentionally **not scraped** or mocked; any unavailable telemetry is explicitly surfaced as `UNKNOWN`.

---

## 3. Target Definition-of-Done Status

| Step | Readiness |
|---|---|
| 1. Select / create an Indian flood incident | **Ready** (`+ Assam Flood Sample` & custom incident modal across all 36 States/UTs) |
| 2. Load Sentinel-1 SAR & Indian GIS layers | **Ready** (`68` Assam S1Hand scenes prioritized + ADM1/ADM2/Rivers/Settlements) |
| 3. Display evidence on interactive map | **Ready** (MapLibre + Deck.gl overlay + WebGL-less 2D SVG Pan-India fallback) |
| 4. Run flood segmentation inference & GeoTIFF export | **Ready** (Calibrated U-Net `284e0a212a79e215` + Assam metrics disclosed) |
| 5. Extract deterministic Indian spatial context | **Ready** (Shapely point-in-polygon + `EPSG:7755` metric distances) |
| 6. Retrieve relevant NDMA/CWC/NRSC guidance | **Ready** (`Recall@5 = 1.0`, `MRR = 0.875`) |
| 7. Run 5-agent LLM evidence-analysis workflow | **Ready** (Local Ollama `qwen2.5-coder:7b-instruct-q4_K_M` + deterministic fallback) |
| 8. Verify individual claims & detect contradictions | **Ready** (`VERIFIED` / `INFERRED` / `CONFLICTING` / `UNVERIFIED` / `UNKNOWN`) |
| 9. Human claim & assessment review | **Ready** (`Approve` / `Edit` / `Reject` per claim + assessment sign-off) |
| 10. Export evidence-linked report | **Ready** (Claim-grouped Markdown, JSON, PDF + GeoJSON exports) |
| 11. Run reproducible research & ablation suite | **Ready** (`experiments/run_research_benchmarks.py` + `Research Laboratory` UI) |
