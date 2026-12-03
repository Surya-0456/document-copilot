from app.config import get_settings

_local_model = None

# bge-small-en-v1.5 was trained to prepend this instruction to queries
# (not to the documents being searched). Skipping it measurably hurts
# retrieval quality with BGE models specifically — irrelevant for OpenAI's
# embedding models, which take queries and documents identically.
BGE_QUERY_PREFIX = "Represent this sentence for searching relevant passages: "


def _get_local_model(model_name: str):
    global _local_model
    if _local_model is None:
        from sentence_transformers import SentenceTransformer

        _local_model = SentenceTransformer(model_name)
    return _local_model


def embed_query(query: str) -> list[float]:
    """Embeds a single search query using the configured backend.

    Mirrors ingest/run.py's backend dispatch, but query-shaped: one string
    in, one vector out, with the BGE query prefix applied when relevant.
    """
    settings = get_settings()

    if settings.embedding_backend == "local":
        model = _get_local_model(settings.local_embedding_model)
        prefixed = BGE_QUERY_PREFIX + query
        return model.encode(prefixed, normalize_embeddings=True).tolist()

    from openai import OpenAI

    client = OpenAI(api_key=settings.openai_api_key)
    response = client.embeddings.create(
        model=settings.openai_embedding_model, input=[query]
    )
    return response.data[0].embedding

def embed_documents(texts: list[str]) -> list[list[float]]:
    """Embeds a batch of document chunks for storage (not a search query --
    no BGE query prefix here, matching how ingest/run.py's original
    embed_texts_local behaves for the document side, only queries get the
    prefix). Self-contained rather than importing from ingest/run.py,
    since that script is a candidate for retirement per the changeover
    plan -- the new pipeline shouldn't depend on legacy code that might
    not exist later."""
    settings = get_settings()

    if settings.embedding_backend == "local":
        model = _get_local_model(settings.local_embedding_model)
        embeddings = model.encode(
            texts, batch_size=32, normalize_embeddings=True, show_progress_bar=False
        )
        return embeddings.tolist()

    from openai import OpenAI

    client = OpenAI(api_key=settings.openai_api_key)
    embeddings: list[list[float]] = []
    for i in range(0, len(texts), 100):
        batch = texts[i : i + 100]
        response = client.embeddings.create(model=settings.openai_embedding_model, input=batch)
        embeddings.extend(item.embedding for item in response.data)
    return embeddings