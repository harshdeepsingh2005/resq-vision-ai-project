"""Phase 6 Tests: Reproducible Research Benchmark Suite (Arm A/B/C, Ablations & Retrieval)."""

from pathlib import Path

from experiments.run_research_benchmarks import run_all_benchmarks


def test_phase6_reproducible_benchmark_suite(tmp_path: Path) -> None:
    summary = run_all_benchmarks(live_ollama=False, output_dir=tmp_path)

    ret = summary["retrieval_benchmark"]
    assert ret["query_count"] == 6
    assert ret["recall_at_3"] >= 0.8
    assert ret["mrr"] > 0.6

    rows = {r["config_id"]: r for r in summary["arm_and_ablation_summary"]}
    assert set(rows.keys()) == {
        "arm_a_llm",
        "arm_b_llm_rag",
        "arm_c_multi_agent",
        "ablation_wo_rag",
        "ablation_wo_geospatial",
        "ablation_wo_verifier",
        "ablation_single_agent",
    }

    # Arm C must outperform Arm A on verified claim rate, spatial consistency, and contradiction recall
    assert rows["arm_c_multi_agent"]["cases_evaluated"] == 10
    assert rows["arm_c_multi_agent"]["spatial_consistency_rate"] == 1.0
    assert rows["arm_a_llm"]["spatial_consistency_rate"] == 0.0
    assert rows["arm_c_multi_agent"]["verified_claim_rate"] > rows["arm_a_llm"]["verified_claim_rate"]
    assert rows["arm_c_multi_agent"]["seeded_conflict_caught"] is True
    assert rows["arm_c_multi_agent"]["contradiction_recall"] == 1.0
    assert rows["ablation_wo_geospatial"]["spatial_consistency_rate"] == 0.0

    meta = summary["experiment_metadata"]
    assert meta["random_seed"] == 42
    assert "workflow_version" in meta and "prompt_version" in meta and "device" in meta

    assert (tmp_path / "benchmark_summary.json").exists()
    assert (tmp_path / "benchmark_summary.csv").exists()
