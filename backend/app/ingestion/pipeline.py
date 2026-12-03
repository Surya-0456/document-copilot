"""The actual uploaded -> parsing -> chunking -> embedding -> ready
pipeline, run as a FastAPI BackgroundTask after upload responds to the
user. Uses its own fresh DB session, not the request-scoped one -- a
background task outlives the request, and the request-scoped session may
already be closed by the time this runs (same reasoning as chat
streaming's own session in orchestrator.py).
"""

import structlog

from app.database.session import SessionLocal
from app.database.supabase import get_service_role_client
from app.database.models.source_document import SourceDocument, ProcessingStatus
from app.database.models.document_chunk import DocumentChunk
from app.database.models.document_collection import DocumentCollection
from app.ingestion.parsers import parse_file, UnsupportedFileType
from app.ingestion.chunker import chunk_pages
from app.ingestion.naming import suggest_collection_name
from app.retrieval.embedding import embed_documents

log = structlog.get_logger()

TERMINAL_STATUSES = {ProcessingStatus.ready, ProcessingStatus.failed}


def process_document(document_id: int) -> None:
    db = SessionLocal()
    try:
        doc = db.query(SourceDocument).filter(SourceDocument.id == document_id).first()
        if doc is None:
            log.error("process_document_not_found", document_id=document_id)
            return

        collection_id = doc.collection_id  # captured early, used at the end regardless of outcome

        try:
            doc.processing_status = ProcessingStatus.parsing
            db.commit()

            service_client = get_service_role_client()
            file_bytes = service_client.storage.from_("user-documents").download(doc.storage_path)

            content_type = (doc.doc_metadata or {}).get("file_type")
            pages = parse_file(content_type, file_bytes)

            doc.processing_status = ProcessingStatus.chunking
            db.commit()

            chunks = chunk_pages(pages)
            if not chunks:
                doc.processing_status = ProcessingStatus.failed
                doc.processing_error = "No extractable text found in file."
                db.commit()
                log.warning("process_document_empty", document_id=document_id)
            else:
                doc.processing_status = ProcessingStatus.embedding
                db.commit()

                texts = [c.content for c in chunks]
                embeddings = embed_documents(texts)

                for chunk, embedding in zip(chunks, embeddings, strict=True):
                    db.add(
                        DocumentChunk(
                            document_id=doc.id,
                            content=chunk.content,
                            embedding=embedding,
                            chunk_metadata={
                                "page_start": chunk.page_start,
                                "page_end": chunk.page_end,
                            },
                        )
                    )

                doc.processing_status = ProcessingStatus.ready
                db.commit()
                log.info("process_document_ready", document_id=document_id, chunk_count=len(chunks))

        except UnsupportedFileType as e:
            doc.processing_status = ProcessingStatus.failed
            doc.processing_error = str(e)
            db.commit()
            log.error("process_document_unsupported_type", document_id=document_id, error=str(e))

        except Exception as e:
            db.rollback()
            doc = db.query(SourceDocument).filter(SourceDocument.id == document_id).first()
            if doc is not None:
                doc.processing_status = ProcessingStatus.failed
                doc.processing_error = "Processing failed unexpectedly."
                db.commit()
            log.exception("process_document_failed", document_id=document_id, error=str(e))

        # Regardless of whether THIS document succeeded or failed, check if
        # the whole collection just became fully done -- naming only fires
        # once every file in it has reached a terminal state. Isolated in
        # its own try/except so a naming failure can never affect this
        # document's own (already-committed) status.
        if collection_id is not None:
            try:
                _maybe_name_collection(db, collection_id)
            except Exception as e:
                log.exception("collection_naming_failed", collection_id=collection_id, error=str(e))

    finally:
        db.close()


def _maybe_name_collection(db, collection_id: int) -> None:
    collection = db.query(DocumentCollection).filter(DocumentCollection.id == collection_id).first()
    if collection is None or collection.name_is_user_set:
        return  # user's chosen name is locked -- system never overwrites it

    docs = db.query(SourceDocument).filter(SourceDocument.collection_id == collection_id).all()
    if not docs or not all(d.processing_status in TERMINAL_STATUSES for d in docs):
        return  # something in the batch is still processing

    ready_docs = [d for d in docs if d.processing_status == ProcessingStatus.ready]
    if not ready_docs:
        return  # every file in the batch failed -- nothing to name from

    excerpts = []
    for d in ready_docs:
        first_chunk = (
            db.query(DocumentChunk)
            .filter(DocumentChunk.document_id == d.id)
            .order_by(DocumentChunk.id)
            .first()
        )
        if first_chunk:
            excerpts.append(f"{d.title}: {first_chunk.content[:500]}")

    if not excerpts:
        return

    suggested_name = suggest_collection_name(excerpts)
    collection.name = suggested_name
    db.commit()
    log.info("collection_named", collection_id=collection_id, name=suggested_name)