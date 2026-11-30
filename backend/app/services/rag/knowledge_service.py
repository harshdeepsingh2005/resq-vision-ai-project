"""Local knowledge ingestion, chunking, and source-cited retrieval."""

from __future__ import annotations

import csv
import math
import re
from collections import Counter
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.models.entities import KnowledgeChunk, KnowledgeSource

_TOKEN_RE = re.compile(r"[a-z0-9]+")


def _tokenize(text: str) -> list[str]:
    return _TOKEN_RE.findall(text.lower())


def _chunk_markdown_by_section(markdown: str) -> list[tuple[str, str]]:
    """Split markdown into (section_heading, content) pairs."""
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
    """Ingest approved sources from knowledge/source_register.csv into local DB."""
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
                sections = _chunk_markdown_by_section(doc_path.read_text(encoding="utf-8"))
                for idx, (section, content) in enumerate(sections):
                    chunk = KnowledgeChunk(
                        id=f"{source_id}::chunk-{idx}",
                        source_id=source_id,
                        chunk_index=idx,
                        section=section,
                        content=content,
                        metadata_json={"hazard_type": source.hazard_type, "region": source.region},
                    )
                    db.add(chunk)
                    ingested += 1

    db.commit()
    return ingested


def search_guidance(
    db: Session,
    query: str,
    hazard_type: str | None = None,
    top_k: int = 4,
) -> list[dict[str, Any]]:
    """Retrieve active guidance passages using local TF-IDF cosine similarity."""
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

    doc_tokens = [_tokenize(f"{chunk.section} {chunk.content}") for chunk, _ in rows]
    num_docs = len(doc_tokens)
    df: Counter[str] = Counter()
    for tokens in doc_tokens:
        df.update(set(tokens))

    q_tf = Counter(q_tokens)
    scored: list[tuple[float, KnowledgeChunk, KnowledgeSource]] = []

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

        score = dot / (math.sqrt(q_norm) * math.sqrt(d_norm)) if (q_norm > 0 and d_norm > 0) else 0.0
        if score > 0.0:
            scored.append((score, chunk, source))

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
        }
        for score, chunk, source in scored[:top_k]
    ]

