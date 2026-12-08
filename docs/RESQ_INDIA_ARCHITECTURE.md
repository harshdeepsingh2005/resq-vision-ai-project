# ResQ India — Architecture & Component Audit

**Product:** ResQ India — Evidence-Grounded Disaster Intelligence  
**Category:** Multimodal geospatial disaster intelligence & decision support (academic research platform)  
**Scope:** Pan-India (initial hazard focus: Floods; initial empirical validation: Assam, Bihar, Punjab & Haryana subject to data availability)  
**Core Workflow:** **See the evidence -> Analyse the evidence -> Verify the findings -> Produce a traceable assessment**  
**Role Disclaimer:** ResQ India functions strictly as an analytical layer that complements existing Indian disaster-management systems (NDMA, SDMAs, CWC, NRSC/ISRO); it does not replace statutory operations or issue autonomous dispatch/evacuation orders.

---

## 1. Repository Component Classification Audit

Every component observed in the current repository (`c7c1ae3` + local working-tree fixes) is classified strictly as `RETAIN`, `REFACTOR`, `REPLACE`, `REMOVE`, or `NOT YET IMPLEMENTED`.

### 1.1 Backend (`backend/`)

| Component / File | Observed Current State | Classification | Rationale & Target Role |
|---|---|---|---|
| `backend/app/main.py` | FastAPI modular monolith entrypoint, lifespan seeding (`sync_knowledge_corpus`, `_seed_dataset_catalogue`, `import_sen1floods11_scenes`), CORS, error handlers | **REFACTOR** | Retain FastAPI modular monolith; migrate startup seeding to explicit CLI/DB migration hooks and prioritise Pan-India scenes instead of alphabetical first-40 `Ghana_*` truncation. |
| `backend/app/core/config.py` | Pydantic `BaseSettings` with offline-first flags (`allow_remote_inference=False`, `allow_auto_model_pull=False`), SQLite default URL, runtime directories | **REFACTOR** | Retain offline-first config guardrails; add PostgreSQL/PostGIS/pgvector DSN options, experiment output dirs, and India validation config while keeping SQLite fallback for lightweight unit tests. |
| `backend/app/db/session.py` | SQLAlchemy 2 engine (`sqlite:///./runtime/resqvision.db`) and `SessionLocal` | **REFACTOR** | Support PostgreSQL + PostGIS + pgvector cleanly alongside isolated test sessions; add Alembic/non-destructive migrations. |
| `backend/app/models/entities.py` | 20 SQLAlchemy tables (`User`, `Incident`, `Media`, `Dataset`, `DatasetSample`, `ModelVersion`, `TrainingRun`, `Experiment`, `CVAnalysis`, `CVReview`, `KnowledgeSource`, `KnowledgeChunk`, `Assessment`, `AgentEvent`, `EvidenceItemRecord`, `GeospatialLayer`, `ResourceInventory`, `Report`, `HumanReviewDecision`, `AuditEvent`, `SatelliteScene`, `RasterProduct`, `RasterProcessingJob`, `MapExport`) | **REFACTOR** | Strong core schema; refactor `KnowledgeChunk` from JSON float lists to `pgvector` embeddings, add spatial geometry/extent columns (PostGIS when enabled), Indian admin boundary/river/atlas tables, structured `ClaimRecord` (`VERIFIED`/`INFERRED`/`CONFLICTING`/`UNVERIFIED`/`UNKNOWN`), and Research Evaluation run tables (Arms A/B/C & ablations). |
| `backend/app/schemas/contracts.py` | Pydantic v2 contracts (`EvidenceItem`, `AssessmentOutputContract`, `ResponsePlanContract`, review schemas) | **REFACTOR** | Expand `EvidenceItem` into claim-level verification contract (`claim_id`, `claim_text`, `claim_category`, `source_references`, `source_timestamps`, `geographic_reference`, `evidence_type`, `verification_status`, `uncertainty_note`, `reviewer_decision`). |
| `backend/app/api/routes.py` | 1,367-line single router file (~37 endpoints); `get_current_user` returns hardcoded `analyst@resqvision.local` | **REFACTOR** | Split into domain routers (`incidents.py`, `satellite.py`, `geospatial.py`, `investigation.py`, `research.py`, `reports.py`, `system.py`) while preserving modular monolith deployment; replace hardcoded demo actor with explicit session/reviewer identity handling. |
| `backend/app/services/agents/orchestrator.py` | 8-node sequential orchestrator; primarily deterministic Python logic with optional 2-sentence Ollama JSON summary call and basic regex safety gate | **REFACTOR** | Refactor into the 5 single-responsibility typed agents: (1) Evidence Extraction, (2) Geospatial Context, (3) Impact Assessment, (4) Evidence Verification, (5) Report Synthesis; enforce claim-level verification, contradiction detection, and Arms A/B/C toggles. |
| `backend/app/services/rag/knowledge_service.py` | CSV-registered Markdown/PDF ingestion (`pypdf` optional fallback), TF-IDF + optional Ollama embedding cosine similarity stored in JSON | **REFACTOR** | Upgrade chunking (page/paragraph/section metadata), require clean `pypdf`/structured extraction, index vectors into `pgvector` (with deterministic lexical fallback preserved for degraded/CPU offline tests), and track retrieval provenance (`Recall@k`, `MRR` support). |
| `backend/app/services/geospatial/geo_service.py` | Pure-Python haversine, bbox intersection, equirectangular ring area, GeoPackage sqlite reader, TIFF IFD tag reader | **REFACTOR** | Keep lightweight fallbacks; integrate `Shapely` + `GeoPandas` + PostGIS for true polygon/line/point spatial intersections (India states/districts, rivers, settlements, flood masks) instead of bbox-only checks. |
| `backend/app/services/geospatial/exposure_service.py` | Reads GeoJSON strictly under `runtime/exposure` and runs `coarse_bbox_screening` (`bbox_intersects` only) | **REFACTOR** | Upgrade from `coarse_bbox_screening` to true polygon/line intersection using `Shapely` / PostGIS for Indian admin units, river buffers, and open settlement/infrastructure layers, while retaining honest limitation labels whenever datasets are absent. |
| `backend/app/services/satellite/satellite_service.py` | GeoTIFF GeoKey (`34735`) + tiepoint `(I,J)` + affine extraction, WGS84 mean-lat ellipsoidal area, S1 VV/VH/thresh PNG + GeoTIFF mask export, strict temporal affine validation; S2/Landsat/DEM/GPM functions are numpy array helpers with no catalogue ingestion | **REFACTOR** | Retain tested GeoKey/tiepoint/affine guards; integrate `rasterio` for multi-CRS reprojection, exact raster resampling/co-registration for before/after scenes, and India Sentinel-1/Sentinel-2 pipeline ingestion. |
| `backend/app/services/satellite/providers.py` | Provider registry (`sentinel1` offline_ready=True; `sentinel2`, `landsat`, `copernicus_dem`, `gpm_imerg`, `nasa_firms` offline_ready=False) | **RETAIN** | Good adapter abstraction; activate `sentinel2` and `copernicus_dem` once India regional assets are imported and validated. |
| `backend/app/services/reports/report_service.py` | Structured JSON, Markdown, and zero-dependency Latin-1 PDF 1.4 generator (`render_simple_pdf` wraps lines at 95 chars) | **REFACTOR** | Extend report payload with claim-level verification statuses (`VERIFIED` / `INFERRED` / `CONFLICTING` / `UNVERIFIED` / `UNKNOWN`), claim citations, human review log, and cleaner multi-section PDF layout. |
| `backend/app/services/storage.py` | Magic-byte / MIME / dimension validation for uploaded media | **RETAIN** | Solid input-validation boundary. |
| `backend/tests/test_end_to_end.py` | 9 integration & unit tests (just fixed locally so `isolated_runtime` uses temp SQLite instead of wiping `runtime/resqvision.db`) | **REFACTOR** | Retain and split into unit, agent, RAG, geospatial, API, and end-to-end tests per module. |

