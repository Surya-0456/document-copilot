"""Auto-names a document collection once every file in it has finished
processing (reached ready or failed). Runs a small, tool-less LLM call —
deliberately NOT the main assistant.agent instance, since that one is
grounded/tool-using and typed for GroundedAnswer, a different job
entirely. This is a separate, narrow-purpose agent reusing the same
backend-selection logic (_build_model) so it stays on whichever LLM
backend (Gemini/OpenAI) the rest of the app is configured to use.
"""

from pydantic import BaseModel
from pydantic_ai import Agent

from app.assistant.agent import _build_model

NAMING_INSTRUCTIONS = (
    "You generate a short, descriptive name (3-6 words) for a set of "
    "uploaded research documents, based on excerpts from them. The name "
    "should describe the general subject/topic the documents are about "
    "(e.g. 'Database Management Systems', 'Q3 Marketing Strategy'), not "
    "restate that they are documents or files. Return only the name."
)


class CollectionNameSuggestion(BaseModel):
    name: str


naming_agent = Agent(
    _build_model(),
    output_type=CollectionNameSuggestion,
    instructions=NAMING_INSTRUCTIONS,
)


def suggest_collection_name(excerpts: list[str]) -> str:
    """excerpts: short text samples, one per ready document (e.g. the
    document's title plus the first few hundred characters of its first
    chunk)."""
    joined = "\n\n---\n\n".join(excerpts)
    result = naming_agent.run_sync(f"Documents:\n\n{joined}")
    return result.output.name