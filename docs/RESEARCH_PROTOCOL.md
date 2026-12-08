# ResQ India — Research Protocol & Recorded Benchmark Results

**Research Title:** *Evidence-Grounded Multimodal LLM Agents for Geospatial Flood Impact Assessment in India*  
**Status:** Phase 4 (Assam U-Net Evaluation) & Phase 6 (Controlled Benchmark & Ablation Suite) **EXECUTED** — raw outputs preserved verbatim in `ml/reports/india_assam_evaluation.json` and `experiments/results/benchmark_summary.json`.

---

## 1. Research Question & Hypotheses

Can an evidence-grounded multi-agent LLM system improve **factual reliability**, **traceability**, and **spatial consistency** of flood-impact assessments in India by combining satellite-derived flood observations, deterministic geospatial context, and retrieved disaster-response documents—while operating on locally deployable models under constrained compute (`16 GB` Apple Silicon)?

- **H1:** Retrieval-augmented generation (Arm B) increases grounded document citations compared with standalone generation (Arm A).
- **H2:** Adding independent claim-level verification (Arm C vs `w/o Verifier`) catches cross-source contradictions without fabricating unverified claims.
- **H3:** Deterministic Indian GIS integration (`EPSG:7755` Shapely intersections) improves spatial consistency vs text-only baselines (Arm C vs `w/o Geospatial`).
- **H4:** Compact locally hosted `~7B` models (`qwen2.5-coder:7b-instruct-q4_K_M`) complete structured multi-agent assessments under interactive workstation latency (`< 60s` per incident).

---

## 2. Recorded Empirical Results

### 2.1 Sen1Floods11 Assam India Sentinel-1 U-Net Evaluation
Executed on CPU (`weights_digest: 284e0a212a79e215`, command: `.venv/bin/python ml/src/evaluation/evaluate_india.py`):

| Subset | Chips | Mean IoU | Mean Dice | Flood IoU | Flood Dice | Flood Precision | Flood Recall |
|---|---:|---:|---:|---:|---:|---:|---:|
| All local Assam S1Hand | 68 | 0.7274 | 0.8267 | 0.5290 | 0.6919 | 0.7823 | 0.6203 |
| Strictly unseen Assam val/test | 28 | 0.8001 | 0.8839 | 0.6792 | 0.8090 | 0.8343 | 0.7852 |

### 2.2 India Disaster Guidance Corpus Retrieval (`6` Gold Queries)
Executed against indexed NDMA, CWC, NRSC Flood Atlas, UNDRR, and WMO references:
- `Recall@1 = 0.8333` (`5/6`)
- `Recall@3 = 0.8333` (`5/6`)
- `Recall@5 = 1.0000` (`6/6`)
- `MRR = 0.8750`

### 2.3 Controlled Arm A / B / C & Ablation Comparison (`3` Curated India Cases: Assam `IN-AS-01`, Bihar Seeded Conflict `IN-BR-02`, Punjab Sparse Telemetry `IN-PB-03`)
Recorded via `.venv/bin/python experiments/run_research_benchmarks.py --live-ollama`:

| Configuration | Avg Claims/Case | Verified Total | Verified Rate | Spatial Consistency | Seeded Conflict Caught | Avg RAG Passages | Avg Latency (ms) |
|---|---:|---:|---:|---:|---|---:|---:|
| `arm_a_llm` (Standalone) | 1.00 | 0 | 0.000 | 0.000 | `false` | 0.0 | 10,447.0 |
| `arm_b_llm_rag` (+RAG) | 1.00 | 0 | 0.000 | 0.000 | `false` | 3.0 | 8,033.0 |
| `arm_c_multi_agent` (**Proposed 5-Agent**) | 8.33 | 12 | 0.480 | 1.000 | `true` | 3.0 | 14,454.7 |
| `ablation_wo_rag` | 5.33 | 3 | 0.188 | 1.000 | `true` | 0.0 | 9,883.0 |
| `ablation_wo_geospatial` | 6.33 | 9 | 0.474 | 0.000 | `false` | 3.0 | 13,070.3 |
| `ablation_wo_verifier` | 8.33 | 12 | 0.480 | 1.000 | `false` | 3.0 | 12,206.3 |
| `ablation_single_agent` | 1.00 | 0 | 0.000 | 1.000 | `true` | 3.0 | 7,279.7 |

**Live Local Ollama Probe (`IN-AS-01` Assam Case, `qwen2.5-coder:7b-instruct-q4_K_M`):**
- `arm_a_llm`: `12,403 ms`, `108` prompt / `47` completion tokens, `0 / 1` verified claims
- `arm_b_llm_rag`: `13,964 ms`, `213` prompt / `72` completion tokens, `0 / 1` verified claims
- `arm_c_multi_agent`: `12,500 ms`, `382` prompt / `86` completion tokens, `4 / 9` verified claims

---

## 3. Honest Limitations & Scientific Notes

1. Single-agent Arm A/B output is intentionally constrained by conservative safety guardrails (unverified incident prose is labeled `UNVERIFIED` rather than promoted as fact); thus Arm C's higher verified-claim yield reflects structured extraction from GIS, SAR metadata, and RAG evidence rather than post-hoc promotion of unverified prose.
2. Curated conflict & sparse-telemetry tests use controlled benchmark descriptions (`IN-AS-01`, `IN-BR-02`, `IN-PB-03`); Bihar and Punjab do not yet have co-registered Sen1Floods11 Sentinel-1 flood GeoTIFFs on disk.
3. All offline deterministic mode assertions (`benchmark_summary.json` / `test_phase6_research_eval.py`) remain independently reproducible via:
   ```bash
   .venv/bin/python experiments/run_research_benchmarks.py
   ```
