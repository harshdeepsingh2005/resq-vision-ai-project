# 15 — Demo and Presentation Guide

## 1. Suggested 7–10 minute demonstration

### Part 1 — Problem (1 minute)
Explain fragmented disaster imagery and reports, and the need to organise evidence quickly.

### Part 2 — CV demonstration (2 minutes)
- Open a sample flood image.
- Run the trained segmentation model.
- Show original image and predicted mask overlay.
- Show model version and evaluation metrics.
- Explain one failure case and uncertainty.

### Part 3 — Agentic AI demonstration (3 minutes)
- Start an assessment for the incident.
- Show the graph progressing through assessment and retrieval.
- Open retrieved source passages.
- Show geospatial/resource steps only if data is actually available.
- Show the draft response options and missing information.

### Part 4 — Human review (1 minute)
- Edit or reject a recommendation.
- Approve the reviewed report.
- Explain why no real dispatch is automated.

### Part 5 — Academic contribution (1–2 minutes)
Explain CV methodology and metrics separately from LLM/RAG/agent evaluation.

## 2. Subject mapping

| Subject | Demonstrable work | Evidence |
|---|---|---|
| Deep Learning for Computer Vision | U-Net/other trained model, preprocessing, segmentation/detection | Code, checkpoints, plots, metrics, prediction overlays |
| LLMs and Agentic AI | RAG, LangGraph, tools, structured outputs, multi-step planning | Graph, prompts, retrieval evaluation, traces, test cases |
| Integration | CV output feeds agent workflow | End-to-end demo and typed JSON contract |

## 3. Likely viva questions

### Computer vision
- Why did you choose segmentation instead of only classification?
- How did you prevent train/test leakage?
- What do IoU and Dice measure?
- Why is class imbalance important?
- How does the model fail under cloud, shadow or low resolution?
- What is transfer learning?
- How do you know your model generalises?

### LLM and agentic AI
- What is the difference between an LLM and an agent?
- Why use a graph orchestrator?
- What does RAG add?
- How are citations attached to claims?
- How do you prevent prompt injection?
- What happens when a tool fails?
- Why are structured outputs useful?
- How do you evaluate hallucination and tool selection?

### System and ethics
- Why is the system advisory?
- How do you handle inaccurate detections?
- What if the map data is outdated?
- How do you protect uploaded images?
- What happens when the model has never seen a particular disaster?

## 4. Presentation rule

Show actual outputs from your own runs. Clearly label mock data, synthetic examples and unimplemented features. Never invent performance results or claim deployment readiness.
