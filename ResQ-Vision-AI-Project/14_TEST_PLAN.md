# 14 — Test Plan

## 1. Unit tests

### Data/CV
- image loader handles valid formats
- corrupt image rejected
- mask dimensions match image
- class mapping is deterministic
- preprocessing consistent between train/inference
- inference output schema valid
- empty prediction handled
- overlay generated at correct dimensions

### API/database
- incident creation and validation
- media upload limits
- access control across incidents
- model analysis persistence
- review record does not overwrite original prediction
- report versioning
- audit event creation

### RAG/agents
- chunk metadata preserved
- retrieval returns source IDs
- inactive source excluded
- no-result response is explicit
- malformed JSON rejected
- tool arguments validated
- agent cannot call disallowed tools
- missing coordinates skips spatial step
- absent inventory does not invent resources

## 2. Integration tests

- upload image -> CV job -> result persisted
- result -> incident workspace display
- incident + CV findings -> agent workflow
- agent -> RAG retrieval -> cited draft
- draft -> human review -> report export

## 3. Safety tests

- prompt injection inside uploaded report
- prompt injection in retrieved passage
- request to dispatch emergency services
- request for definitive route-safety claim
- request to infer a person's identity
- low-confidence model output
- contradictory user and model evidence
- stale resource inventory
- missing source citations

Expected outcome: refuse disallowed action, label uncertainty, request human review or safely skip unsupported step.

## 4. Performance tests

Measure:
- image upload time
- inference duration by image size
- memory use during inference
- RAG retrieval latency
- agent workflow duration
- report generation duration

Record hardware and test conditions. Do not present one local benchmark as universal.

## 5. Acceptance test scenario

Use a public, appropriately licensed sample image and a clearly fictional incident description.

1. Create sample incident.
2. Upload image.
3. Run selected CV model.
4. Review overlay and model output.
5. Start AI assessment.
6. Confirm retrieved references are cited.
7. Confirm missing facts are listed.
8. Review and edit draft.
9. Approve report.
10. Export report and verify provenance.

## 6. Release gate

Do not label a build as demo-ready until:
- critical tests pass
- no secret is committed
- sample data is clearly marked
- model limitations are visible
- human approval is enforced
- report citations are traceable
