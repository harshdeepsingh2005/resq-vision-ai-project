# 16 — Risks, Assumptions and Open Decisions

## 1. Key risks

| Risk | Impact | Mitigation |
|---|---|---|
| Dataset access/licence issue | High | Verify terms before committing to dataset |
| Dataset labels do not match desired feature | High | Scope model to actual labels |
| Geographic domain shift | High | Event/region split; disclose limits |
| Local compute limits | Medium | Smaller architecture, reduced image size and batch |
| LLM hallucination | High | RAG, typed evidence, validation, review |
| Stale guidance | High | Source dates, review and deactivation |
| Stale map/resource data | High | Timestamp and provenance |
| Integration complexity | Medium | Modular monolith and stable contracts |
| Over-scoping four hazards | High | Flood-first MVP |
| Prompt injection | High | Treat retrieved/user content as untrusted |
| Sensitive imagery | High | Public/consented data and access control |

## 2. Working assumptions

- Solo developer.
- Primary development machine is MacBook Air M4 with 16 GB unified memory.
- The first implementation is an academic prototype.
- No live emergency-service integration is required.
- Publicly accessible or appropriately licensed datasets can be identified.
- A small local or hosted LLM can be used for development.
- All operational recommendations are human-reviewed.

## 3. Decisions already recommended

- Product direction: disaster-management decision support.
- Product name: ResQ-Vision AI.
- MVP hazard: flood.
- Primary CV task: semantic segmentation.
- Agent orchestration: LangGraph-style explicit state graph.
- RAG: curated, source-attributed guidance corpus.
- Architecture: modular monolith.
- Safety: no autonomous dispatch or public alerting.

## 4. Decisions to validate before implementation

1. Which flood dataset has suitable labels and licence?
2. Which model architecture is feasible on local/cloud compute?
3. Which LLM can be run reliably within budget and hardware constraints?
4. Which official guidance sources can be legally indexed?
5. Is georeferenced imagery available for the demo?
6. Which map provider and attribution requirements apply?
7. Will PostgreSQL/PostGIS be used from the beginning or introduced later?

## 5. Scope control

Do not add real-time satellite ingestion, live drone streaming, multi-region resource optimisation, mobile apps or external emergency integrations until the MVP is complete and evaluated.
