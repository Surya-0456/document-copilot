import uuid

import structlog
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, Form
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session
from supabase_auth.types import User
from fastapi import BackgroundTasks
from app.ingestion.pipeline import process_document
from app.auth.dependencies import get_current_user
from app.database.session import get_db
from app.database.supabase import get_user_scoped_client
from app.database.models.source_document import SourceDocument, ProcessingStatus
from app.database.models.document_collection import DocumentCollection
from app.database.models.document_chunk import DocumentChunk

logger = structlog.get_logger()

router = APIRouter(prefix="/documents", tags=["documents"])

bearer_scheme = HTTPBearer(auto_error=False)

MAX_FILE_SIZE_BYTES = 20 * 1024 * 1024  # 20 MB
ALLOWED_CONTENT_TYPES = {
    "application/pdf",
    "text/plain",
    "text/markdown",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",  # .docx
}
ALLOWED_EXTENSIONS = {".pdf", ".txt", ".md", ".docx"}


def _validate_upload(file: UploadFile, size_bytes: int) -> None:
    ext = "." + file.filename.rsplit(".", 1)[-1].lower() if "." in file.filename else ""
    if ext not in ALLOWED_EXTENSIONS or file.content_type not in ALLOWED_CONTENT_TYPES:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type: {file.filename} ({file.content_type}). "
                   f"Allowed: PDF, TXT, MD, DOCX.",
        )
    if size_bytes > MAX_FILE_SIZE_BYTES:
        raise HTTPException(status_code=400, detail=f"File too large (max {MAX_FILE_SIZE_BYTES} bytes).")
    if size_bytes == 0:
        raise HTTPException(status_code=400, detail="Empty file.")


@router.post("/upload")
def upload_document(
    background_tasks: BackgroundTasks,
    collection_id: int = Form(...),
    file: UploadFile = File(...),
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    contents = file.file.read()
    _validate_upload(file, len(contents))

    collection = (
        db.query(DocumentCollection)
        .filter(DocumentCollection.id == collection_id, DocumentCollection.user_id == current_user.id)
        .first()
    )
    if collection is None:
        raise HTTPException(status_code=404, detail="Collection not found.")

    document_id = uuid.uuid4()
    storage_path = f"{current_user.id}/{document_id}/{file.filename}"

    user_client = get_user_scoped_client(credentials.credentials)
    try:
        user_client.storage.from_("user-documents").upload(
            path=storage_path,
            file=contents,
            file_options={"content-type": file.content_type},
        )
    except Exception as e:
        logger.error("storage_upload_failed", user_id=str(current_user.id), filename=file.filename, error=str(e))
        raise HTTPException(status_code=500, detail="Failed to store file.")

    doc = SourceDocument(
        title=file.filename,
        user_id=current_user.id,
        collection_id=collection_id,
        storage_path=storage_path,
        processing_status=ProcessingStatus.uploaded,
        doc_metadata={
            "original_filename": file.filename,
            "file_type": file.content_type,
        },
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)
    background_tasks.add_task(process_document, doc.id)
    logger.info("document_uploaded", user_id=str(current_user.id), document_id=doc.id)

    return {
        "id": doc.id,
        "filename": file.filename,
        "processing_status": doc.processing_status.value,
    }


@router.get("/{document_id}")
def get_document_status(
    document_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    doc = (
        db.query(SourceDocument)
        .filter(SourceDocument.id == document_id, SourceDocument.user_id == current_user.id)
        .first()
    )
    if doc is None:
        raise HTTPException(status_code=404, detail="Document not found.")

    return {
        "id": doc.id,
        "filename": doc.doc_metadata.get("original_filename") if doc.doc_metadata else None,
        "processing_status": doc.processing_status.value,
        "processing_error": doc.processing_error,
        "collection_id": doc.collection_id,
    }


@router.get("/")
def list_documents(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    docs = (
        db.query(SourceDocument)
        .filter(SourceDocument.user_id == current_user.id)
        .order_by(SourceDocument.created_at.desc())
        .all()
    )
    return [
        {
            "id": d.id,
            "filename": d.doc_metadata.get("original_filename") if d.doc_metadata else None,
            "processing_status": d.processing_status.value,
            "collection_id": d.collection_id,
        }
        for d in docs
    ]


@router.delete("/{document_id}", status_code=204)
def delete_document(
    document_id: int,
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    doc = (
        db.query(SourceDocument)
        .filter(SourceDocument.id == document_id, SourceDocument.user_id == current_user.id)
        .first()
    )
    if doc is None:
        raise HTTPException(status_code=404, detail="Document not found.")

    # Explicit cascading delete order (chunks -> storage file -> row),
    # not relying on unverified DB cascade config -- same philosophy as
    # thread deletion in threads.py.
    db.query(DocumentChunk).filter(DocumentChunk.document_id == doc.id).delete(synchronize_session=False)

    user_client = get_user_scoped_client(credentials.credentials)
    try:
        user_client.storage.from_("user-documents").remove([doc.storage_path])
    except Exception as e:
        # Storage cleanup failing shouldn't block the DB delete -- an
        # orphaned Storage object with no DB row is invisible to the user
        # and harmless, whereas leaving a broken DB row visible is not.
        logger.error("storage_delete_failed", document_id=document_id, error=str(e))

    db.delete(doc)
    db.commit()

    logger.info("document_deleted", user_id=str(current_user.id), document_id=document_id)