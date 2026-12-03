"""Cross-tenant isolation: user B must never reach user A's data.

Both layers are tested independently against the real database:

- App layer: the retrieval code's own WHERE clauses, run on a postgres
  connection (RLS bypassed), so only the query scoping protects A's data.
- RLS layer: raw SQL with no ownership filters, run as the `authenticated`
  role with B's claims, so only Postgres policies protect A's data.

Everything happens inside one transaction that is rolled back, so the test
leaves no rows behind. Each RLS check runs in a savepoint so the role
switch and any rejected write are undone before the next check.
"""
import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from app.database.session import _ASSUME_USER_SQL, engine, user_scoped_session
from app.retrieval import tools
from app.retrieval.queries import full_text_search

pytestmark = pytest.mark.integration

# Unlikely to appear in any real document, so full-text hits are only ours.
SECRET_TOKEN = "zqxjvorthwlplanetarium"


def _insert(conn, sql: str, **params) -> int:
    return conn.execute(text(sql + " RETURNING id"), params).scalar_one()


@pytest.fixture
def world():
    """Two users. A owns a collection, document, chunk, chat with a cited
    answer, and a note. B owns only an empty collection and a chat."""
    conn = engine.connect()
    outer = conn.begin()
    a, b = str(uuid.uuid4()), str(uuid.uuid4())
    for uid in (a, b):
        conn.execute(
            text("INSERT INTO profiles (id, email) VALUES (:id, :email)"),
            {"id": uid, "email": f"isolation-{uid}@test.invalid"},
        )

    ids = {"a": a, "b": b}
    ids["a_coll"] = _insert(conn, "INSERT INTO document_collections (user_id, name) VALUES (:u, 'A private')", u=a)
    ids["b_coll"] = _insert(conn, "INSERT INTO document_collections (user_id, name) VALUES (:u, 'B own')", u=b)
    ids["a_doc"] = _insert(
        conn,
        "INSERT INTO source_documents (title, user_id, collection_id, processing_status) "
        "VALUES ('a-secret.pdf', :u, :c, 'ready')",
        u=a, c=ids["a_coll"],
    )
    ids["a_chunk"] = _insert(
        conn,
        "INSERT INTO document_chunks (document_id, content) VALUES (:d, :content)",
        d=ids["a_doc"], content=f"Confidential figures for {SECRET_TOKEN}.",
    )
    ids["a_thread"] = _insert(conn, "INSERT INTO chat_threads (user_id, title) VALUES (:u, 'A chat')", u=a)
    ids["b_thread"] = _insert(conn, "INSERT INTO chat_threads (user_id, title) VALUES (:u, 'B chat')", u=b)
    ids["a_message"] = _insert(
        conn,
        "INSERT INTO chat_messages (thread_id, role, content) VALUES (:t, 'assistant', 'secret answer')",
        t=ids["a_thread"],
    )
    ids["a_citation"] = _insert(
        conn,
        "INSERT INTO message_citations (message_id, chunk_id) VALUES (:m, :c)",
        m=ids["a_message"], c=ids["a_chunk"],
    )
    ids["a_note"] = _insert(conn, "INSERT INTO user_notes (user_id, content) VALUES (:u, 'A note')", u=a)

    yield conn, ids

    outer.rollback()
    conn.close()


def _as_user(conn, user_id: str):
    savepoint = conn.begin_nested()
    conn.execute(_ASSUME_USER_SQL, {"claims": f'{{"sub": "{user_id}", "role": "authenticated"}}'})
    return savepoint


def _count(conn, table: str, row_id: int) -> int:
    return conn.execute(text(f"SELECT count(*) FROM {table} WHERE id = :id"), {"id": row_id}).scalar_one()


A_ROWS = [
    ("document_collections", "a_coll"),
    ("source_documents", "a_doc"),
    ("document_chunks", "a_chunk"),
    ("chat_threads", "a_thread"),
    ("chat_messages", "a_message"),
    ("message_citations", "a_citation"),
    ("user_notes", "a_note"),
]


