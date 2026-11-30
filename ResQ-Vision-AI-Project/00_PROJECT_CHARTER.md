# 00 — Project Charter

## 1. Project identity

**Name:** ResQ-Vision AI  
**Full title:** Multimodal Disaster Intelligence and Agentic Emergency Response Platform  
**Category:** AI-enabled disaster assessment and decision support  
**Development:** Solo academic prototype  
**Primary users:** Disaster-management analysts, emergency coordinators, authorised relief planners and academic evaluators.

## 2. Problem statement

During floods, earthquakes, landslides and fires, decision-makers may receive fragmented reports, photographs, aerial imagery and incomplete location information. Manually reviewing these inputs can be slow and inconsistent. A decision-support system can help organise incoming evidence, identify visible damage patterns, map affected locations and prepare structured recommendations.

ResQ-Vision AI will combine deep-learning-based visual analysis with a retrieval-grounded, tool-using LLM agent workflow. The system will support—not replace—trained emergency personnel.

## 3. Proposed solution

A web application where an analyst can:
1. Create an incident workspace.
2. Upload one or more images and enter an incident report.
3. Run computer-vision inference.
4. Review detections, segmentation overlays, confidence and model limitations.
5. Add or verify location and incident metadata.
6. Retrieve relevant response guidance from a curated knowledge base.
7. Run a multi-agent assessment workflow.
8. Review a draft response plan, resource checklist and evidence citations.
9. Approve, edit or reject recommendations.
10. Export an incident report for authorised use.

## 4. Initial disaster scope

The product vision includes:
- Floods
- Earthquakes
- Landslides
- Fires

**MVP scope recommendation:** implement flood impact analysis first, then add one secondary hazard only if time and data permit. The exact CV labels must be chosen from available datasets; do not imply that one model handles all hazards.

## 5. Objectives

### Computer vision objectives
- Build a reproducible image pipeline.
- Train or fine-tune at least one deep-learning model on a documented dataset.
- Produce visual predictions with confidence and uncertainty.
- Evaluate on a held-out test set.
- Provide qualitative error analysis and limitations.

### LLM and agentic AI objectives
- Build a RAG pipeline over trusted disaster-management documents.
- Orchestrate specialised agents with explicit inputs, tools and output schemas.
- Ground recommendations in supplied incident facts and retrieved sources.
- Require human approval for consequential actions.
- Record agent steps and evidence for audit.

### Integrated objective
Connect CV outputs to the LLM workflow through typed, versioned JSON contracts so that the agent can reason over observed detections and segmentation summaries without inventing visual facts.

## 6. Non-goals

The academic prototype will not:
- Replace emergency services or official command systems.
- Automatically dispatch personnel or vehicles.
- Publish public alerts or evacuation instructions.
- Guarantee that a route is safe or passable.
- Identify individuals or perform facial recognition.
- Estimate exact casualties from imagery.
- Treat image model confidence as a calibrated probability unless calibration is evaluated.
- Provide medical diagnosis or treatment instructions.
- Claim operational readiness for real disasters.

## 7. Deliverables

1. Working web prototype.
2. Dataset register and provenance notes.
3. Trained CV model weights or reproducible training code.
4. CV evaluation report and visual examples.
5. RAG corpus with source metadata.
6. Agent workflow and tool implementations.
7. Backend API and database schema.
8. Dashboard with map and evidence review.
9. Test report and known-limitations register.
10. Project report, presentation and demonstration.

## 8. Definition of success

The project is successful when:
- A user can create an incident and upload supported imagery.
- A reproducible CV model returns predictions and overlays.
- Predictions are stored with model and dataset version identifiers.
- The agent workflow uses CV results, incident facts and retrieved references.
- Every recommendation is traceable to evidence or explicitly marked as an assumption.
- A human can edit and approve the generated plan.
- The system can export an incident report.
- The two academic subject components can be evaluated independently.

## 9. Primary design principle

**Evidence first, recommendations second, human approval always.**
