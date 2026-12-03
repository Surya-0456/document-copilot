import re

from sqlalchemy.orm import Session

from app.database.models.document_chunk import DocumentChunk
from app.retrieval.embedding import embed_query
from app.retrieval.fusion import reciprocal_rank_fusion
from app.retrieval.queries import full_text_search, semantic_search

CANDIDATE_POOL_SIZE = 20
NEIGHBOR_WINDOW = 1
DEDUP_PREFIX_LEN = 300


def _content_fingerprint(content: str) -> str:
    normalized = re.sub(r"\s+", " ", content.strip().lower())
    return normalized[:DEDUP_PREFIX_LEN]


def retrieve(
    db: Session, query: str, collection_ids: list[int], user_id: str, top_k: int = 8
) -> list[DocumentChunk]:
    """One retrieval turn: embed -> semantic + full-text search -> RRF fuse
    -> dedupe near-identical content -> top_k.

    collection_ids and user_id are both required and both enforced at the
    query level (see queries._scope_query) -- not optional, not agent-
    supplied. A chat can only ever search collections it's actually linked
    to, for the user who actually owns them.
    """
    query_embedding = embed_query(query)

    semantic_results = semantic_search(db, query_embedding, collection_ids, user_id, limit=CANDIDATE_POOL_SIZE)
    fulltext_results = full_text_search(db, query, collection_ids, user_id, limit=CANDIDATE_POOL_SIZE)

    semantic_ids = [chunk.id for chunk in semantic_results]
    fulltext_ids = [chunk.id for chunk in fulltext_results]
    fused_scores = reciprocal_rank_fusion([semantic_ids, fulltext_ids])

    by_id = {chunk.id: chunk for chunk in semantic_results + fulltext_results}
    ranked_ids = sorted(fused_scores, key=lambda cid: fused_scores[cid], reverse=True)

    deduped: list[DocumentChunk] = []
    seen_fingerprints: set[str] = set()
    for cid in ranked_ids:
        chunk = by_id[cid]
        fingerprint = _content_fingerprint(chunk.content)
        if fingerprint in seen_fingerprints:
            continue
        seen_fingerprints.add(fingerprint)
        deduped.append(chunk)
        if len(deduped) == top_k:
            break

    return deduped


def with_neighboring_context(db: Session, chunks: list[DocumentChunk]) -> dict[int, list[DocumentChunk]]:
    """Unchanged from the original -- neighbor lookup is scoped by
    document_id already, and the chunk itself was only reachable in the
    first place via a scoped retrieve() call, so no additional
    collection/user filter is needed here specifically. (read_surrounding_chunks_tool
    in agent.py still re-verifies ownership before calling this, though --
    see tools.py.)
    """
    context: dict[int, list[DocumentChunk]] = {}
    for chunk in chunks:
        neighbors = (
            db.query(DocumentChunk)
            .filter(
                DocumentChunk.document_id == chunk.document_id,
                DocumentChunk.id.between(
                    chunk.id - NEIGHBOR_WINDOW, chunk.id + NEIGHBOR_WINDOW
                ),
                DocumentChunk.id != chunk.id,
            )
            .order_by(DocumentChunk.id)
            .all()
        )
        context[chunk.id] = neighbors
    return context