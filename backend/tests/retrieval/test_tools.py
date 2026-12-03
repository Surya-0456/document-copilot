from app.database.models.document_chunk import DocumentChunk
from app.retrieval import tools

COLLECTIONS = [1, 2]
USER = "11111111-1111-1111-1111-111111111111"


def _chunk(chunk_id: int, document_id: int, content: str) -> DocumentChunk:
    return DocumentChunk(id=chunk_id, document_id=document_id, content=content, chunk_metadata={})


class TestSearchFilings:
    def test_delegates_to_retrieve_with_scope(self, monkeypatch):
        received = {}

        def fake_retrieve(db, query, collection_ids, user_id, top_k=8):
            received.update(query=query, collection_ids=collection_ids, user_id=user_id, top_k=top_k)
            return [_chunk(1, 1, "result")]

        monkeypatch.setattr(tools, "retrieve", fake_retrieve)

        results = tools.search_filings(object(), "Services revenue mix", COLLECTIONS, USER, top_k=3)

        assert received == {
            "query": "Services revenue mix",
            "collection_ids": COLLECTIONS,
            "user_id": USER,
            "top_k": 3,
        }
        assert len(results) == 1


class TestReadChunk:
    def test_returns_none_when_chunk_out_of_scope(self, monkeypatch):
        monkeypatch.setattr(tools, "_chunk_is_in_scope", lambda *a: None)
        assert tools.read_chunk(object(), 999, COLLECTIONS, USER) is None

    def test_returns_chunk_and_checks_scope_with_callers_ids(self, monkeypatch):
        expected = _chunk(5, 1, "some content")
        received = {}

        def fake_scope(db, chunk_id, collection_ids, user_id):
            received.update(chunk_id=chunk_id, collection_ids=collection_ids, user_id=user_id)
            return expected

        monkeypatch.setattr(tools, "_chunk_is_in_scope", fake_scope)

        assert tools.read_chunk(object(), 5, COLLECTIONS, USER) is expected
        assert received == {"chunk_id": 5, "collection_ids": COLLECTIONS, "user_id": USER}


class TestReadSurroundingChunks:
    def test_returns_empty_list_when_chunk_out_of_scope(self, monkeypatch):
        monkeypatch.setattr(tools, "_chunk_is_in_scope", lambda *a: None)
        monkeypatch.setattr(
            tools, "with_neighboring_context", lambda *a: (_ for _ in ()).throw(AssertionError("must not run"))
        )
        assert tools.read_surrounding_chunks(object(), 999, COLLECTIONS, USER) == []

    def test_delegates_to_with_neighboring_context(self, monkeypatch):
        target = _chunk(5, 1, "target")
        neighbors = [_chunk(4, 1, "before"), _chunk(6, 1, "after")]

        monkeypatch.setattr(tools, "_chunk_is_in_scope", lambda *a: target)
        monkeypatch.setattr(tools, "with_neighboring_context", lambda db, chunks: {5: neighbors})

        assert tools.read_surrounding_chunks(object(), 5, COLLECTIONS, USER) == neighbors
