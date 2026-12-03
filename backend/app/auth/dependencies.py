from collections.abc import Iterator

from fastapi import Depends, HTTPException, status
from sqlalchemy.orm import Session
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from supabase_auth.errors import AuthApiError
from supabase_auth.types import User

from app.database.session import user_scoped_session
from app.database.supabase import get_anon_client

bearer_scheme = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> User:
    """FastAPI dependency: verifies the request's Bearer token against
    Supabase Auth and returns the authenticated user, or raises 401."""
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing bearer token",
        )

    client = get_anon_client()

    try:
        response = client.auth.get_user(credentials.credentials)
    except AuthApiError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
        )

    if response is None or response.user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
        )

    return response.user


def get_user_db(user: User = Depends(get_current_user)) -> Iterator[Session]:
    """FastAPI dependency: a DB session subject to RLS as the current user.
    Route code still filters by user_id; this is the independent second layer."""
    db = user_scoped_session(user.id)
    try:
        yield db
    finally:
        db.close()