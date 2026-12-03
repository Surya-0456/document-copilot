"""add rls to document collections

Revision ID: 8e3a1929324b
Revises: 954f65b53a57
Create Date: 2026-07-31 19:05:38.190031

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '8e3a1929324b'
down_revision: Union[str, Sequence[str], None] = '954f65b53a57'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.execute(
        """
        ALTER TABLE document_collections ENABLE ROW LEVEL SECURITY;

        DROP POLICY IF EXISTS document_collections_select_own ON document_collections;
        CREATE POLICY document_collections_select_own ON document_collections
            FOR SELECT USING (user_id = auth.uid());

        DROP POLICY IF EXISTS document_collections_insert_own ON document_collections;
        CREATE POLICY document_collections_insert_own ON document_collections
            FOR INSERT WITH CHECK (user_id = auth.uid());

        DROP POLICY IF EXISTS document_collections_update_own ON document_collections;
        CREATE POLICY document_collections_update_own ON document_collections
            FOR UPDATE USING (user_id = auth.uid());

        DROP POLICY IF EXISTS document_collections_delete_own ON document_collections;
        CREATE POLICY document_collections_delete_own ON document_collections
            FOR DELETE USING (user_id = auth.uid());
        """
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.execute("DROP POLICY IF EXISTS document_collections_delete_own ON document_collections;")
    op.execute("DROP POLICY IF EXISTS document_collections_update_own ON document_collections;")
    op.execute("DROP POLICY IF EXISTS document_collections_insert_own ON document_collections;")
    op.execute("DROP POLICY IF EXISTS document_collections_select_own ON document_collections;")
    op.execute("ALTER TABLE document_collections DISABLE ROW LEVEL SECURITY;")