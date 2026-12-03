from functools import lru_cache

from supabase import Client, create_client

from app.config import get_settings


@lru_cache
def get_anon_client() -> Client:
    """Singleton client authenticated with the anon key.

    Used for auth operations only (verifying a user's JWT via
    `client.auth.get_user(token)`). Does not bypass RLS.
    """
    settings = get_settings()
    return create_client(str(settings.supabase_url), settings.supabase_anon_key)


@lru_cache
def get_service_role_client() -> Client:
    """Singleton client authenticated with the service_role key.

    Bypasses Row Level Security entirely — use only for trusted,
    backend-internal operations (e.g. ingestion writes to
    source_documents/document_chunks), never for user-facing requests.
    """
    settings = get_settings()
    return create_client(
        str(settings.supabase_url), settings.supabase_service_role_key
    )

def get_user_scoped_client(access_token: str) -> Client:
    """Client authenticated as a specific end user via their own JWT.

    Unlike get_anon_client (auth checks only) and get_service_role_client
    (bypasses RLS entirely), this client's Storage requests are subject to
    RLS as that actual user — so the user-documents bucket policies
    (user_id-prefixed paths) are enforced by Supabase itself, not just
    trusted from route code. Built fresh per-request, not cached/lru_cache'd,
    since it's tied to one user's short-lived token.

    Must import SyncClientOptions specifically (not the plain ClientOptions
    also exposed from the same module) — supabase-py's sync Client internally
    expects SyncClientOptions, which carries a `storage` field the plain
    ClientOptions class doesn't have. Confirmed via a real AttributeError
    on 'ClientOptions' object has no attribute 'storage' using the wrong class.
    """
    from supabase.lib.client_options import SyncClientOptions

    settings = get_settings()
    options = SyncClientOptions(headers={"Authorization": f"Bearer {access_token}"})
    return create_client(str(settings.supabase_url), settings.supabase_anon_key, options=options)