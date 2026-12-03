from sqlalchemy.orm import Session

from app.database.models.document_chunk import DocumentChunk
from app.database.models.source_document import SourceDocument
from app.retrieval.retriever import retrieve, with_neighboring_context


def search_filings(
    db: Session, query: str, collection_ids: list[int], user_id: str, top_k: int = 8
) -> list[DocumentChunk]:
    """Bounded retrieval tool: hybrid search, scoped to collection_ids/user_id.
    See retriever.retrieve for the isolation reasoning."""
    return retrieve(db, query, collection_ids, user_id, top_k=top_k)


def _chunk_is_in_scope(db: Session, chunk_id: int, collection_ids: list[int], user_id: str) -> DocumentChunk | None:
    """Verifies a chunk actually belongs to one of the allowed collections
    for this user before returning it -- closes a real gap where the old
    version did a bare db.get() with no ownership check at all, meaning an
    agent could read any chunk_id in the database regardless of who owns
    it or what collection this chat is scoped to.
    """
    return (
        db.query(DocumentChunk)
        .join(SourceDocument, DocumentChunk.document_id == SourceDocument.id)
        .filter(
            DocumentChunk.id == chunk_id,
            SourceDocument.collection_id.in_(collection_ids),
            SourceDocument.user_id == user_id,
        )
        .first()
    )


def read_chunk(db: Session, chunk_id: int, collection_ids: list[int], user_id: str) -> DocumentChunk | None:
    """Bounded tool: fetch one chunk by id, but only if it's actually in
    scope for this chat/user -- see _chunk_is_in_scope."""
    return _chunk_is_in_scope(db, chunk_id, collection_ids, user_id)


def read_surrounding_chunks(
    db: Session, chunk_id: int, collection_ids: list[int], user_id: str
) -> list[DocumentChunk]:
    """Bounded tool: fetch chunks immediately before/after the given chunk,
    but only after verifying the requested chunk itself is in scope."""
    chunk = _chunk_is_in_scope(db, chunk_id, collection_ids, user_id)
    if chunk is None:
        return []
    context = with_neighboring_context(db, [chunk])
    return context[chunk.id]