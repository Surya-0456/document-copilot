"""Join table linking one chat thread to one or more document collections.

A chat can research a single collection, or several combined at once (e.g.
"DBMS notes" + "Biology notes" researched together in one conversation) --
this table is what makes that possible without merging the collections
themselves. Each original collection keeps its own name, files, and lock
status; only the chat-level scope is a set rather than a single id.
"""

from sqlalchemy import Column, ForeignKey, Integer

from app.database.session import Base


class ChatThreadCollection(Base):
    __tablename__ = "chat_thread_collections"
    thread_id = Column(Integer, ForeignKey("chat_threads.id", ondelete="CASCADE"), primary_key=True)
    collection_id = Column(Integer, ForeignKey("document_collections.id", ondelete="CASCADE"), primary_key=True)