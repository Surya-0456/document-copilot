import json

from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import Session, declarative_base, sessionmaker

from app.config import get_settings

settings = get_settings()

engine = create_engine(settings.database_url)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

_ASSUME_USER_SQL = text(
    "select set_config('role', 'authenticated', true), "
    "set_config('request.jwt.claims', :claims, true)"
)


def user_scoped_session(user_id: str) -> Session:
    """A session whose every transaction runs as Supabase's `authenticated`
    role with this user's id as the JWT `sub`, so Postgres RLS policies
    (auth.uid()) apply to every query on it.

    DATABASE_URL connects as `postgres`, which bypasses RLS. Without this,
    RLS would only guard PostgREST/Storage access and the app's own
    queries would rely solely on their WHERE clauses. The settings are
    transaction-local and re-applied on every begin, so they survive
    mid-request commits and never leak onto a pooled connection.

    Only system work (ingestion, migrations) should use SessionLocal directly.
    """
    db = SessionLocal()
    claims = json.dumps({"sub": str(user_id), "role": "authenticated"})

    @event.listens_for(db, "after_begin")
    def _assume_user(session, transaction, connection):
        connection.execute(_ASSUME_USER_SQL, {"claims": claims})

    return db
