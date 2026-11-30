# 10 — Evaluation and Experiments

## 1. Evaluation philosophy

Evaluate the two subject components separately and then evaluate the integrated workflow. Do not report a single vague “AI accuracy” score.

## 2. Computer vision evaluation

### Dataset protocol
- Publish dataset source, licence and version.
- Describe label taxonomy.
- Describe event/region split.
- Keep test set held out.
- Report class balance.

### Experiments
- E1: simple baseline.
- E2: transfer-learning or improved architecture.
- E3: augmentation comparison.
- E4: image-size or tiling comparison, if relevant.
- E5: threshold analysis.
- E6: error analysis by scene condition or geography where metadata permits.

### Metrics
Use task-appropriate metrics:
- segmentation: IoU, Dice, per-class precision/recall
- classification: macro F1, per-class recall, confusion matrix
- detection: mAP, precision/recall

Include confidence intervals or repeated seeds if feasible. Do not compare scores from different test sets as if directly comparable.

## 3. LLM/RAG evaluation

Create a test set of incident scenarios and reference guidance questions.

Measure:
- retrieval relevance (precision@k or judged relevance)
- citation correctness
- factual consistency with incident record
- unsupported claim rate
- structured-output validity
- tool selection correctness
- missing-data recognition
- human edit/rejection rate

Use human review for a sample of outputs. A language model grading another language model is not sufficient by itself.

## 4. Agent workflow evaluation

Test:
- complete path with all required inputs
- missing coordinates
- no resource inventory
- retrieval returns no useful result
- conflicting incident reports
- low-confidence CV prediction
- malformed model output
- tool timeout
- unavailable LLM
- prompt-injection content in uploaded/retrieved documents

Expected behaviour should be to surface uncertainty, skip unsupported steps or fail safely.

## 5. Integrated system evaluation

Measure:
- end-to-end completion rate
- median and p95 latency
- failure rate by component
- report traceability
- reviewer correction rate
- user task completion time in a small usability test

## 6. Baselines and ablations

Possible comparisons:
- CV-only findings versus CV + human verification.
- LLM without RAG versus LLM with RAG.
- Single-pass prompt versus multi-step agent graph.
- Agent workflow with versus without structured CV evidence.

Keep the comparison fair and document model/prompt versions.

## 7. Results reporting template

| Experiment | Dataset/split | Model/config | Metric | Result | Notes |
|---|---|---|---|---|---|
| E1 | To be filled | To be filled | To be filled | Not run | |
| E2 | To be filled | To be filled | To be filled | Not run | |

Never fill the result column with expected or fabricated numbers.

## 8. Reproducibility checklist

- [ ] Dataset manifest committed.
- [ ] Licence and citations recorded.
- [ ] Split manifest saved.
- [ ] Random seeds recorded.
- [ ] Dependency versions pinned.
- [ ] Training config saved.
- [ ] Checkpoint digest recorded.
- [ ] Evaluation script versioned.
- [ ] Test metrics generated from held-out set.
- [ ] Failure examples documented.
- [ ] Agent prompt and graph versions recorded.
- [ ] RAG source snapshot recorded.
