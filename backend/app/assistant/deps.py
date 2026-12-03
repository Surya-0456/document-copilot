from dataclasses import dataclass, field

from sqlalchemy.orm import Session


@dataclass
class AgentDeps:
    """Runtime dependencies injected into the agent.

    collection_ids and user_id are the isolation boundary for this chat --
    set once by chat.py from trusted server-side data (the thread's linked
    collections, the authenticated user), never supplied or alterable by
    the model itself. Every retrieval tool call is scoped to these.

    retrieved_chunk_ids accumulates every chunk_id actually returned during
    a single agent run -- grounding/validator.py checks citations against
    this set, unchanged from before.
    """

    db: Session
    collection_ids: list[int]
    user_id: str
    retrieved_chunk_ids: set[int] = field(default_factory=set)