"""Local knowledge ingestion (Markdown + PDF), pgvector/Ollama vector embeddings, TF-IDF hybrid retrieval, and retrieval eval."""

from __future__ import annotations

import csv
import math
import re
from collections import Counter
from pathlib import Path
from typing import Any

import httpx
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.models.entities import KnowledgeChunk, KnowledgeSource

_TOKEN_RE = re.compile(r"[a-z0-9]+")


def _tokenize(text: str) -> list[str]:
    return _TOKEN_RE.findall(text.lower())


def _cosine(a: list[float], b: list[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    return dot / (na * nb) if (na > 0 and nb > 0) else 0.0


def try_ollama_embedding(text: str) -> list[float] | None:
    """Request local embedding from Ollama if running and embedding model is available."""
    if settings.model_provider != "ollama" or settings.allow_remote_inference:
        return None
    try:
        with httpx.Client(timeout=3.0) as client:
            resp = client.post(
                f"{settings.ollama_base_url.rstrip('/')}/api/embeddings",
                json={"model": settings.ollama_embed_model, "prompt": text[:2000]},
            )
            if resp.status_code == 200:
                emb = resp.json().get("embedding")
                if isinstance(emb, list) and emb:
                    return [float(v) for v in emb]
    except Exception:
        return None
    return None


def _extract_pdf_sections(pdf_path: Path) -> list[tuple[str, str]]:
    """Extract per-page sections from PDF using pypdf when installed."""
    try:
        import pypdf

        reader = pypdf.PdfReader(str(pdf_path))
        sections: list[tuple[str, str]] = []
        for idx, page in enumerate(reader.pages):
            txt = (page.extract_text() or "").strip()
            if txt:
                sections.append((f"Page {idx + 1}", txt))
        if sections:
            return sections
    except Exception:
        pass
    raw = pdf_path.read_bytes().decode("latin-1", errors="ignore")
    matches = re.findall(r"\(([^()]{4,200})\)\s*Tj", raw)
    joined = "\n".join(matches)
    return [("PDF Extract", joined[i : i + 800]) for i in range(0, len(joined), 800) if joined[i : i + 800].strip()]


def _chunk_markdown_by_section(markdown: str) -> list[tuple[str, str]]:
    chunks: list[tuple[str, str]] = []
    current_heading = "Overview"
    buffer: list[str] = []

    for line in markdown.splitlines():
        if line.startswith("## "):
            if buffer:
                body = "\n".join(buffer).strip()
                if body:
                    chunks.append((current_heading, body))
                buffer = []
            current_heading = line.removeprefix("## ").strip()
        elif line.startswith("# "):
            continue
        else:
            buffer.append(line)

    if buffer:
        body = "\n".join(buffer).strip()
        if body:
            chunks.append((current_heading, body))
    return chunks


def sync_knowledge_corpus(db: Session, knowledge_dir: Path | None = None) -> int:
    """Ingest approved Markdown/PDF sources from knowledge/source_register.csv into local DB."""
    base = knowledge_dir or settings.knowledge_dir
    register_path = base / "source_register.csv"
    if not register_path.exists():
        return 0

    ingested = 0
    with register_path.open("r", encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            source_id = row["source_id"].strip()
            existing = db.get(KnowledgeSource, source_id)
            is_active = row.get("is_active", "true").strip().lower() == "true"

            if existing is None:
                source = KnowledgeSource(
                    id=source_id,
                    title=row["title"].strip(),
                    publisher=row["publisher"].strip(),
                    published_at=row["published_at"].strip(),
                    source_url=row["source_url"].strip(),
                    hazard_type=row.get("hazard_type", "flood").strip(),
                    region=row.get("region", "Global").strip(),
                    licence=row.get("licence", "Unknown").strip(),
                    is_active=is_active,
                )
                db.add(source)
                db.flush()
            else:
                source = existing
                source.title = row["title"].strip()
                source.region = row.get("region", "Global").strip()
                source.is_active = is_active

            doc_path = base / row["filename"].strip()
            if doc_path.exists() and db.query(KnowledgeChunk).filter_by(source_id=source_id).count() == 0:
                if doc_path.suffix.lower() == ".pdf":
                    sections = _extract_pdf_sections(doc_path)
                else:
                    sections = _chunk_markdown_by_section(doc_path.read_text(encoding="utf-8"))

                for idx, (section, content) in enumerate(sections):
                    emb = try_ollama_embedding(f"{section}\n{content}") or []
                    vec_768 = emb if len(emb) == 768 else None
                    chunk = KnowledgeChunk(
                        id=f"{source_id}::chunk-{idx}",
                        source_id=source_id,
                        chunk_index=idx,
                        section=section,
                        content=content,
                        embedding_json=emb,
                        embedding_vector=vec_768,
                        metadata_json={
                            "hazard_type": source.hazard_type,
                            "region": source.region,
                            "embedding_model": settings.ollama_embed_model if emb else None,
                            "filename": row["filename"].strip(),
                        },
                    )
                    db.add(chunk)
                    ingested += 1

    db.commit()
    return ingested


def get_rag_status(db: Session) -> dict[str, Any]:
    """Report actual persisted embedding coverage and vector/pgvector retrieval readiness."""
    chunks = db.query(KnowledgeChunk).all()
    embedded = sum(1 for c in chunks if (c.embedding_json and len(c.embedding_json) > 0) or c.embedding_vector is not None)
    dialect = db.bind.dialect.name if db.bind is not None else "unknown"
    return {
        "total_chunks": len(chunks),
        "embedded_chunks": embedded,
        "vector_retrieval_available": embedded > 0,
        "pgvector_active": dialect == "postgresql",
        "lexical_retrieval_available": len(chunks) > 0,
        "embedding_model": settings.ollama_embed_model,
    }


def search_guidance(
    db: Session,
    query: str,
    hazard_type: str | None = None,
    region: str | None = None,
    top_k: int = 4,
) -> list[dict[str, Any]]:
    """Retrieve active guidance passages using pgvector/Ollama similarity + TF-IDF fallback."""
    q_tokens = _tokenize(query)
    if not q_tokens:
        return []

    stmt = (
        db.query(KnowledgeChunk, KnowledgeSource)
        .join(KnowledgeSource, KnowledgeChunk.source_id == KnowledgeSource.id)
        .filter(KnowledgeSource.is_active.is_(True))
    )
    if hazard_type and hazard_type != "unknown":
        stmt = stmt.filter(KnowledgeSource.hazard_type == hazard_type)

    rows = stmt.all()
    if not rows:
        return []

    q_emb = try_ollama_embedding(query)
    pg_vec_scores: dict[str, float] = {}
    dialect = db.bind.dialect.name if db.bind is not None else "sqlite"
    if dialect == "postgresql" and q_emb is not None and len(q_emb) == 768:
        try:
            vec_rows = (
                db.query(
                    KnowledgeChunk.id,
                    (1.0 - KnowledgeChunk.embedding_vector.cosine_distance(q_emb)).label("sim"),
                )
                .filter(KnowledgeChunk.embedding_vector.isnot(None))
                .all()
            )
            pg_vec_scores = {r.id: float(r.sim) for r in vec_rows}
        except Exception:
            pg_vec_scores = {}

    doc_tokens = [_tokenize(f"{source.title} {chunk.section} {chunk.content}") for chunk, source in rows]
    num_docs = len(doc_tokens)
    df: Counter[str] = Counter()
    for tokens in doc_tokens:
        df.update(set(tokens))

    q_tf = Counter(q_tokens)
    scored: list[tuple[float, str, KnowledgeChunk, KnowledgeSource]] = []

    for (chunk, source), tokens in zip(rows, doc_tokens):
        if not tokens:
            continue
        d_tf = Counter(tokens)
        dot = 0.0
        q_norm = 0.0
        d_norm = 0.0
        for term, q_count in q_tf.items():
            idf = math.log((num_docs + 1) / (df.get(term, 0) + 1)) + 1.0
            qw = q_count * idf
            q_norm += qw * qw
            if term in d_tf:
                dw = d_tf[term] * idf
                dot += qw * dw
        for term, d_count in d_tf.items():
            idf = math.log((num_docs + 1) / (df.get(term, 0) + 1)) + 1.0
            dw = d_count * idf
            d_norm += dw * dw

        tfidf_score = dot / (math.sqrt(q_norm) * math.sqrt(d_norm)) if (q_norm > 0 and d_norm > 0) else 0.0
        method = "tfidf"
        final_score = tfidf_score

        if chunk.id in pg_vec_scores:
            vec_score = pg_vec_scores[chunk.id]
            final_score = 0.65 * vec_score + 0.35 * tfidf_score
            method = "hybrid_pgvector_tfidf"
        elif q_emb is not None and chunk.embedding_json:
            vec_score = _cosine(q_emb, chunk.embedding_json)
            final_score = 0.65 * vec_score + 0.35 * tfidf_score
            method = "hybrid_ollama_tfidf"

        if region and source.region.lower() == region.lower():
            final_score *= 1.1

        if final_score > 0.0:
            scored.append((final_score, method, chunk, source))

    scored.sort(key=lambda item: item[0], reverse=True)
    return [
        {
            "source_id": source.id,
            "chunk_id": chunk.id,
            "title": source.title,
            "publisher": source.publisher,
            "published_at": source.published_at,
            "region": source.region,
            "url": source.source_url,
            "section": chunk.section,
            "text": chunk.content,
            "score": round(score, 4),
            "retrieval_method": method,
        }
        for score, method, chunk, source in scored[:top_k]
    ]


def evaluate_retrieval(
    db: Session,
    benchmark_queries: list[dict[str, Any]],
    top_k: int = 5,
) -> dict[str, Any]:
    """Compute Recall@1, Recall@3, Recall@k, and MRR over gold-labeled query-source pairs."""
    if not benchmark_queries:
        return {"query_count": 0, "recall_at_1": 0.0, "recall_at_3": 0.0, f"recall_at_{top_k}": 0.0, "mrr": 0.0, "details": []}

    hits_1 = 0
    hits_3 = 0
    hits_k = 0
    rr_sum = 0.0
    details: list[dict[str, Any]] = []

    for item in benchmark_queries:
        query = str(item["query"])
        expected_sources = set(item["expected_source_ids"])
        region = item.get("region")
        results = search_guidance(db, query, hazard_type="flood", region=region, top_k=top_k)
        returned_sources = [r["source_id"] for r in results]

        rank = next((idx + 1 for idx, sid in enumerate(returned_sources) if sid in expected_sources), None)
        if rank is not None:
            rr_sum += 1.0 / rank
            if rank == 1:
                hits_1 += 1
            if rank <= 3:
                hits_3 += 1
            if rank <= top_k:
                hits_k += 1

        details.append({
            "query": query,
            "expected_source_ids": sorted(expected_sources),
            "returned_source_ids": returned_sources,
            "first_relevant_rank": rank,
        })

    n = len(benchmark_queries)
    return {
        "query_count": n,
        "recall_at_1": round(hits_1 / n, 4),
        "recall_at_3": round(hits_3 / n, 4),
        f"recall_at_{top_k}": round(hits_k / n, 4),
        "mrr": round(rr_sum / n, 4),
        "details": details,
    }
