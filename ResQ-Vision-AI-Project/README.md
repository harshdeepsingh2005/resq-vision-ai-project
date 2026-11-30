# ResQ-Vision AI — Project Documentation Pack

**Project:** Multimodal Disaster Intelligence and Agentic Emergency Response Platform  
**Academic subjects:** Deep Learning for Computer Vision; Large Language Models and Agentic AI  
**Development mode:** Solo  
**Primary target:** Research-grade academic prototype  
**Suggested timeline:** 11 weeks

## What this project is

ResQ-Vision AI is a human-supervised disaster decision-support platform. It accepts disaster imagery and incident reports, runs computer-vision models to detect and assess visible damage, combines model outputs with geospatial and contextual data, and uses a controlled multi-agent workflow to prepare evidence-linked response recommendations.

It is **not** an autonomous emergency-dispatch system. It must not dispatch responders, issue public evacuation orders, or make life-critical decisions without authorised human review.

## Documentation map

| File | Purpose |
|---|---|
| `00_PROJECT_CHARTER.md` | Problem, scope, goals, users, assumptions and success criteria |
| `01_REQUIREMENTS_AND_USE_CASES.md` | Functional/non-functional requirements and user journeys |
| `02_SYSTEM_ARCHITECTURE.md` | Component architecture, data flow and deployment boundaries |
| `03_DATASETS_AND_DATA_GOVERNANCE.md` | Dataset strategy, licensing, provenance, splits and privacy |
| `04_COMPUTER_VISION_PLAN.md` | CV tasks, model choices, training and inference pipeline |
| `05_LLM_RAG_AND_AGENTIC_DESIGN.md` | LLM, RAG, agent roles, tools and orchestration |
| `06_GEOSPATIAL_AND_IMPACT_ASSESSMENT.md` | Coordinates, mapping, exposure and route/area analysis |
| `07_BACKEND_API_SPEC.md` | API resources, endpoints, payload conventions and errors |
| `08_DATABASE_SCHEMA.md` | Relational entities and example schema |
| `09_FRONTEND_UX_SPEC.md` | Screens, interaction flows and dashboard requirements |
| `10_EVALUATION_AND_EXPERIMENTS.md` | CV, agent, system and human evaluation |
| `11_SECURITY_PRIVACY_AND_SAFETY.md` | Threat model, privacy, safety controls and auditability |
| `12_IMPLEMENTATION_ROADMAP.md` | 11-week solo implementation sequence and milestones |
| `13_REPOSITORY_STRUCTURE_AND_DEV_SETUP.md` | Suggested repo, environment and engineering conventions |
| `14_TEST_PLAN.md` | Unit, integration, model, security and acceptance tests |
| `15_DEMO_AND_PRESENTATION_GUIDE.md` | Demo narrative, academic mapping and viva preparation |
| `16_RISKS_ASSUMPTIONS_AND_OPEN_DECISIONS.md` | Known risks, assumptions and decisions to validate |
| `17_AGENT_PROMPTS_AND_OUTPUT_CONTRACTS.md` | Agent instructions and structured output contracts |
| `18_MODEL_CARD_AND_DATASET_CARD_TEMPLATES.md` | Reproducibility and model/data documentation templates |

## Recommended build order

1. Read the charter, requirements, architecture and open decisions.
2. Select datasets and document their terms before downloading or training.
3. Build a small, reproducible CV baseline before adding agents.
4. Define strict JSON contracts between CV inference and the agent layer.
5. Build RAG and tool-using agents around evidence, not free-form speculation.
6. Integrate the dashboard only after the backend contracts stabilise.
7. Evaluate each subject independently and then evaluate the integrated system.

## Important implementation principles

- Do not claim a model detects a person, hazard or damage class unless the selected dataset actually labels that class.
- Do not invent ground truth, model metrics, geolocation, resource inventories or incident facts.
- Keep training, validation and test sets separated by event/location where possible to reduce leakage.
- Distinguish observed evidence, model inference, retrieved guidance and human-entered facts.
- Use confidence thresholds and an `unknown/needs_review` outcome.
- All real-world response actions remain advisory and require authorised human approval.
- Start with one disaster type and one CV task; expand only after the baseline is reliable.

## Proposed academic framing

**Subject 1 — Deep Learning for Computer Vision:** image classification and/or object detection/segmentation for visible disaster impact. Include data preparation, architecture rationale, training, validation, ablations, error analysis and metrics.

**Subject 2 — Large Language Models and Agentic AI:** grounded incident summarisation, retrieval-augmented guidance, tool calling, stateful multi-agent orchestration, structured outputs, traceability and agent evaluation.

The integrated project is stronger when the agents consume actual outputs from the trained CV pipeline rather than merely discussing uploaded images.
