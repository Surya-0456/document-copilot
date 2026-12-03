from pathlib import Path

from pydantic_ai import Agent, RunContext

from app.assistant.deps import AgentDeps
from app.assistant.output import GroundedAnswer
from app.config import get_settings
from app.retrieval.tools import read_chunk, read_surrounding_chunks, search_filings

INSTRUCTIONS = (Path(__file__).parent / "instructions.md").read_text(encoding="utf-8")


def _build_model():
    settings = get_settings()
    if settings.llm_backend == "gemini":
        from pydantic_ai.models.google import GoogleModel
        from pydantic_ai.providers.google import GoogleProvider

        provider = GoogleProvider(api_key=settings.gemini_api_key)
        return GoogleModel(settings.gemini_model, provider=provider)

    from pydantic_ai.models.openai import OpenAIModel

    return OpenAIModel(settings.openai_llm_model, api_key=settings.openai_api_key)


agent = Agent(
    _build_model(),
    deps_type=AgentDeps,
    output_type=GroundedAnswer,
    instructions=INSTRUCTIONS,
)


def _chunk_to_dict(chunk) -> dict:
    """Shapes a DocumentChunk into what the LLM needs to reason about and
    cite it. ticker/company/filing_type/item fields (SEC-era) are gone --
    doc_metadata/chunk_metadata for user uploads only ever carry
    original_filename/file_type/page_start/page_end, so this now reflects
    what actually exists rather than always-empty legacy fields.
    """
    metadata = chunk.chunk_metadata or {}
    return {
        "chunk_id": chunk.id,
        "content": chunk.content,
        "page_start": metadata.get("page_start"),
        "page_end": metadata.get("page_end"),
    }


@agent.tool
def search_filings_tool(ctx: RunContext[AgentDeps], query: str, top_k: int = 8) -> list[dict]:
    """Hybrid search over the documents in this chat's linked collection(s).
    Scope (which collections, which user) comes entirely from server-side
    context (ctx.deps), never from a model-supplied parameter."""
    chunks = search_filings(ctx.deps.db, query, ctx.deps.collection_ids, ctx.deps.user_id, top_k=top_k)
    result = []
    for chunk in chunks:
        ctx.deps.retrieved_chunk_ids.add(chunk.id)
        result.append(_chunk_to_dict(chunk))
    return result


@agent.tool
def read_chunk_tool(ctx: RunContext[AgentDeps], chunk_id: int) -> dict | None:
    """Fetch one chunk's full content by id -- only if it's in scope for
    this chat/user."""
    chunk = read_chunk(ctx.deps.db, chunk_id, ctx.deps.collection_ids, ctx.deps.user_id)
    if chunk is None:
        return None
    ctx.deps.retrieved_chunk_ids.add(chunk.id)
    return _chunk_to_dict(chunk)


@agent.tool
def read_surrounding_chunks_tool(ctx: RunContext[AgentDeps], chunk_id: int) -> list[dict]:
    """Fetch chunks immediately before/after a given chunk, scoped the same
    way as read_chunk_tool."""
    chunks = read_surrounding_chunks(ctx.deps.db, chunk_id, ctx.deps.collection_ids, ctx.deps.user_id)
    return [_chunk_to_dict(chunk) for chunk in chunks]