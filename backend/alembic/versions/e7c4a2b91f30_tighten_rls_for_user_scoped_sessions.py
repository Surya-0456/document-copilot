"""tighten RLS for user-scoped sessions

The backend now runs request queries as the `authenticated` role (see
database/session.py:user_scoped_session), so RLS must be both strict and
complete:

- Drop the initial schema's shared-corpus `using (true)` read policies on
  source_documents and document_chunks. Permissive policies are OR'd, so
  while they existed the per-user select policies had no effect.
- Add the DELETE policies the delete endpoints need (chunks, messages,
  citations), which previously only worked because postgres bypasses RLS.
- Require the linked collection to belong to the user, not just the thread,
  when inserting into chat_thread_collections.
- Give user_notes owner-only policies (RLS was enabled with none).

Revision ID: e7c4a2b91f30
Revises: 5eefcfb6edbb
Create Date: 2026-12-03 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op


revision: str = "e7c4a2b91f30"
down_revision: Union[str, Sequence[str], None] = "5eefcfb6edbb"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        """
        DROP POLICY IF EXISTS "authenticated read source documents" ON source_documents;
        DROP POLICY IF EXISTS "authenticated read document chunks" ON document_chunks;

        DROP POLICY IF EXISTS document_chunks_delete_own ON document_chunks;
        CREATE POLICY document_chunks_delete_own ON document_chunks
            FOR DELETE USING (
                EXISTS (
                    SELECT 1 FROM source_documents sd
                    WHERE sd.id = document_chunks.document_id
                    AND sd.user_id = auth.uid()
                )
            );

        DROP POLICY IF EXISTS chat_messages_delete_own ON chat_messages;
        CREATE POLICY chat_messages_delete_own ON chat_messages
            FOR DELETE USING (
                EXISTS (
                    SELECT 1 FROM chat_threads ct
                    WHERE ct.id = chat_messages.thread_id
                    AND ct.user_id = auth.uid()
                )
            );

        DROP POLICY IF EXISTS message_citations_delete_own ON message_citations;
        CREATE POLICY message_citations_delete_own ON message_citations
            FOR DELETE USING (
                EXISTS (
                    SELECT 1 FROM chat_messages cm
                    JOIN chat_threads ct ON ct.id = cm.thread_id
                    WHERE cm.id = message_citations.message_id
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
                AND EXISTS (
                    SELECT 1 FROM document_collections dc
                    WHERE dc.id = chat_thread_collections.collection_id
                    AND dc.user_id = auth.uid()
                )
            );

        ALTER TABLE user_notes ENABLE ROW LEVEL SECURITY;

        DROP POLICY IF EXISTS user_notes_select_own ON user_notes;
        CREATE POLICY user_notes_select_own ON user_notes
            FOR SELECT USING (user_id = auth.uid());

        DROP POLICY IF EXISTS user_notes_insert_own ON user_notes;
        CREATE POLICY user_notes_insert_own ON user_notes
            FOR INSERT WITH CHECK (user_id = auth.uid());

        DROP POLICY IF EXISTS user_notes_update_own ON user_notes;
        CREATE POLICY user_notes_update_own ON user_notes
            FOR UPDATE USING (user_id = auth.uid()) WITH CHECK (user_id = auth.uid());

        DROP POLICY IF EXISTS user_notes_delete_own ON user_notes;
        CREATE POLICY user_notes_delete_own ON user_notes
            FOR DELETE USING (user_id = auth.uid());
        """
    )


def downgrade() -> None:
    op.execute(
        """
        DROP POLICY IF EXISTS user_notes_delete_own ON user_notes;
        DROP POLICY IF EXISTS user_notes_update_own ON user_notes;
        DROP POLICY IF EXISTS user_notes_insert_own ON user_notes;
        DROP POLICY IF EXISTS user_notes_select_own ON user_notes;

        DROP POLICY IF EXISTS chat_thread_collections_insert_own ON chat_thread_collections;
        CREATE POLICY chat_thread_collections_insert_own ON chat_thread_collections
            FOR INSERT WITH CHECK (
                EXISTS (
                    SELECT 1 FROM chat_threads ct
                    WHERE ct.id = chat_thread_collections.thread_id
                    AND ct.user_id = auth.uid()
                )
            );

        DROP POLICY IF EXISTS message_citations_delete_own ON message_citations;
        DROP POLICY IF EXISTS chat_messages_delete_own ON chat_messages;
        DROP POLICY IF EXISTS document_chunks_delete_own ON document_chunks;

        CREATE POLICY "authenticated read source documents" ON source_documents
            FOR SELECT TO authenticated USING (true);
        CREATE POLICY "authenticated read document chunks" ON document_chunks
            FOR SELECT TO authenticated USING (true);
        """
    )
