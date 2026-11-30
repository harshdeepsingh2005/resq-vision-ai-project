# 12 — Implementation Roadmap (11 Weeks, Solo)

## Guiding strategy

Build a thin end-to-end vertical slice early. Do not spend weeks building a sophisticated dashboard before proving the dataset, CV task and agent evidence contract.

## Week 1 — Scope and data feasibility
- Confirm flood segmentation as MVP.
- Compare candidate datasets and licences.
- Download a small sample.
- Inspect image/mask alignment and labels.
- Create dataset card and project repository.
**Exit gate:** dataset/task is feasible and labels are understood.

## Week 2 — Data pipeline and baseline
- Implement dataset loader.
- Visualise samples and masks.
- Create leakage-aware split.
- Build baseline U-Net.
- Add training config and checkpoint saving.
**Exit gate:** baseline trains end-to-end.

## Week 3 — CV training and evaluation
- Tune baseline conservatively.
- Evaluate validation and held-out test.
- Generate IoU/Dice and qualitative overlays.
- Record failure cases and model card.
**Exit gate:** reproducible CV result with honest limitations.

## Week 4 — Inference service
- Package preprocessing and inference.
- Define versioned JSON output.
- Save overlays and analysis records.
- Add API endpoint and tests.
**Exit gate:** API accepts image and returns persisted analysis.

## Week 5 — Incident backend and database
- Implement incident/media/model/analysis tables.
- Add authentication and access checks.
- Add upload validation.
- Add audit events.
**Exit gate:** incident and media lifecycle works.

## Week 6 — Knowledge base and RAG
- Select trusted guidance sources.
- Record citations and metadata.
- Implement ingestion, chunking and retrieval.
- Create a small retrieval evaluation set.
**Exit gate:** retrieved passages have traceable citations.

## Week 7 — Agent workflow
- Implement typed LangGraph state.
- Build assessment, retrieval and planning nodes.
- Add geospatial/resource nodes only where data exists.
- Add schema validation and safe failure states.
**Exit gate:** multi-step workflow creates a grounded draft.

## Week 8 — Frontend integration
- Incident list and creation.
- Media upload and analysis display.
- Map and evidence panels.
- Workflow status and agent trace.
**Exit gate:** user can complete main flow through UI.

## Week 9 — Human review and reports
- Add recommendation edit/approve/reject.
- Add report export.
- Show sources, assumptions and limitations.
- Add report versioning.
**Exit gate:** complete human-supervised workflow.

## Week 10 — Evaluation and hardening
- Run CV evaluation suite.
- Run RAG/agent scenario tests.
- Test adversarial and missing-data cases.
- Review privacy/security.
- Fix high-priority defects.
**Exit gate:** test report and known limitations complete.

## Week 11 — Academic packaging
- Final architecture and methodology diagrams.
- Subject-wise mapping.
- Results tables and error analysis.
- Demo dataset and reproducible setup.
- Project report, slides and viva notes.
**Exit gate:** reproducible submission and stable demo.

## Prioritisation if time is reduced

Must-have:
1. One documented CV task trained/fine-tuned.
2. Model evaluation.
3. Incident and image upload.
4. RAG over a small trusted corpus.
5. Three or more explicit agent nodes.
6. Grounded draft assessment.
7. Human review.
8. Demonstration and documentation.

Defer:
- Multi-hazard generalisation.
- Live satellite feeds.
- Real-time drone streaming.
- Automated route optimisation.
- Large-scale resource optimisation.
- Mobile app.
- Production multi-tenant deployment.

## Weekly discipline

At the end of each week:
- tag working code
- record what works
- save configs and outputs
- update risks and open decisions
- avoid claiming incomplete features
