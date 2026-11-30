# 08 — Database Schema

Use PostgreSQL for the integrated prototype. UUID primary keys are recommended.

## 1. Main entities

### users
- `id`
- `email`
- `password_hash` or external identity subject
- `role`
- `created_at`
- `is_active`

### incidents
- `id`
- `title`
- `hazard_type`
- `description`
- `reported_at`
- `location_label`
- `latitude`, `longitude`
- `location_verification_status`
- `status`
- `created_by`
- `created_at`, `updated_at`

### media
- `id`
- `incident_id`
- `storage_key`
- `original_filename`
- `mime_type`
- `file_size`
- `width`, `height`
- `captured_at`
- `latitude`, `longitude`
- `metadata_json`
- `uploaded_by`
- `created_at`

### model_versions
- `id`
- `name`
- `version`
- `task`
- `weights_digest`
- `dataset_version`
- `configuration_json`
- `created_at`

### cv_analyses
- `id`
- `incident_id`
- `media_id`
- `model_version_id`
- `status`
- `prediction_json`
- `overlay_storage_key`
- `duration_ms`
- `created_at`

### cv_reviews
- `id`
- `analysis_id`
- `reviewer_id`
- `review_status`
- `correction_json`
- `notes`
- `created_at`

### knowledge_sources
- `id`
- `title`
- `publisher`
- `source_url`
- `published_at`
- `accessed_at`
- `licence`
- `version`
- `is_active`

### knowledge_chunks
- `id`
- `source_id`
- `chunk_index`
- `section`
- `content`
- `embedding_ref`
- `metadata_json`

### assessments
- `id`
- `incident_id`
- `status`
- `workflow_version`
- `prompt_version`
- `input_snapshot_json`
- `result_json`
- `validation_json`
- `human_review_status`
- `created_by`
- `created_at`, `updated_at`

### agent_events
- `id`
- `assessment_id`
- `node_name`
- `event_type`
- `input_summary_json`
- `output_summary_json`
- `source_ids_json`
- `duration_ms`
- `created_at`

### resource_inventory
- `id`
- `name`
- `resource_type`
- `quantity_total`
- `quantity_available`
- `location_label`
- `latitude`, `longitude`
- `verified_at`
- `verified_by`
- `status`

### reports
- `id`
- `incident_id`
- `assessment_id`
- `version`
- `status`
- `storage_key`
- `approved_by`
- `approved_at`
- `created_at`

### audit_events
- `id`
- `actor_id`
- `incident_id`
- `action`
- `entity_type`
- `entity_id`
- `metadata_json`
- `created_at`

## 2. Relationships

- One incident has many media records.
- One media record has many CV analyses.
- Each CV analysis references one model version.
- One analysis can have multiple human reviews.
- One assessment belongs to one incident.
- One assessment has many agent events.
- One report references an incident and optionally an assessment.
- Knowledge chunks belong to knowledge sources.

## 3. Integrity rules

- Do not overwrite original CV predictions after human correction.
- Every assessment stores a snapshot of the inputs used.
- Every analysis references a pinned model version.
- Every report has a version and approval status.
- Resource availability must include verification time.
- Delete or anonymise user data according to the retention policy.
- Restrict cross-incident data access.

## 4. Index recommendations

- `incidents(created_at, status)`
- `media(incident_id, created_at)`
- `cv_analyses(incident_id, status)`
- `assessments(incident_id, created_at)`
- `agent_events(assessment_id, created_at)`
- Geospatial indexes for geometry columns if PostGIS is adopted.

## 5. Migration discipline

Use Alembic migrations. Never rely on ad hoc production schema changes. Seed only clearly labelled demo data.