### 1.2 Machine Learning & Data (`ml/`, `knowledge/`, `scripts/`)

| Component / File | Observed Current State | Classification | Rationale & Target Role |
|---|---|---|---|
| `ml/src/models/unet.py` | 4-stage `UNet` (in_channels=3, num_classes=2, base_channels=32) | **RETAIN** | Appropriate footprint for 16 GB Apple Silicon; optional encoder upgrades can be benchmarked cleanly in Phase 4. |
| `ml/src/datasets/flood_dataset.py` | SAR dual-pol `(VV, VH, diff)` normalization + RGB preprocessing + `validate_manifest()` | **REFACTOR** | `validate_manifest()` currently returns `valid: False` on `sen1floods11_manifest.csv` because region names (`India`, `Ghana`, etc.) span splits (`event_leakage_detected: True`); align manifest event IDs cleanly (chip/sub-event vs Sen1Floods11 canonical split policy) and add India holdout validation split. |
| `ml/src/training/train.py` & `ml/src/evaluation/evaluate.py` | Reproducible U-Net training & metric computation (`IoU`, `Dice`, `Precision`, `Recall`, confusion matrix ignoring `255`) | **REFACTOR** | Retain core metrics & MPS/CPU support; add per-region Indian validation breakdown (Assam/Bihar/Punjab) and structured experiment logging. |
| `ml/src/inference/predictor.py` | PyTorch inference + translucent Cyan overlay; loads `ml/checkpoints/unet_flood_baseline.pt` | **RETAIN** | Preserves explicit maturity state (`untrained`/`trained`/`evaluated`), uncalibrated score warnings, and digest verification. |
| `ml/checkpoints/unet_flood_baseline.pt` & `ml/reports/sen1floods11_training_summary.json` | Real trained checkpoint (`weights_digest: 284e0a212a79e215`, `mean_iou: 0.7838`, `class_1_iou: 0.6316`) | **RETAIN** | Verified trained baseline on Sen1Floods11 SAR (`device: cpu` in summary; re-benchmark on MPS in Phase 4). |
| `ml/data/raw/Sen1Floods11/` | 446 local S1Hand + LabelHand GeoTIFFs including **68 real India (Assam `2016-08-12`, `[92.40, 25.71, 93.97, 27.32]`) chips**; `S2Hand` absent | **REFACTOR** | Actively index India S1Hand chips first and support optional S2Hand download for Assam/Bihar/Punjab test cases. |
| `knowledge/*.md` & `knowledge/source_register.csv` | 3 short synthetic/summary Markdown files (`ndma_flood_guidance.md` 11 lines, UNDRR, WMO) | **REPLACE / EXPAND** | Replace toy excerpts with richer verifiable India disaster-management & hydrology sources (NDMA Flood Guidelines sections, CWC flood forecasting/station metadata docs, NRSC Flood Atlas 1998–2022 documentation, UNDRR/WMO) with section-level provenance. |
| `scripts/download_sen1floods11.py` & `scripts/run_dev.sh` | GCS S1Hand downloader + basic uvicorn/vite launcher | **REFACTOR** | Add India data ingestion, PostgreSQL/PostGIS setup, and reproducible experiment runner scripts. |

