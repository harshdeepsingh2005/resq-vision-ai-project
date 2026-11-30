# 01 — Requirements and Use Cases

## 1. Actors

- **Analyst:** creates incidents, uploads imagery and reviews model outputs.
- **Incident reviewer:** verifies evidence and edits assessment.
- **Administrator:** manages users, datasets, model versions and knowledge sources.
- **System services:** CV inference, RAG retrieval, agent orchestration and report generation.

## 2. Functional requirements

### Incident management
- FR-001: Create, view, update and archive an incident.
- FR-002: Record hazard type, event time, reported location, source and narrative.
- FR-003: Mark fields as user-reported, externally sourced, model-inferred or human-verified.
- FR-004: Maintain an audit history for changes.

### Media management
- FR-010: Accept configured image formats and enforce file-size limits.
- FR-011: Store original media securely and generate derived thumbnails.
- FR-012: Associate media with an incident and uploader.
- FR-013: Record image metadata and provenance when available.
- FR-014: Reject unsupported or malformed files.

### Computer vision
- FR-020: Run the configured model against eligible images.
- FR-021: Return class labels, bounding boxes and/or masks according to the model task.
- FR-022: Return confidence scores, model version and processing status.
- FR-023: Display overlays and allow reviewer correction/annotation.
- FR-024: Support `unknown`, `not_applicable` and `needs_review` outcomes.
- FR-025: Never silently substitute a different model version.

### Knowledge and RAG
- FR-030: Ingest approved documents with title, publisher, date, URL and version metadata.
- FR-031: Chunk, embed and index documents with source references.
- FR-032: Retrieve relevant passages for a query.
- FR-033: Display citations with generated guidance.
- FR-034: Allow administrators to deactivate outdated or invalid sources.

### Agent workflow
- FR-040: Start a workflow only for a selected incident and selected evidence.
- FR-041: Pass structured CV results and incident facts to the orchestrator.
- FR-042: Run assessment, guidance retrieval, geospatial and planning steps.
- FR-043: Validate agent outputs against schemas.
- FR-044: Record tool calls, retrieved source IDs and workflow state.
- FR-045: Flag missing data and contradictory evidence.
- FR-046: Require human review before finalising recommendations.

### Reporting
- FR-050: Generate a structured incident report.
- FR-051: Separate facts, model findings, retrieved guidance, assumptions and recommendations.
- FR-052: Include model version, timestamps and source citations.
- FR-053: Export report as PDF or Markdown.

## 3. Non-functional requirements

- NFR-001 Reliability: failed model or agent steps must produce visible error states.
- NFR-002 Reproducibility: persist model, dataset and prompt/config versions.
- NFR-003 Security: authenticate users and authorise access per incident.
- NFR-004 Privacy: minimise personal data and redact sensitive details from logs.
- NFR-005 Performance: show progress for long-running inference and agent workflows.
- NFR-006 Explainability: show evidence, confidence and limitations.
- NFR-007 Accessibility: readable contrast, keyboard navigation and clear status labels.
- NFR-008 Maintainability: separate CV, orchestration, API and UI modules.
- NFR-009 Portability: support local development and containerised deployment.
- NFR-010 Safety: recommendations are advisory and cannot trigger external actions.

## 4. Primary use cases

### UC-01 — Create an incident
1. Analyst signs in.
2. Analyst creates incident with hazard type and reported location.
3. System assigns an incident ID.
4. Analyst adds a report and source details.
5. System stores the incident and audit event.

### UC-02 — Analyse imagery
1. Analyst uploads an image.
2. System validates file type and size.
3. Analyst chooses an available model/task.
4. CV service runs inference.
5. System stores predictions and model version.
6. Analyst reviews overlays and marks output verified, incorrect or uncertain.

### UC-03 — Generate an AI assessment
1. Analyst selects incident evidence and starts assessment.
2. Orchestrator checks required fields.
3. Assessment agent summarises verified facts and model findings.
4. Retrieval agent fetches relevant guidance.
5. Geospatial agent performs only supported spatial operations.
6. Planning agent drafts options with assumptions and evidence.
7. Schema validator checks the result.
8. Analyst reviews and edits the draft.

### UC-04 — Export report
1. Analyst opens a reviewed incident.
2. System generates report using approved content.
3. Report includes provenance, citations and limitations.
4. Analyst exports the report.

## 5. Acceptance criteria for MVP

- One end-to-end incident workflow works on a documented sample dataset.
- At least one CV task is trained/fine-tuned and evaluated.
- CV predictions are persisted and shown visually.
- RAG returns source-linked passages from a curated corpus.
- At least three specialised agent nodes execute in a controlled graph.
- Invalid agent output is rejected or repaired through a bounded validation step.
- Final report clearly distinguishes evidence and recommendations.
- No external dispatch or public alert action is available.
