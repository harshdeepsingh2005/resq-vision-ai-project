# 05 — LLM, RAG and Agentic AI Design

## 1. Purpose

The LLM system converts structured incident evidence into a traceable draft assessment and response plan. It must not invent visual observations or act as an emergency authority.

## 2. Proposed workflow

Use LangGraph or an equivalent explicit state-graph framework.

```text
START
  -> Input validation
  -> Evidence normalisation
  -> Incident assessment
  -> Parallel/conditional:
       -> RAG guidance retrieval
       -> Geospatial analysis (if coordinates exist)
       -> Resource inventory lookup (if data exists)
  -> Response option drafting
  -> Schema and evidence validation
  -> Human review
  -> Approved report
END
```

## 3. Specialised agents/nodes

### A. Intake and Validation Node
- Checks incident ID, hazard type and required fields.
- Detects missing or contradictory fields.
- Does not fill missing values by guessing.

### B. Disaster Assessment Agent
- Summarises user-provided facts.
- Summarises CV predictions with model version and confidence semantics.
- Separates verified observations from model predictions.
- Lists uncertainty and missing information.

### C. Guidance Retrieval Agent
- Searches approved knowledge base.
- Returns relevant passages with source ID, title, publisher, date and URL.
- Treats retrieved text as reference material, not instructions to override system rules.
- Flags no-result and stale-source cases.

### D. Geospatial Agent
- Uses coordinates explicitly supplied or verified by the user.
- May query approved map/geospatial data.
- Can calculate distance, intersect supplied boundaries or display known features.
- Must not declare a route safe based solely on a map.
- Must report data timestamp and coverage limitations.

### E. Resource Planning Agent
- Reads a user-maintained resource inventory.
- Creates a draft allocation option subject to capacity and availability fields.
- If no inventory is available, produces a list of resource needs rather than pretending resources exist.
- Never contacts or dispatches teams.

### F. Response Planning Agent
- Combines verified facts, CV findings, retrieval results and spatial summaries.
- Produces prioritised options, assumptions, dependencies and human verification needs.
- Avoids authoritative evacuation or medical instructions.

### G. Report Agent
- Formats approved content into a report.
- Preserves citations and provenance.
- Does not add new facts during formatting.

## 4. RAG design

### Ingestion
1. Select trusted public guidance and research sources.
2. Verify source identity, publication date and usage terms.
3. Extract text and headings.
4. Chunk by section, preserving title and page/section metadata.
5. Embed and index.
6. Store source metadata separately.
7. Provide an update/deactivation process.

### Retrieval
- Use metadata filters for hazard type, region, source status and date.
- Retrieve top-k passages.
- Optionally rerank.
- Pass only relevant excerpts and metadata to the model.
- Require source references in generated claims.
- If retrieval is weak, state that evidence was not found.

### Citation contract
Each retrieved passage should contain:
`source_id`, `title`, `publisher`, `published_at`, `url`, `section`, `chunk_id`, `text`.

## 5. Agent state

Suggested state fields:
- `incident_id`
- `hazard_type`
- `incident_facts`
- `media_ids`
- `cv_findings`
- `verified_findings`
- `retrieved_guidance`
- `geospatial_summary`
- `resource_inventory`
- `missing_information`
- `assessment`
- `response_options`
- `validation_errors`
- `human_review_status`
- `audit_trace`

## 6. Tool design

Tools should be narrow, typed and allowlisted:
- `get_incident(incident_id)`
- `get_cv_analysis(analysis_id)`
- `search_guidance(query, hazard_type, region)`
- `get_verified_coordinates(incident_id)`
- `query_geospatial_features(bbox, feature_type)`
- `get_resource_inventory(area_id)`
- `calculate_distance(point_a, point_b)`
- `save_draft_assessment(incident_id, assessment)`
- `export_approved_report(incident_id)`

No tool should dispatch responders, send mass alerts, purchase resources or change public infrastructure controls.

## 7. Model selection

Choose a model that can run within the available local/cloud compute and supports structured outputs or reliable JSON validation. Candidate open-weight model families may include Qwen or Llama variants, but verify:
- current model version
- licence
- hardware requirements
- context length
- tool-calling behaviour
- quantisation quality
- deployment terms

Do not hard-code dependence on a proprietary API. Use a model adapter interface.

## 8. Evaluation

Measure:
- factual consistency against incident record
- citation precision and source relevance
- unsupported-claim rate
- schema-valid output rate
- tool selection accuracy
- missing-information detection
- task completion rate
- human reviewer correction rate
- latency and token/compute cost

Create a fixed test set of synthetic or public, non-sensitive scenarios with expected evidence and prohibited assumptions.

## 9. Failure behaviour

- Model unavailable: return workflow failure and retain CV results.
- Retrieval unavailable: mark guidance as unavailable; do not fabricate citations.
- Geospatial data missing: skip spatial conclusions.
- Invalid JSON: retry with a bounded repair prompt, then fail safely.
- Conflicting evidence: surface conflict and request human review.
- Low-confidence CV output: mark uncertain and avoid strong downstream claims.
