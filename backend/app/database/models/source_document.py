import enum

from sqlalchemy import Column, DateTime, Enum, ForeignKey, Index, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.sql import func

from app.database.session import Base


class ProcessingStatus(str, enum.Enum):
    uploaded = "uploaded"
    parsing = "parsing"
    chunking = "chunking"
    embedding = "embedding"
    ready = "ready"
    failed = "failed"


class SourceDocument(Base):
    __tablename__ = "source_documents"
    id = Column(Integer, primary_key=True, index=True)
    title = Column(String, nullable=False)
    source_url = Column(String)
    # Renamed from `metadata` -> collides with SQLAlchemy's reserved
    # Base.metadata attribute and raises InvalidRequestError at import time.
    # jsonb (not json) so it can be GIN-indexed.
    doc_metadata = Column(JSONB)
    created_at = Column(DateTime, server_default=func.now())

    # NEW — Phase 1: per-user document ownership.
    # References profiles.id (not auth.users.id) — matching the pattern
    # already used by ChatThread. profiles is the local table Supabase's
    # auth trigger mirrors from auth.users; SQLAlchemy/Alembic can't see
    # auth.users itself since it's outside Base.metadata.
    user_id = Column(UUID(as_uuid=True), ForeignKey("profiles.id", ondelete="CASCADE"), nullable=True, index=True)
    collection_id = Column(Integer, ForeignKey("document_collections.id", ondelete="CASCADE"), nullable=True, index=True)
    processing_status = Column(Enum(ProcessingStatus, name="processing_status_enum"), nullable=False, server_default="uploaded")
    processing_error = Column(Text, nullable=True)
    storage_path = Column(String, nullable=True)

    __table_args__ = (
        Index(
            "ix_source_documents_doc_metadata_gin",
            "doc_metadata",
            postgresql_using="gin",
        ),
    )