from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database.models.document_chunk import DocumentChunk
from app.database.models.source_document import SourceDocument


def _scope_query(q, collection_ids: list[int], user_id: str):
    """Applies the two-layer isolation filter used by every retrieval
    query: collection_ids scopes which collections this chat is allowed
    to search (the "which topic" boundary), user_id independently
    re-checks ownership (the "never another user's data, even if the
    collection scoping had a bug" backstop) -- same belt-and-suspenders
    reasoning used for Storage's RLS policies.
    """
    return q.join(SourceDocument, DocumentChunk.document_id == SourceDocument.id).filter(
        SourceDocument.collection_id.in_(collection_ids),
        SourceDocument.user_id == user_id,
    )


def semantic_search(
    db: Session, query_embedding: list[float], collection_ids: list[int], user_id: str, limit: int = 20
) -> list[DocumentChunk]:
    q = _scope_query(db.query(DocumentChunk), collection_ids, user_id)
    return (
        q.order_by(DocumentChunk.embedding.cosine_distance(query_embedding))
        .limit(limit)
        .all()
    )


def full_text_search(
    db: Session, query: str, collection_ids: list[int], user_id: str, limit: int = 20
) -> list[DocumentChunk]:
    """Postgres full-text search over search_vector.

    OR-joined query terms rather than plainto_tsquery's implicit AND --
    unchanged reasoning from the original SEC version, still correct here.
    """
    words = query.split()
    or_query = " | ".join(words) if words else query
    ts_query = func.to_tsquery("english", or_query)

    q = _scope_query(db.query(DocumentChunk), collection_ids, user_id).filter(
        DocumentChunk.search_vector.op("@@")(ts_query)
    )
    return q.order_by(func.ts_rank(DocumentChunk.search_vector, ts_query).desc()).limit(limit).all()