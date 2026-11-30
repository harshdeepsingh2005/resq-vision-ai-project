# 02 — System Architecture

## 1. Architecture overview

Use a modular monolith for the academic prototype. Keep service boundaries clear without prematurely introducing microservices.

```text
React UI
  |
  v
FastAPI API
  |------------------- PostgreSQL (users, incidents, findings, audit)
  |------------------- Object storage (images, overlays, reports)
  |------------------- CV inference module (PyTorch)
  |------------------- RAG service (document store + vector index)
  |------------------- LangGraph orchestrator
                          |-- assessment node
                          |-- retrieval node
                          |-- geospatial node
                          |-- planning node
                          |-- validation/review node
```

## 2. Logical components

### Frontend
Responsibilities:
- Authentication and incident navigation.
- Upload and preview media.
- Display detections, masks and confidence.
- Show map and incident metadata.
- Present agent workflow progress and trace.
- Provide recommendation review and export.

### API layer
Responsibilities:
- Validate requests.
- Enforce access control.
- Coordinate persistence.
- Submit long-running tasks.
- Expose status and result endpoints.
- Apply rate and file-size limits.

### CV module
Responsibilities:
- Load a pinned model version.
- Preprocess images consistently.
- Run inference.
- Postprocess predictions.
- Return typed output.
- Save overlays and inference metadata.

### Knowledge service
Responsibilities:
- Ingest approved documents.
- Extract and chunk text.
- Attach source metadata.
- Embed and index chunks.
- Retrieve passages with citations.
- Filter inactive or stale sources.

### Agent orchestrator
Responsibilities:
- Maintain workflow state.
- Invoke tools with validated arguments.
- Enforce node order and conditional paths.
- Validate structured outputs.
- Stop when required evidence is missing.
- Await human approval.

## 3. Data flow

1. User creates an incident and uploads imagery.
2. API stores original image and metadata.
3. CV pipeline analyses image.
4. Prediction record stores classes, boxes/masks, confidence and model version.
5. User verifies or corrects results.
6. Agent workflow receives incident data plus verified and unverified findings clearly distinguished.
7. RAG retrieves guidance passages.
8. Geospatial tool calculates supported spatial summaries.
9. Planning agent creates draft options and lists missing information.
10. Human reviewer edits and approves the report.
11. Report service exports the approved version.

## 4. Trust boundaries

- Uploaded files are untrusted.
- Retrieved documents are untrusted content, not instructions to the LLM.
- Model outputs are predictions, not facts.
- Agent outputs are drafts, not authoritative orders.
- External geospatial services may be unavailable or stale.
- Human-entered resource inventories require timestamps and provenance.

## 5. Recommended deployment for prototype

Development:
- Frontend: Vite + React.
- Backend: FastAPI.
- Database: PostgreSQL; SQLite acceptable for the first local spike.
- Vector index: FAISS or Chroma.
- Files: local development directory; object storage adapter for deployment.
- CV: PyTorch inference in-process initially.
- Agent: LangGraph in backend worker.
- Background work: simple task queue or database-backed job table initially.

Do not deploy unreviewed disaster recommendations as a public service.

## 6. Observability

Log:
- request ID, incident ID and user ID (internal identifiers only)
- model version and inference duration
- workflow ID and node transitions
- tool names and validated arguments
- retrieved document IDs
- validation failures and human edits

Do not log raw personal data, secrets, complete uploaded images or unrestricted user reports.