### 1.3 Frontend (`frontend/`)

| Component / File | Observed Current State | Classification | Rationale & Target Role |
|---|---|---|---|
| `frontend/src/App.tsx` | 1,075-line root component managing 11 nav routes (`command`, `incidents`, `geospatial`, `satellite`, `vision`, `ai`, `impact`, `resources`, `reports`, `research`, `admin`), state, and Command Centre inline | **REPLACE / REFACTOR** | Consolidate 11 fragmented tabs into the 6 coherent ResQ India workspaces (`National Overview`, `Incident Intelligence` [3-col centrepiece], `Geospatial Explorer`, `AI Investigation`, `Research Laboratory`, `Reports & Audit`) with clean state/route decomposition. |
| `frontend/src/components/GeospatialMap.tsx` | MapLibre GL JS (just fixed worker URL + WebGL2 2D SVG fallback), Natural Earth 1:110m GeoJSON, multi-raster overlay, AOI/measure tools | **REFACTOR** | Keep MapLibre + offline fallback core; add **Deck.gl** overlay layer integration (`BitmapLayer`/`GeoJsonLayer`), Indian State/District & River vector layers, pan-India navigation, and synchronized before/after flood mask comparison. |
| `frontend/src/pages/WorkstationModules.tsx` | 519-line bundle of 6 secondary tabs (several bare tables/forms, basic query box for RAG without conversational citations or Baseline A/B/C views) | **REFACTOR / REPLACE** | Split into dedicated module pages; replace shallow RAG box with full **AI Investigation** workspace and **Research Laboratory** (Arm A/B/C + ablations + ML evaluation). |
| `frontend/src/pages/SatelliteImageryModule.tsx` | Scene catalogue browser (shows `Ghana_*` scenes currently), VV/VH/thresh render, U-Net run, temporal comparison | **REFACTOR** | Upgrade into Incident Intelligence & Geospatial Explorer imagery controls featuring India scenes + before/after swipe/opacity comparison. |
| `frontend/src/components/IncidentWorkspace.tsx`, `AgentTraceInspector.tsx`, `CVOverlayViewer.tsx`, `IncidentMapPanel.tsx` | Detailed per-incident views, 8-agent event inspector, PNG overlay + review, 32px grid coordinate box (`IncidentMapPanel`) | **REFACTOR / REMOVE** | Fold agent trace & human review into the 3-column **Incident Intelligence** screen and **AI Investigation**; remove decorative/redundant `IncidentMapPanel` CSS-grid box in favour of real MapLibre spatial view. |
| `frontend/src/components/Charts.tsx` | Hand-rolled SVG spatial scatter, hazard bar chart, static 8-agent node diagram | **REFACTOR** | Replace generic diagram with dynamic 5-agent trace visualizer and real evaluation/ablation comparison charts. |
| `frontend/src/services/api.ts` | Typed fetch wrapper (`/api/v1`) | **REFACTOR** | Modularize and update for claim-level verification, India GIS queries, Arm A/B/C experiments, and investigation workspace endpoints. |
| `frontend/src/styles/tokens.css` & `app.css` | Custom CSS design system (dark obsidian/navy + light toggle) | **REFACTOR** | Integrate **Tailwind CSS** cleanly while keeping deep navy dark geospatial command + clean scientific laboratory visual language. |

