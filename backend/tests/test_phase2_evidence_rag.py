"""Phase 2 tests: canonical Claim model, claim review API, India RAG corpus, pypdf extraction, and Recall@k/MRR."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine

import backend.app.db.session as db_session
import backend.app.main as app_main
from backend.app.db.session import Base, SessionLocal, engine
from backend.app.main import app
from backend.app.models.entities import Assessment, ClaimRecord, Incident, KnowledgeSource, User
from backend.app.schemas.contracts import ClaimContract
from backend.app.services.rag.knowledge_service import (
    _extract_pdf_sections,
    evaluate_retrieval,
    get_rag_status,
    sync_knowledge_corpus,
)
from backend.app.services.reports.report_service import render_simple_pdf


@pytest.fixture()
def isolated_phase2_db(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    test_engine = create_engine(
        f"sqlite:///{tmp_path / 'test_p2.db'}",
        connect_args={"check_same_thread": False},
        future=True,
    )
    monkeypatch.setattr(db_session, "engine", test_engine)
    monkeypatch.setattr(app_main, "engine", test_engine)
    SessionLocal.configure(bind=test_engine)
    Base.metadata.create_all(bind=test_engine)
    try:
        yield
    finally:
        SessionLocal.configure(bind=engine)
        test_engine.dispose()


def test_claim_contract_and_review_workflow(isolated_phase2_db):
    contract = ClaimContract(
        claim_id="CLM-001",
        claim_text="Sentinel-1 U-Net mask covers 1.42 km2 in Assam.",
        claim_category="flood_extent",
        source_references=["scene:India_1017769_S1Hand"],
        source_timestamps=["2016-08-12"],
        geographic_reference="Assam / Nagaon",
        evidence_type="sar_segmentation",
        verification_status="INFERRED",
        uncertainty_note="Uncalibrated softmax threshold; no field confirmation.",
        reviewer_decision="pending",
    )
    assert contract.verification_status == "INFERRED"

    with SessionLocal() as db:
        u = User(id="user-local-analyst", email="analyst@resqvision.local", display_name="Lead Flood Analyst")
        inc = Incident(id="inc-1", title="Assam Flood Case", hazard_type="flood", created_by=u.id)
        ass = Assessment(id="ass-1", incident_id=inc.id, created_by=u.id)
        db.add_all([u, inc, ass])
        db.flush()

        rec = ClaimRecord(
            id="clm-uuid-1",
            incident_id=inc.id,
            assessment_id=ass.id,
            claim_code=contract.claim_id,
            claim_text=contract.claim_text,
            claim_category=contract.claim_category,
            source_references_json=contract.source_references,
            source_timestamps_json=contract.source_timestamps,
            geographic_reference=contract.geographic_reference,
            evidence_type=contract.evidence_type,
            verification_status=contract.verification_status,
            uncertainty_note=contract.uncertainty_note,
        )
        db.add(rec)
        db.commit()

    with TestClient(app) as client:
        res_list = client.get("/api/v1/incidents/inc-1/claims")
        assert res_list.status_code == 200
        assert res_list.json()["total"] == 1
        assert res_list.json()["items"][0]["verification_status"] == "INFERRED"

        rev = client.post(
            "/api/v1/claims/clm-uuid-1/review",
            json={"decision": "edited", "notes": "Confirmed region; mask needs check", "edited_claim_text": "Edited claim text."},
        )
        assert rev.status_code == 200
        assert rev.json()["reviewer_decision"] == "edited"
        assert rev.json()["claim_text"] == "Edited claim text."


def test_india_corpus_retrieval_eval_and_pypdf(isolated_phase2_db, tmp_path: Path):
    pdf_path = tmp_path / "sample.pdf"
    pdf_path.write_bytes(render_simple_pdf("Central Water Commission Warning Level and Danger Level test."))
    sections = _extract_pdf_sections(pdf_path)
    assert len(sections) >= 1
    assert "Warning Level" in sections[0][1]

    with SessionLocal() as db:
        added = sync_knowledge_corpus(db)
        assert added >= 6
        sources = db.query(KnowledgeSource).all()
        source_ids = {s.id for s in sources}
        assert {"SRC-NDMA-FLOOD-CORE", "SRC-CWC-FORECAST-REF", "SRC-NRSC-ATLAS-2023"}.issubset(source_ids)

        status = get_rag_status(db)
        assert status["total_chunks"] >= 10
        assert status["lexical_retrieval_available"] is True

        benchmark = [
            {"query": "CWC Warning Level Danger Level Highest Flood Level gauge", "expected_source_ids": ["SRC-CWC-FORECAST-REF"], "region": "India"},
            {"query": "NRSC Flood Affected Area Atlas Brahmaputra Assam SAR speckle", "expected_source_ids": ["SRC-NRSC-ATLAS-2023"], "region": "India"},
            {"query": "NDMA Disaster Management Act statutory authority DDMA", "expected_source_ids": ["SRC-NDMA-FLOOD-CORE"], "region": "India"},
        ]
        eval_out = evaluate_retrieval(db, benchmark, top_k=5)
        assert eval_out["query_count"] == 3
        assert eval_out["recall_at_1"] == 1.0
        assert eval_out["mrr"] == 1.0

    with TestClient(app) as client:
        r = client.post("/api/v1/guidance/evaluate", json={"queries": benchmark, "top_k": 3})
        assert r.status_code == 200
        assert r.json()["recall_at_3"] == 1.0

        r_hi = client.post("/api/v1/knowledge/ask", json={"query": "hi"})
        assert r_hi.status_code == 200
        assert "ResQ AI" in r_hi.json()["answer"]

        r_pred = client.post("/api/v1/knowledge/ask", json={"query": "What is the U-Net flood model accuracy?"})
        assert r_pred.status_code == 200
        assert r_pred.json()["grounded"] is True
