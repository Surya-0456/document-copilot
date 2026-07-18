from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user
from app.database.models.chat_message import ChatMessage
from app.database.models.chat_thread import ChatThread
from app.database.models.document_chunk import DocumentChunk
from app.database.models.message_citation import MessageCitation
from app.database.models.source_document import SourceDocument
from app.database.session import get_db

router = APIRouter(prefix="/threads", tags=["threads"])


class ThreadCreate(BaseModel):
    title: str | None = None


class ThreadOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str | None
    created_at: datetime


class CitationOut(BaseModel):
    chunk_id: int
    ticker: str | None
    company: str | None
    item: str | None
    item_title: str | None
    page_start: int | None
    page_end: int | None
    excerpt: str


class MessageOut(BaseModel):
    id: int
    thread_id: int
    role: str
    content: str
    created_at: datetime
    citations: list[CitationOut] = []


EXCERPT_LENGTH = 300


def _citations_for_message(db: Session, message_id: int) -> list[CitationOut]:
    """Joins message_citations -> document_chunks -> source_documents to
    build the display data the frontend needs for citation chips and the
    source passage panel — filing metadata plus a short excerpt, not the
    full chunk content (kept short here; the panel can fetch the full
    chunk separately if a "view full passage" action is added later).
    """
    rows = (
        db.query(MessageCitation, DocumentChunk, SourceDocument)
        .join(DocumentChunk, MessageCitation.chunk_id == DocumentChunk.id)
        .join(SourceDocument, DocumentChunk.document_id == SourceDocument.id)
        .filter(MessageCitation.message_id == message_id)
        .all()
    )

    citations = []
    for _, chunk, document in rows:
        doc_meta = document.doc_metadata or {}
        chunk_meta = chunk.chunk_metadata or {}
        citations.append(
            CitationOut(
                chunk_id=chunk.id,
                ticker=doc_meta.get("ticker"),
                company=doc_meta.get("company"),
                item=chunk_meta.get("item"),
                item_title=chunk_meta.get("item_title"),
                page_start=chunk_meta.get("page_start"),
                page_end=chunk_meta.get("page_end"),
                excerpt=chunk.content[:EXCERPT_LENGTH],
            )
        )
    return citations


@router.post("", response_model=ThreadOut, status_code=status.HTTP_201_CREATED)
def create_thread(
    body: ThreadCreate,
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    thread = ChatThread(user_id=user.id, title=body.title)
    db.add(thread)
    db.commit()
    db.refresh(thread)
    return thread


@router.get("", response_model=list[ThreadOut])
def list_threads(
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return (
        db.query(ChatThread)
        .filter(ChatThread.user_id == user.id)
        .order_by(ChatThread.created_at.desc())
        .all()
    )


@router.get("/{thread_id}/messages", response_model=list[MessageOut])
def get_thread_messages(
    thread_id: int,
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    thread = (
        db.query(ChatThread)
        .filter(ChatThread.id == thread_id, ChatThread.user_id == user.id)
        .first()
    )
    if thread is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Thread not found"
        )

    messages = (
        db.query(ChatMessage)
        .filter(ChatMessage.thread_id == thread_id)
        .order_by(ChatMessage.created_at.asc())
        .all()
    )

    result = []
    for message in messages:
        citations = (
            _citations_for_message(db, message.id) if message.role == "assistant" else []
        )
        result.append(
            MessageOut(
                id=message.id,
                thread_id=message.thread_id,
                role=message.role,
                content=message.content,
                created_at=message.created_at,
                citations=citations,
            )
        )
    return result