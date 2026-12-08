# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Stack

- **Frontend:** React + TypeScript (Vite), Tailwind CSS, MapLibre GL JS + Deck.gl (with WebGL-less 2D SVG/HTML fallback)
- **Backend API:** FastAPI (`/api/v1`)
- **Database:** SQLite (default local) and PostgreSQL 18 + `pgvector` with Alembic migrations
- **Computer Vision:** Local PyTorch U-Net (`unet_flood_baseline.pt`) for flood-extent semantic segmentation
- **LLM, RAG & Agents:** Typed 5-agent sequential pipeline (`evidence_extraction` → `geospatial_context` → `impact_assessment` → `evidence_verification` → `report_synthesis`), local Ollama (`127.0.0.1:11434`, `gemma3:4b`, `nomic-embed-text`) with deterministic fallback, and `pgvector` + TF-IDF hybrid RAG
- **Geospatial:** Rasterio, Shapely, GeoPandas, `EPSG:7755` metric projections with local GeoJSON/GeoTIFF assets

## Users

- **Disaster-management analysts:** Create incident workspaces, upload satellite/aerial imagery and reports, run CV inference, and review detections/overlays.
- **Incident reviewers / relief planners:** Verify model predictions, inspect AI assessment traces and citations, edit or reject draft recommendations, and approve exported reports.
- **Administrators:** Manage user access, dataset/model versions, and active vs. deactivated knowledge sources.
- **Academic evaluators:** Assess the Deep Learning for Computer Vision and LLMs & Agentic AI components independently and end-to-end.

## Product Purpose

ResQ-Vision AI is a human-supervised, offline-capable disaster decision-support platform (academic research prototype). It organises fragmented disaster imagery and incident reports, runs local deep-learning flood-extent segmentation, pairs outputs with verified coordinates and local geospatial layers, and orchestrates a controlled multi-agent LangGraph + RAG workflow to prepare traceable, evidence-linked response options for human review and export.

Success means an analyst can complete an end-to-end flood incident workflow offline—from image upload and CV overlay review through cited multi-agent drafting and human-approved PDF/Markdown report export—while keeping observed facts, model predictions, retrieved guidance, and assumptions strictly separated.

## Positioning

Unlike unconstrained AI chatbots or automated dispatch tools, ResQ-Vision AI enforces an **evidence-first, advisory-only** contract:
- **Typed CV-to-Agent bridge:** Agents reason over versioned JSON outputs from a locally trained PyTorch segmentation model rather than inventing visual facts.
- **Strict provenance & uncertainty:** Every claim is tagged (`user_reported`, `externally_sourced`, `model_predicted`, `human_verified`, `system_calculated`, `assumption`, `unknown`), and original CV predictions remain immutable when humans log corrections.
- **Fully offline local runtime:** Runs without cloud LLM, embedding, geocoding, or online map-tile fallbacks on a 16 GB MacBook Air M4.

## Operating Context

- **Primary environment:** Desktop-first analyst workstation (MacBook Air M4, 16 GB unified memory, completely offline after setup), with tablet support for field review and mobile support for basic incident review and media capture.
- **Core workflow:** Overview Dashboard → Incident Creation → Media Upload → CV Segmentation & Overlay Review (confirm / incorrect / uncertain) → Map & Geospatial Context → Multi-Agent Assessment (Input Validation → Assessment → RAG Retrieval / Geospatial / Resource Inventory → Planning → Schema Validation) → Human Review & Approval → PDF/Markdown Report Export.
- **Safety boundary:** Never dispatches responders, issues public alerts/evacuation orders, provides medical diagnosis, identifies individuals, estimates casualties, or declares routes safe (computed routes are always labeled *candidate routes for human verification*).

## Capabilities and Constraints

- **MVP scope:** Flood-extent semantic segmentation first; secondary hazards (earthquakes, landslides, fires) and object detection are deferred until the baseline is evaluated.
- **Explicit non-goals & prohibitions:** No silent cloud fallbacks, no unverified GPS inference from ordinary photographs, no fabricated resource inventories, and no exposure of internal prompts or raw stack traces.
- **Open decisions to validate before implementation:** Exact licensed flood dataset (e.g., Sen1Floods11 / xBD / RescueNet), exact local Ollama model tags on M4, legally indexable guidance corpus, local georeferenced demo imagery/map provider, and PostgreSQL/PostGIS timing.

## Evidence on Hand

- 21 architecture, requirements, UX, dataset, CV, RAG/agent, security, evaluation, and offline-runtime specification documents in `ResQ-Vision-AI-Project/`.
- No implemented frontend, backend, or ML code yet; no trained model weights or ingested dataset manifests on disk yet.

## Product Principles

1. **Evidence first, recommendations second, human approval always.**
2. **Never merge provenance categories**—visually and structurally separate user reports, model predictions, retrieved citations, assumptions, and human-verified facts.
3. **Make uncertainty explicit**—support `unknown`, `not_applicable`, and `needs_review` states instead of forcing confident answers.
4. **Offline reliability over cloud convenience**—fail visibly when a local model, index, or map layer is missing rather than falling back to remote APIs.
5. **Calm, non-alarmist authority**—present high-impact emergency data with precision and restraint, never flashy AI theatrics.

## Accessibility & Inclusion

- High-contrast neutral surfaces with keyboard-navigable workspace controls and visible focus states.
- Never rely on colour alone to communicate severity, verification, or job status—pair every status colour with explicit text labels and/or icons.
- Provide textual prediction summaries (class pixel fractions, confidence semantics, model limitations) alongside visual segmentation overlays.
- Progressive disclosure for dense agent traces and JSON payloads on narrower tablet/mobile screens.

