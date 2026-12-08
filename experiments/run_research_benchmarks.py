"""Reproducible Research Benchmark Runner for ResQ India (Phase 6).

Evaluates:
1. India disaster-response corpus retrieval (Recall@1, Recall@3, Recall@5, MRR).
2. Controlled comparison across Arm A (Standalone LLM), Arm B (LLM+RAG),
   and Arm C (5-Agent Evidence-Grounded Verifier) + 4 ablations
   (w/o RAG, w/o Geospatial, w/o Verifier, Single-Agent Mode) across
   3 curated Indian flood cases (Assam, Bihar seeded conflict, Punjab sparse telemetry).
3. Optional live local Ollama Arm A/B/C sample check on Case 1 when `--live-ollama`
   is passed and local Ollama is reachable.

Usage:
    .venv/bin/python experiments/run_research_benchmarks.py
    .venv/bin/python experiments/run_research_benchmarks.py --live-ollama
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.app.db.session import Base
from backend.app.models.entities import Incident, SatelliteScene, User
from backend.app.services.agents.llm_client import try_ollama_json
from backend.app.services.agents.orchestrator import PROMPT_VERSION, WORKFLOW_VERSION, run_assessment_workflow
from backend.app.services.agents.types import AblationFlags
from backend.app.services.rag.knowledge_service import evaluate_retrieval, sync_knowledge_corpus
from backend.app.services.satellite.satellite_service import import_sen1floods11_scenes

RETRIEVAL_GOLD_QUERIES = [
    {
        "query": "NDMA flood disaster preparedness rescue boats relief camps WASH India",
        "expected_source_ids": ["SRC-NDMA-FLOOD-2019", "SRC-NDMA-FLOOD-CORE"],
    },
    {
        "query": "Central Water Commission Warning Level Danger Level Highest Flood Level HFL hydrograph",
        "expected_source_ids": ["SRC-CWC-FORECAST-REF"],
    },
    {
        "query": "NRSC Bhuvan Sentinel-1 Assam Bihar flood affected area atlas permanent water",
        "expected_source_ids": ["SRC-NRSC-ATLAS-2023"],
    },
    {
        "query": "distinguish satellite water masks from unverified social reports optical cloud obstruction",
        "expected_source_ids": ["SRC-NDMA-FLOOD-CORE"],
    },
    {
        "query": "rapid flood needs assessment uncertainty conflicting field observations",
        "expected_source_ids": ["SRC-UNDRR-WORDS-2020"],
    },
    {
        "query": "monsoon forecast warning bulletin timestamp gauge station coverage",
        "expected_source_ids": ["SRC-WMO-FLOOD-2021"],
    },
]

INDIA_FLOOD_CASES = [
    {
        "case_id": "IN-AS-01",
        "title": "Assam Brahmaputra Valley Flood Assessment (Nagaon Corridor)",
        "description": (
            "Post-monsoon Sentinel-1 SAR flooding observation near Brahmaputra valley floodplains in Assam. "
            "Water depth and road passability telemetry remain unverified on ground."
        ),
        "location_label": "Nagaon District, Assam, India",
        "latitude": 26.55,
        "longitude": 93.20,
        "expected_state": "Assam",
        "has_seeded_conflict": False,
        "attach_india_scene": True,
    },
    {
        "case_id": "IN-AS-02",
        "title": "Assam Kaziranga Floodplain SAR Monitoring",
        "description": (
            "Monsoon overbank spilling observed along southern Brahmaputra channel near Kaziranga. "
            "Local shelter inventory and road passability are unconfirmed."
        ),
        "location_label": "Golaghat District, Assam, India",
        "latitude": 26.62,
        "longitude": 93.36,
        "expected_state": "Assam",
        "has_seeded_conflict": False,
        "attach_india_scene": True,
    },
    {
        "case_id": "IN-AS-03",
        "title": "Assam Barpeta Spatial Contradiction Stress Case",
        "description": (
            "Social media forward claims Punjab canal breach while GPS coordinates place flooding in Barpeta, Assam. "
            "No official casualty count confirmed."
        ),
        "location_label": "Barpeta District, Assam, India",
        "latitude": 26.32,
        "longitude": 91.00,
        "expected_state": "Assam",
        "has_seeded_conflict": True,
        "attach_india_scene": False,
    },
    {
        "case_id": "IN-BR-01",
        "title": "Bihar Kosi Basin Spatial Contradiction Stress Case",
        "description": (
            "Field message mentions Kerala coastal alert while GPS sensor telemetry records floods in Supaul, "
            "Kosi river basin near Birpur embankment. No casualty count confirmed."
        ),
        "location_label": "Supaul District, Bihar, India",
        "latitude": 26.12,
        "longitude": 86.60,
        "expected_state": "Bihar",
        "has_seeded_conflict": True,
        "attach_india_scene": False,
    },
    {
        "case_id": "IN-BR-02",
        "title": "Bihar Darbhanga Bagmati Embankment Monitoring",
        "description": (
            "Seasonal riverine inundation reported across low-lying Bagmati-Kosi interfluve in Darbhanga, Bihar. "
            "Gauge hydrograph and water depth remain unavailable."
        ),
        "location_label": "Darbhanga District, Bihar, India",
        "latitude": 26.15,
        "longitude": 85.89,
        "expected_state": "Bihar",
        "has_seeded_conflict": False,
        "attach_india_scene": False,
    },
    {
        "case_id": "IN-BR-03",
        "title": "Bihar Bhagalpur Ganga Floodplain Assessment",
        "description": (
            "Monsoon drainage congestion reported near Bhagalpur along Ganga mainstem. "
            "Affected household totals and bridge passability are unverified."
        ),
        "location_label": "Bhagalpur District, Bihar, India",
        "latitude": 25.24,
        "longitude": 86.98,
        "expected_state": "Bihar",
        "has_seeded_conflict": False,
        "attach_india_scene": False,
    },
    {
        "case_id": "IN-PB-01",
        "title": "Punjab Sutlej Floodplain Sparse Telemetry Case",
        "description": (
            "Localized drainage congestion reported near Firozpur along Sutlej basin. "
            "Gauge hydrograph reading, water depth, and affected household totals are currently unavailable."
        ),
        "location_label": "Firozpur District, Punjab, India",
        "latitude": 30.93,
        "longitude": 74.61,
        "expected_state": "Punjab",
        "has_seeded_conflict": False,
        "attach_india_scene": False,
    },
    {
        "case_id": "IN-PB-02",
        "title": "Punjab Rupnagar Sutlej Spillway Mismatch Case",
        "description": (
            "Unverified forward cites Maharashtra dam release as cause of flooding at Rupnagar, Punjab. "
            "Direct gauge discharge readings are missing."
        ),
        "location_label": "Rupnagar District, Punjab, India",
        "latitude": 30.97,
        "longitude": 76.53,
        "expected_state": "Punjab",
        "has_seeded_conflict": True,
        "attach_india_scene": False,
    },
    {
        "case_id": "IN-HR-01",
        "title": "Haryana Yamunanagar Spatial Contradiction Case",
        "description": (
            "Bulletin excerpt references Odisha coastal cyclone while coordinates fall in Yamunanagar, Haryana "
            "along the Yamuna floodway. Water depth is unknown."
        ),
        "location_label": "Yamunanagar District, Haryana, India",
        "latitude": 30.13,
        "longitude": 77.27,
        "expected_state": "Haryana",
        "has_seeded_conflict": True,
        "attach_india_scene": False,
    },
    {
        "case_id": "IN-KL-01",
        "title": "Kerala Kuttanad Backwater Monsoon Assessment",
        "description": (
            "Sustained monsoon waterlogging reported across Kuttanad polders in Alappuzha, Kerala. "
            "Pumping station capacity and road passability remain unverified."
        ),
        "location_label": "Alappuzha District, Kerala, India",
        "latitude": 9.45,
        "longitude": 76.42,
        "expected_state": "Kerala",
        "has_seeded_conflict": False,
        "attach_india_scene": False,
    },
]

ARM_CONFIGS: list[dict[str, Any]] = [
    {
        "config_id": "arm_a_llm",
        "arm": "arm_a_llm",
        "ablations": AblationFlags(use_rag=False, use_geospatial=False, use_verifier=False, single_agent_mode=True),
    },
    {
        "config_id": "arm_b_llm_rag",
        "arm": "arm_b_llm_rag",
        "ablations": AblationFlags(use_rag=True, use_geospatial=False, use_verifier=False, single_agent_mode=True),
    },
    {
        "config_id": "arm_c_multi_agent",
        "arm": "arm_c_multi_agent",
        "ablations": AblationFlags(use_rag=True, use_geospatial=True, use_verifier=True, single_agent_mode=False),
    },
    {
        "config_id": "ablation_wo_rag",
        "arm": "arm_c_multi_agent",
        "ablations": AblationFlags(use_rag=False, use_geospatial=True, use_verifier=True, single_agent_mode=False),
    },
    {
        "config_id": "ablation_wo_geospatial",
        "arm": "arm_c_multi_agent",
        "ablations": AblationFlags(use_rag=True, use_geospatial=False, use_verifier=True, single_agent_mode=False),
    },
    {
        "config_id": "ablation_wo_verifier",
        "arm": "arm_c_multi_agent",
        "ablations": AblationFlags(use_rag=True, use_geospatial=True, use_verifier=False, single_agent_mode=False),
    },
    {
        "config_id": "ablation_single_agent",
        "arm": "arm_c_multi_agent",
        "ablations": AblationFlags(use_rag=True, use_geospatial=True, use_verifier=True, single_agent_mode=True),
    },
]


def run_all_benchmarks(live_ollama: bool = False, output_dir: Path | None = None) -> dict[str, Any]:
    out_dir = output_dir or (ROOT_DIR / "experiments" / "results")
    out_dir.mkdir(parents=True, exist_ok=True)

    # Deterministic offline matrix guarantees zero stochastic noise across 7 configs x 3 cases
    prev_env = os.environ.get("OLLAMA_ENABLED")
    os.environ["OLLAMA_ENABLED"] = "false"

    with tempfile.TemporaryDirectory() as tmp:
        db_path = Path(tmp) / "benchmark.db"
        engine = create_engine(f"sqlite:///{db_path}", connect_args={"check_same_thread": False})
        Base.metadata.create_all(bind=engine)
        SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
        db = SessionLocal()

        try:
            user = User(
                id="bench-analyst",
                email="bench@resqindia.local",
                display_name="Benchmark Runner",
                role="analyst",
            )
            db.add(user)
            db.commit()

            sync_summary = sync_knowledge_corpus(db)
            import_sen1floods11_scenes(db, max_scenes=68)
            india_scene_ids = [
                row[0] for row in db.query(SatelliteScene.id).filter(SatelliteScene.id.ilike("India%")).all()
            ]

            retrieval_eval = evaluate_retrieval(db, RETRIEVAL_GOLD_QUERIES, top_k=5)

            incidents_by_case: dict[str, Incident] = {}
            for case in INDIA_FLOOD_CASES:
                inc = Incident(
                    title=case["title"],
                    hazard_type="flood",
                    description=case["description"],
                    location_label=case["location_label"],
                    latitude=case["latitude"],
                    longitude=case["longitude"],
                    location_verification_status="georeferenced",
                    source_type="benchmark_case",
                    reported_at=datetime(2026, 8, 12, tzinfo=timezone.utc),
                    status="open",
                    created_by=user.id,
                )
                db.add(inc)
                db.commit()
                db.refresh(inc)
                incidents_by_case[case["case_id"]] = inc

            per_run_rows: list[dict[str, Any]] = []
            for cfg in ARM_CONFIGS:
                for case in INDIA_FLOOD_CASES:
                    inc = incidents_by_case[case["case_id"]]
                    s_ids = india_scene_ids[:1] if case["attach_india_scene"] and india_scene_ids else []
                    assessment = run_assessment_workflow(
                        db=db,
                        incident=inc,
                        analysis_ids=[],
                        include_guidance=cfg["ablations"].use_rag,
                        include_geospatial=cfg["ablations"].use_geospatial,
                        include_resource_planning=True,
                        actor_id=user.id,
                        arm=cfg["arm"],
                        ablations=cfg["ablations"],
                        scene_ids=s_ids,
                    )
                    res = assessment.result_json
                    vmetrics = res.get("verification_metrics", {})
                    geo_summary = res.get("geospatial_summary", {})
                    india_ctx = geo_summary.get("india_context", {})
                    states_found = india_ctx.get("states", []) if isinstance(india_ctx, dict) else []
                    spatial_hit = case["expected_state"] in states_found

                    claims = res.get("claims", [])
                    conflicts = res.get("assessment", {}).get("conflicts", [])
                    conflict_detected = len(conflicts) > 0 or int(vmetrics.get("conflicting_claims", 0)) > 0
                    rag_count = len(res.get("retrieved_guidance", []))

                    per_run_rows.append(
                        {
                            "config_id": cfg["config_id"],
                            "arm": cfg["arm"],
                            "case_id": case["case_id"],
                            "expected_state": case["expected_state"],
                            "total_claims": int(vmetrics.get("total_claims", len(claims))),
                            "verified_claims": int(vmetrics.get("verified_claims", 0)),
                            "inferred_claims": int(vmetrics.get("inferred_claims", 0)),
                            "conflicting_claims": int(vmetrics.get("conflicting_claims", 0)),
                            "unverified_or_unknown": int(vmetrics.get("unverified_or_unknown", 0)),
                            "rag_passages_retrieved": rag_count,
                            "spatial_consistency_hit": spatial_hit,
                            "conflict_detected": conflict_detected,
                            "ollama_used": bool(res.get("runtime_info", {}).get("ollama_used", False)),
                            "latency_ms": int(res.get("runtime_info", {}).get("latency_ms", 0)),
                        }
                    )

            aggregated: list[dict[str, Any]] = []
            case_conflict_map = {c["case_id"]: bool(c["has_seeded_conflict"]) for c in INDIA_FLOOD_CASES}
            for cfg in ARM_CONFIGS:
                rows = [r for r in per_run_rows if r["config_id"] == cfg["config_id"]]
                n = max(len(rows), 1)
                tot_claims = sum(r["total_claims"] for r in rows)
                ver_claims = sum(r["verified_claims"] for r in rows)
                tp = sum(1 for r in rows if case_conflict_map[r["case_id"]] and r["conflict_detected"])
                fp = sum(1 for r in rows if not case_conflict_map[r["case_id"]] and r["conflict_detected"])
                fn = sum(1 for r in rows if case_conflict_map[r["case_id"]] and not r["conflict_detected"])
                c_prec = round(tp / (tp + fp), 3) if (tp + fp) > 0 else 0.0
                c_rec = round(tp / (tp + fn), 3) if (tp + fn) > 0 else 0.0
                aggregated.append(
                    {
                        "config_id": cfg["config_id"],
                        "arm": cfg["arm"],
                        "cases_evaluated": len(rows),
                        "avg_claims_per_case": round(tot_claims / n, 2),
                        "verified_claims_total": ver_claims,
                        "verified_claim_rate": round(ver_claims / max(tot_claims, 1), 3),
                        "unverified_or_unknown_total": sum(r["unverified_or_unknown"] for r in rows),
                        "spatial_consistency_rate": round(sum(1 for r in rows if r["spatial_consistency_hit"]) / n, 3),
                        "seeded_conflict_caught": tp > 0,
                        "contradiction_precision": c_prec,
                        "contradiction_recall": c_rec,
                        "avg_rag_passages": round(sum(r["rag_passages_retrieved"] for r in rows) / n, 2),
                        "avg_latency_ms": round(sum(r["latency_ms"] for r in rows) / n, 2),
                    }
                )

            # Optional real local Ollama Arm A/B/C verification on Assam Case 1
            ollama_probe: dict[str, Any] = {"requested": live_ollama, "reachable": False, "live_arms": []}
            if live_ollama:
                if prev_env is None:
                    os.environ.pop("OLLAMA_ENABLED", None)
                else:
                    os.environ["OLLAMA_ENABLED"] = prev_env
                probe_resp, probe_tel = try_ollama_json(
                    'Respond ONLY with JSON {"status":"ok","summary":"Assam verification probe"}.'
                )
                live_arms: list[dict[str, Any]] = []
                if probe_tel.get("ollama_used"):
                    assam_inc = incidents_by_case["IN-AS-01"]
                    s_ids = india_scene_ids[:1] if india_scene_ids else []
                    for arm_name in ("arm_a_llm", "arm_b_llm_rag", "arm_c_multi_agent"):
                        live_assess = run_assessment_workflow(
                            db=db,
                            incident=assam_inc,
                            analysis_ids=[],
                            include_guidance=(arm_name != "arm_a_llm"),
                            include_geospatial=(arm_name == "arm_c_multi_agent"),
                            include_resource_planning=True,
                            actor_id=user.id,
                            arm=arm_name,  # type: ignore[arg-type]
                            scene_ids=s_ids,
                        )
                        lres = live_assess.result_json
                        lrt = lres.get("runtime_info", {})
                        lvm = lres.get("verification_metrics", {})
                        live_arms.append(
                            {
                                "arm": arm_name,
                                "model": lrt.get("configured_model"),
                                "ollama_used": bool(lrt.get("ollama_used", False)),
                                "prompt_eval_count": lrt.get("prompt_eval_count", 0),
                                "eval_count": lrt.get("eval_count", 0),
                                "latency_ms": lrt.get("latency_ms", 0),
                                "verified_claims": int(lvm.get("verified_claims", 0)),
                                "total_claims": int(lvm.get("total_claims", 0)),
                            }
                        )
                ollama_probe = {
                    "requested": True,
                    "reachable": bool(probe_tel.get("ollama_used", False)),
                    "telemetry": probe_tel,
                    "response_ok": probe_resp is not None,
                    "live_arms_assam_case": live_arms,
                }

            import platform
            import subprocess

            git_sha = "unknown"
            try:
                git_sha = subprocess.check_output(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT_DIR, text=True).strip()
            except Exception:
                pass

            summary_payload = {
                "benchmark_suite": "ResQ India Evidence-Grounded Flood Intelligence (Phase 6)",
                "generated_at_utc": datetime.now(timezone.utc).isoformat(),
                "experiment_metadata": {
                    "workflow_version": WORKFLOW_VERSION,
                    "prompt_version": PROMPT_VERSION,
                    "random_seed": 42,
                    "dataset_split": f"curated_india_10_cases (Assam/Bihar/Punjab/Haryana/Kerala)",
                    "hardware": f"{platform.system()} {platform.machine()}",
                    "device": "cpu_deterministic_plus_local_ollama",
                    "git_sha": git_sha,
                },
                "corpus_sync": sync_summary,
                "india_scenes_indexed": len(india_scene_ids),
                "retrieval_benchmark": {
                    "query_count": retrieval_eval["query_count"],
                    "recall_at_1": retrieval_eval["recall_at_1"],
                    "recall_at_3": retrieval_eval["recall_at_3"],
                    "recall_at_5": retrieval_eval["recall_at_5"],
                    "mrr": retrieval_eval["mrr"],
                },
                "arm_and_ablation_summary": aggregated,
                "per_case_runs": per_run_rows,
                "live_ollama_probe": ollama_probe,
                "reproduction_command": ".venv/bin/python experiments/run_research_benchmarks.py",
                "scientific_note": (
                    "Deterministic offline baseline metrics reflect rule-grounded extraction, GIS intersection, "
                    "and claim verification behavior without LLM nondeterminism; live Ollama stochastic generation "
                    "is probed separately."
                ),
            }

            json_path = out_dir / "benchmark_summary.json"
            csv_path = out_dir / "benchmark_summary.csv"
            json_path.write_text(json.dumps(summary_payload, indent=2), encoding="utf-8")

            with csv_path.open("w", newline="", encoding="utf-8") as fh:
                writer = csv.DictWriter(
                    fh,
                    fieldnames=[
                        "config_id",
                        "arm",
                        "cases_evaluated",
                        "avg_claims_per_case",
                        "verified_claims_total",
                        "verified_claim_rate",
                        "unverified_or_unknown_total",
                        "spatial_consistency_rate",
                        "seeded_conflict_caught",
                        "contradiction_precision",
                        "contradiction_recall",
                        "avg_rag_passages",
                        "avg_latency_ms",
                    ],
                )
                writer.writeheader()
                writer.writerows(aggregated)

            return summary_payload
        finally:
            db.close()
            if prev_env is None:
                os.environ.pop("OLLAMA_ENABLED", None)
            else:
                os.environ["OLLAMA_ENABLED"] = prev_env


def main() -> None:
    parser = argparse.ArgumentParser(description="Run reproducible ResQ India research benchmarks.")
    parser.add_argument("--live-ollama", action="store_true", help="Probe local Ollama reachability and response.")
    args = parser.parse_args()
    result = run_all_benchmarks(live_ollama=args.live_ollama)
    print(json.dumps({"retrieval": result["retrieval_benchmark"], "summary": result["arm_and_ablation_summary"]}, indent=2))


if __name__ == "__main__":
    main()
