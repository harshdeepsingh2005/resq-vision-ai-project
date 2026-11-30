# 07 — Backend API Specification

Base path: `/api/v1`

## 1. Conventions

- JSON request/response bodies unless uploading multipart media.
- UUID or opaque string identifiers.
- ISO-8601 timestamps in UTC.
- Pagination for collection endpoints.
- Standard error envelope.
- Authentication required for all private incident resources.
- Use background jobs for model inference and agent workflows.

## 2. Error envelope

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "The uploaded file is not supported.",
    "request_id": "req_example",
    "details": {}
  }
}
```

## 3. Endpoints

### Incidents
- `POST /incidents` — create incident.
- `GET /incidents` — list accessible incidents.
- `GET /incidents/{incident_id}` — retrieve incident.
- `PATCH /incidents/{incident_id}` — update permitted fields.
- `POST /incidents/{incident_id}/archive` — archive.

### Media
- `POST /incidents/{incident_id}/media` — upload media.
- `GET /media/{media_id}` — retrieve metadata.
- `GET /media/{media_id}/preview` — authorised preview.

### Computer vision
- `POST /media/{media_id}/analyses` — start inference.
- `GET /analyses/{analysis_id}` — status/result.
- `POST /analyses/{analysis_id}/review` — record human review.

### Agent workflows
- `POST /incidents/{incident_id}/assessments` — start workflow.
- `GET /assessments/{assessment_id}` — workflow status/result.
- `POST /assessments/{assessment_id}/review` — approve/edit/reject draft.

### Knowledge
- `GET /guidance/search?q=...` — search approved knowledge base.
- Admin-only ingestion/deactivation endpoints should be separately protected.

### Reports
- `POST /incidents/{incident_id}/reports` — generate report from approved data.
- `GET /reports/{report_id}` — retrieve report metadata.
- `GET /reports/{report_id}/download` — authorised download.

## 4. Example incident creation

```json
{
  "title": "Sample flood incident",
  "hazard_type": "flood",
  "reported_at": "2026-01-01T10:00:00Z",
  "location": {
    "label": "User-entered location",
    "latitude": null,
    "longitude": null,
    "verification_status": "unverified"
  },
  "description": "Example report for development testing.",
  "source_type": "user_report"
}
```

This is a schema example, not a real incident.

## 5. Example workflow request

```json
{
  "analysis_ids": ["analysis_example"],
  "include_guidance": true,
  "include_geospatial": false,
  "include_resource_planning": true,
  "output_language": "en"
}
```

## 6. Workflow response

Return:
- `assessment_id`
- `status`: queued/running/needs_review/completed/failed
- `current_step`
- `created_at`, `updated_at`
- `result` when available
- `validation_errors`
- `audit_trace_id`

## 7. Security

- Validate MIME type and inspect file signatures.
- Enforce size and pixel-count limits.
- Store files outside public web root.
- Use signed/authorised file access.
- Apply per-user and per-incident access checks.
- Rate-limit uploads and model jobs.
- Never expose internal prompts, secrets or raw stack traces.