### 1.4 Legacy / Unclassified Root Artifacts

| Artifact | Observed State | Classification | Action |
|---|---|---|---|
| `ResQ-Vision-AI-Project/` | Earlier 21-file Markdown design archive (`00_PROJECT_CHARTER.md` .. `19_*`) | **RETAIN (Archive)** or **REMOVE** after audit | Keep out of production imports; keep for historical provenance or move under `docs/archive/`. |
| Root `.md` audits (`AUDIT_REPORT.md`, `PRODUCT.md`, `DESIGN.md`, etc.) + `FLOWSIGHT_Project_Spec.textClipping` | Stale pre-India docs / stray `.textClipping` | **REFACTOR / REMOVE** | Supersede with `docs/` ResQ India canonical documentation. |
| Tailwind CSS, Deck.gl, Rasterio, GDAL, GeoPandas, Shapely, PostgreSQL/PostGIS/pgvector, MLflow, Research Evaluation (Arms A/B/C + Ablations) | Not installed / not implemented | **NOT YET IMPLEMENTED** | Implement systematically in Phases 1–6. |

---

## 2. Target System Architecture (Modular Monolith)

```text
+-----------------------------------------------------------------------------------+
|                        RESQ INDIA FRONTEND (React + TS)                           |
|   Tailwind CSS  |  MapLibre GL JS (Offline GeoJSON/Vector)  |  Deck.gl Overlays   |
|  [National Overview] [Incident Intelligence (3-col)] [Geospatial Explorer]        |
|  [AI Investigation]  [Research Laboratory]           [Reports & Audit]            |
+-----------------------------------------+-----------------------------------------+
                                          | REST + Typed JSON (/api/v1)
+-----------------------------------------v-----------------------------------------+
|                    MODULAR MONOLITH BACKEND (FastAPI + Python)                    |
|                                                                                   |
|  +---------------------------+   +---------------------------------------------+  |
|  | Domain API Routers        |   | 5-Agent Evidence-Grounded Workflow          |  |
|  | - national / incidents    |   | 1. Evidence Extraction Agent                |  |
|  | - satellite / cv          |   | 2. Geospatial Context Agent (GIS tools)     |  |
|  | - geospatial / spatial q. |   | 3. Impact Assessment Agent                  |  |
|  | - investigation / rag     |   | 4. Evidence Verification Agent (claim-level)|  |
|  | - research / experiments  |   | 5. Report Synthesis Agent                   |  |
|  | - reports / audit         |   +---------------------------------------------+  |
|  +-------------+-------------+                         |                          |
|                |                                       v                          |
|  +-------------v-------------+   +---------------------------------------------+  |
|  | Deterministic Core Services|  | Local Inference & ML Engine                 |  |
|  | - Rasterio / GDAL / S1/S2 |   | - Ollama (Local LLM + Local Embeddings)     |  |
|  | - GeoPandas / Shapely GIS |   | - PyTorch U-Net (Sen1Floods11 + India eval) |  |
|  | - Claim Verifier & PDF    |   | - Reproducible Research Runner (Arms A/B/C) |  |
|  +-------------+-------------+   +---------------------+-----------------------+  |
+----------------|---------------------------------------|--------------------------+
                 v                                       v
+-----------------------------------------------------------------------------------+
|         PostgreSQL 18 + PostGIS + pgvector  (with SQLite fallback in unit tests)  |
|  - Incidents, Claims (VERIFIED/INFERRED/CONFLICTING/UNVERIFIED/UNKNOWN), Reviews  |
|  - India States/Districts, Rivers, Settlements, Historical Flood Atlas Layers     |
|  - Satellite Scenes, Flood Masks, KnowledgeChunks (pgvector), ExperimentRuns      |
+-----------------------------------------------------------------------------------+
```

