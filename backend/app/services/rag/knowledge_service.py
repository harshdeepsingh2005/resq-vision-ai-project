"""Local knowledge ingestion (Markdown + PDF), Ollama vector embeddings, and TF-IDF hybrid retrieval."""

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


def _extract_pdf_text(pdf_path: Path) -> str:
    """Extract text from PDF using pypdf if installed, or basic literal string scan."""
    try:
        import pypdf  # type: ignore

        reader = pypdf.PdfReader(str(pdf_path))
        return "\n".join(page.extract_text() or "" for page in reader.pages)
    except Exception:
        raw = pdf_path.read_bytes().decode("latin-1", errors="ignore")
        matches = re.findall(r"\(([^()]{4,200})\)\s*Tj", raw)
        return "\n".join(matches)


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

            doc_path = base / row["filename"].strip()
            if doc_path.exists() and db.query(KnowledgeChunk).filter_by(source_id=source_id).count() == 0:
                if doc_path.suffix.lower() == ".pdf":
                    text = _extract_pdf_text(doc_path)
                    sections = [("PDF Extract", text[i : i + 800]) for i in range(0, len(text), 800) if text[i : i + 800].strip()]
                else:
                    sections = _chunk_markdown_by_section(doc_path.read_text(encoding="utf-8"))

                for idx, (section, content) in enumerate(sections):
                    emb = try_ollama_embedding(f"{section}\n{content}") or []
                    chunk = KnowledgeChunk(
                        id=f"{source_id}::chunk-{idx}",
                        source_id=source_id,
                        chunk_index=idx,
                        section=section,
                        content=content,
                        embedding_json=emb,
                        metadata_json={
                            "hazard_type": source.hazard_type,
                            "region": source.region,
                            "embedding_model": settings.ollama_embed_model if emb else None,
                        },
                    )
                    db.add(chunk)
                    ingested += 1

    db.commit()
    return ingested


def get_rag_status(db: Session) -> dict[str, Any]:
    """Report actual persisted embedding coverage and vector retrieval readiness."""
    chunks = db.query(KnowledgeChunk).all()
    embedded = sum(1 for c in chunks if c.embedding_json and len(c.embedding_json) > 0)
    return {
        "total_chunks": len(chunks),
        "embedded_chunks": embedded,
        "vector_retrieval_available": embedded > 0,
        "lexical_retrieval_available": len(chunks) > 0,
        "embedding_model": settings.ollama_embed_model,
    }


def search_guidance(
    db: Session,
    query: str,
    hazard_type: str | None = None,
    top_k: int = 4,
) -> list[dict[str, Any]]:
    """Retrieve active guidance passages using local Ollama vector similarity + TF-IDF fallback."""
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
    doc_tokens = [_tokenize(f"{chunk.section} {chunk.content}") for chunk, _ in rows]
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

        if q_emb is not None and chunk.embedding_json:
            vec_score = _cosine(q_emb, chunk.embedding_json)
            final_score = 0.65 * vec_score + 0.35 * tfidf_score
            method = "hybrid_ollama_tfidf"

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
            "url": source.source_url,
            "section": chunk.section,
            "text": chunk.content,
            "score": round(score, 4),
            "retrieval_method": method,
        }
        for score, method, chunk, source in scored[:top_k]
    ]