class TestAppLayerScoping:
    def test_owner_can_read_own_chunk(self, world):
        conn, ids = world
        db = Session(bind=conn)
        assert tools.read_chunk(db, ids["a_chunk"], [ids["a_coll"]], ids["a"]) is not None

    def test_other_user_cannot_read_chunk_even_naming_owners_collection(self, world):
        conn, ids = world
        db = Session(bind=conn)
        assert tools.read_chunk(db, ids["a_chunk"], [ids["a_coll"]], ids["b"]) is None
        assert tools.read_chunk(db, ids["a_chunk"], [ids["b_coll"]], ids["b"]) is None
        assert tools.read_surrounding_chunks(db, ids["a_chunk"], [ids["a_coll"]], ids["b"]) == []

    def test_search_never_returns_other_users_chunks(self, world):
        conn, ids = world
        db = Session(bind=conn)
        owner_hits = full_text_search(db, SECRET_TOKEN, [ids["a_coll"]], ids["a"])
        assert [c.id for c in owner_hits] == [ids["a_chunk"]]
        assert full_text_search(db, SECRET_TOKEN, [ids["a_coll"]], ids["b"]) == []
        assert full_text_search(db, SECRET_TOKEN, [ids["a_coll"], ids["b_coll"]], ids["b"]) == []


class TestRowLevelSecurity:
    def test_owner_sees_own_rows(self, world):
        conn, ids = world
        sp = _as_user(conn, ids["a"])
        for table, key in A_ROWS:
            assert _count(conn, table, ids[key]) == 1, table
        sp.rollback()

    @pytest.mark.parametrize("table,key", A_ROWS)
    def test_other_user_cannot_select(self, world, table, key):
        conn, ids = world
        sp = _as_user(conn, ids["b"])
        assert _count(conn, table, ids[key]) == 0
        sp.rollback()

    @pytest.mark.parametrize("table,key", A_ROWS)
    def test_other_user_cannot_delete(self, world, table, key):
        conn, ids = world
        sp = _as_user(conn, ids["b"])
        result = conn.execute(text(f"DELETE FROM {table} WHERE id = :id"), {"id": ids[key]})
        assert result.rowcount == 0
        sp.rollback()

    def test_other_user_cannot_rename_collection(self, world):
        conn, ids = world
        sp = _as_user(conn, ids["b"])
        result = conn.execute(
            text("UPDATE document_collections SET name = 'pwned' WHERE id = :id"), {"id": ids["a_coll"]}
        )
        assert result.rowcount == 0
        sp.rollback()

    def test_other_user_cannot_link_owners_collection_to_own_chat(self, world):
        conn, ids = world
        sp = _as_user(conn, ids["b"])
        with pytest.raises(DBAPIError, match="row-level security"):
            conn.execute(
                text("INSERT INTO chat_thread_collections (thread_id, collection_id) VALUES (:t, :c)"),
                {"t": ids["b_thread"], "c": ids["a_coll"]},
            )
        sp.rollback()

    def test_other_user_cannot_insert_rows_owned_by_someone_else(self, world):
        conn, ids = world
        sp = _as_user(conn, ids["b"])
        with pytest.raises(DBAPIError, match="row-level security"):
            conn.execute(
                text("INSERT INTO source_documents (title, user_id, collection_id) VALUES ('x', :u, :c)"),
                {"u": ids["a"], "c": ids["a_coll"]},
            )
        sp.rollback()


def test_request_sessions_run_as_authenticated_user():
    """The session the API actually hands to routes is RLS-bound to the caller."""
    user_id = str(uuid.uuid4())
    db = user_scoped_session(user_id)
    try:
        role, uid = db.execute(text("SELECT current_user, auth.uid()")).one()
        assert role == "authenticated"
        assert str(uid) == user_id
        db.commit()
        # Re-applied after a commit, since routes commit mid-request.
        role, uid = db.execute(text("SELECT current_user, auth.uid()")).one()
        assert role == "authenticated"
        assert str(uid) == user_id
    finally:
        db.close()
