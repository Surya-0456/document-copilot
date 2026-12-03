from typing import Optional

import structlog
from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel
from sqlalchemy.orm import Session
from supabase_auth.types import User

from app.auth.dependencies import get_current_user
from app.database.session import get_db
from app.database.supabase import get_user_scoped_client
from app.database.models.document_collection import DocumentCollection
from app.database.models.source_document import SourceDocument
from app.database.models.document_chunk import DocumentChunk

logger = structlog.get_logger()

router = APIRouter(prefix="/collections", tags=["collections"])

bearer_scheme = HTTPBearer(auto_error=False)


class CreateCollectionRequest(BaseModel):
    name: Optional[str] = None


class RenameCollectionRequest(BaseModel):
    name: str


@router.post("")
def create_collection(
    body: CreateCollectionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    collection = DocumentCollection(
        user_id=current_user.id,
        name=body.name,
        name_is_user_set=body.name is not None,
    )
    db.add(collection)
    db.commit()
    db.refresh(collection)

    logger.info("collection_created", user_id=str(current_user.id), collection_id=collection.id)

    return {
        "id": collection.id,
        "name": collection.name,
        "name_is_user_set": collection.name_is_user_set,
    }


@router.get("")
def list_collections(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    collections = (
        db.query(DocumentCollection)
        .filter(DocumentCollection.user_id == current_user.id)
        .order_by(DocumentCollection.created_at.desc())
        .all()
    )
    return [
        {"id": c.id, "name": c.name, "name_is_user_set": c.name_is_user_set}
        for c in collections
    ]


@router.get("/{collection_id}")
def get_collection(
    collection_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    collection = (
        db.query(DocumentCollection)
        .filter(DocumentCollection.id == collection_id, DocumentCollection.user_id == current_user.id)
        .first()
    )
    if collection is None:
        raise HTTPException(status_code=404, detail="Collection not found.")

    return {"id": collection.id, "name": collection.name, "name_is_user_set": collection.name_is_user_set}


@router.patch("/{collection_id}")
def rename_collection(
    collection_id: int,
    body: RenameCollectionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    collection = (
        db.query(DocumentCollection)
        .filter(DocumentCollection.id == collection_id, DocumentCollection.user_id == current_user.id)
        .first()
    )
    if collection is None:
        raise HTTPException(status_code=404, detail="Collection not found.")

    collection.name = body.name
    collection.name_is_user_set = True
    db.commit()
    db.refresh(collection)

    logger.info("collection_renamed", user_id=str(current_user.id), collection_id=collection.id)

    return {"id": collection.id, "name": collection.name, "name_is_user_set": collection.name_is_user_set}


@router.delete("/{collection_id}", status_code=204)
def delete_collection(
    collection_id: int,
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    collection = (
        db.query(DocumentCollection)
        .filter(DocumentCollection.id == collection_id, DocumentCollection.user_id == current_user.id)
        .first()
    )
    if collection is None:
        raise HTTPException(status_code=404, detail="Collection not found.")

    documents = db.query(SourceDocument).filter(SourceDocument.collection_id == collection_id).all()

    # Explicit cascading delete order (chunks -> storage files -> document
    # rows -> collection row), not relying on unverified DB cascade config
    # -- document_chunks.document_id has no ON DELETE clause, so Postgres
    # would otherwise block deleting a source_document that still has
    # chunks referencing it.
    user_client = get_user_scoped_client(credentials.credentials)
    for doc in documents:
        db.query(DocumentChunk).filter(DocumentChunk.document_id == doc.id).delete(synchronize_session=False)
        try:
            user_client.storage.from_("user-documents").remove([doc.storage_path])
        except Exception as e:
            logger.error("storage_delete_failed", document_id=doc.id, error=str(e))
        db.delete(doc)

    # chat_thread_collections rows for this collection are cleaned up
    # automatically by their own ON DELETE CASCADE FK -- any chats that
    # referenced this collection survive, just lose the link to it.
    db.delete(collection)
    db.commit()

    logger.info(
        "collection_deleted",
        user_id=str(current_user.id),
        collection_id=collection_id,
        document_count=len(documents),
    )