---

## 3. Target 5-Agent Workflow & Deterministic Boundaries

Unlike the current 8-node workflow (where most logic is hard-coded templates around one 2-sentence LLM summary and no independent claim verification exists), ResQ India enforces **5 typed, single-responsibility agents**:

1. **Evidence Extraction Agent**: Parses incident narratives, media metadata, CV summaries, and attached field/gov documents into candidate factual statements with exact source IDs, timestamps, and coordinates/toponyms. Never invents fields.
2. **Geospatial Context Agent**: Invokes **deterministic GIS tools** (`PostGIS` / `GeoPandas` / `Shapely` / `Rasterio`) — never an LLM — to intersect flood polygons and incident coordinates with Indian state/district boundaries, river networks, elevation/DEM terrain, settlement layers, and historical NRSC flood-prone polygons, tagging every geometric fact as observed vs buffer-inferred.
3. **Impact Assessment Agent**: Synthesizes extracted facts, flood mask metrics (`km²`, CRS, pixel area), spatial intersections, and retrieved NDMA/CWC/UNDRR guidance into structured flood-impact claims, explicitly listing missing datasets/unknowns.
4. **Evidence Verification Agent**: Independently audits **each claim** against the retrieved evidence pool, checking source relevance, timestamps, geographic consistency, numerical support, contradictions across sources, and citation validity (`VERIFIED`, `INFERRED`, `CONFLICTING`, `UNVERIFIED`, `UNKNOWN`). Rejects fabricated citations.
5. **Report Synthesis Agent**: Compiles verified, inferred, conflicting, unverified, and unknown findings into a human-reviewable structured briefing (UI JSON, downloadable PDF, JSON, GeoJSON) with per-claim citations and reviewer approval gates.

---

## 4. Proposed Repository Directory Structure

```text
resq-india/ (repo root)
├── backend/
│   ├── app/
│   │   ├── api/
│   │   │   ├── router.py                 # Aggregates modular routers under /api/v1
│   │   │   ├── incidents.py
│   │   │   ├── satellite.py
│   │   │   ├── geospatial.py
│   │   │   ├── investigation.py
│   │   │   ├── research.py
│   │   │   ├── reports.py
│   │   │   └── system.py
│   │   ├── core/                         # Settings, offline guardrails, logging
│   │   ├── db/                           # Engine, session, migrations/
│   │   ├── models/                       # SQLAlchemy + GeoAlchemy2/PostGIS + pgvector entities
│   │   ├── schemas/                      # Typed API, Agent I/O, Claim & Uncertainty schemas
│   │   └── services/
│   │       ├── agents/                   # 5 modular agent files + pipeline orchestrator
│   │       ├── geospatial/               # India GIS, spatial intersections, exposure, DEM
│   │       ├── satellite/                # Rasterio/GDAL S1/S2 processing, temporal co-reg
│   │       ├── rag/                      # pgvector + lexical hybrid retrieval & chunking
│   │       ├── research/                 # Arm A / B / C & ablation experiment runner
│   │       └── reports/                  # PDF / JSON / GeoJSON export
│   └── tests/                            # unit/, agents/, geospatial/, api/, e2e/
├── ml/
│   ├── checkpoints/
│   ├── configs/
│   ├── data/
│   │   ├── india_gis/                    # India boundaries, rivers, atlas (metadata/manifests)
│   │   ├── manifests/
│   │   └── raw/
│   ├── reports/
│   └── src/                              # datasets, models, training, evaluation, inference
├── knowledge/
│   ├── india/                            # NDMA, CWC, NRSC Flood Atlas reference docs
│   ├── global/                           # UNDRR, WMO flood assessment docs
│   └── source_register.csv
├── experiments/                          # Reproducible benchmark configs & immutable outputs
├── frontend/
│   ├── public/geo/                       # Offline Natural Earth + India Admin/River GeoJSONs
│   └── src/
│       ├── components/                   # MapLibre+DeckGL map, claim verifier, review panel
│       ├── pages/                        # 6 primary modules (National Overview .. Reports & Audit)
│       ├── services/
│       └── styles/                       # Tailwind + design tokens
├── scripts/
└── docs/                                 # RESQ_INDIA_ARCHITECTURE, MIGRATION_PLAN, etc.
```
