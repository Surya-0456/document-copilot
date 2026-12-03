"""add rls to chat thread collections

Revision ID: 5eefcfb6edbb
Revises: defd996cb515
Create Date: 2026-08-02 21:12:29.793731

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '5eefcfb6edbb'
down_revision: Union[str, Sequence[str], None] = 'defd996cb515'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


"""add rls to chat thread collections

Revision ID: 5eefcfb6edbb
Revises: defd996cb515
Create Date: 2026-08-02 21:12:29.793731

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '5eefcfb6edbb'
down_revision: Union[str, Sequence[str], None] = 'defd996cb515'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.execute(
        """
        ALTER TABLE chat_thread_collections ENABLE ROW LEVEL SECURITY;

        DROP POLICY IF EXISTS chat_thread_collections_select_own ON chat_thread_collections;
        CREATE POLICY chat_thread_collections_select_own ON chat_thread_collections
            FOR SELECT USING (
                EXISTS (
                    SELECT 1 FROM chat_threads ct
                    WHERE ct.id = chat_thread_collections.thread_id
                    AND ct.user_id = auth.uid()
                )
            );

        DROP POLICY IF EXISTS chat_thread_collections_insert_own ON chat_thread_collections;
        CREATE POLICY chat_thread_collections_insert_own ON chat_thread_collections
            FOR INSERT WITH CHECK (
                EXISTS (
                    SELECT 1 FROM chat_threads ct
                    WHERE ct.id = chat_thread_collections.thread_id
                    AND ct.user_id = auth.uid()
                )
            );

        DROP POLICY IF EXISTS chat_thread_collections_delete_own ON chat_thread_collections;
        CREATE POLICY chat_thread_collections_delete_own ON chat_thread_collections
            FOR DELETE USING (
                EXISTS (
                    SELECT 1 FROM chat_threads ct
                    WHERE ct.id = chat_thread_collections.thread_id
                    AND ct.user_id = auth.uid()
                )
            );
        """
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.execute("DROP POLICY IF EXISTS chat_thread_collections_delete_own ON chat_thread_collections;")
    op.execute("DROP POLICY IF EXISTS chat_thread_collections_insert_own ON chat_thread_collections;")
    op.execute("DROP POLICY IF EXISTS chat_thread_collections_select_own ON chat_thread_collections;")
    op.execute("ALTER TABLE chat_thread_collections DISABLE ROW LEVEL SECURITY;")
