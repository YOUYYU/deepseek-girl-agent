"""Add independent user conversations.

Revision ID: 20260727_0002
Revises: 20260724_0001
Create Date: 2026-07-27 00:00:00
"""

import uuid
from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "20260727_0002"
down_revision: str | None = "20260724_0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "conversations",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("title", sa.String(length=80), server_default="新对话", nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_conversations_user_id", "conversations", ["user_id"])
    op.create_index("ix_conversations_user_updated", "conversations", ["user_id", "updated_at"])

    op.add_column(
        "chat_requests",
        sa.Column("conversation_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.add_column(
        "chat_messages",
        sa.Column("conversation_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.add_column(
        "conversation_states",
        sa.Column("conversation_id", postgresql.UUID(as_uuid=True), nullable=True),
    )

    connection = op.get_bind()
    user_ids = connection.execute(sa.text("SELECT id FROM users")).scalars().all()
    for user_id in user_ids:
        conversation_id = uuid.uuid4()
        connection.execute(
            sa.text(
                """
                INSERT INTO conversations (id, user_id, title)
                VALUES (:id, :user_id, :title)
                """
            ),
            {"id": conversation_id, "user_id": user_id, "title": "新对话"},
        )
        connection.execute(
            sa.text(
                "UPDATE chat_requests SET conversation_id = :conversation_id "
                "WHERE user_id = :user_id"
            ),
            {"conversation_id": conversation_id, "user_id": user_id},
        )
        connection.execute(
            sa.text(
                "UPDATE chat_messages SET conversation_id = :conversation_id "
                "WHERE user_id = :user_id"
            ),
            {"conversation_id": conversation_id, "user_id": user_id},
        )
        connection.execute(
            sa.text(
                "UPDATE conversation_states SET conversation_id = :conversation_id "
                "WHERE user_id = :user_id"
            ),
            {"conversation_id": conversation_id, "user_id": user_id},
        )

    op.alter_column("chat_requests", "conversation_id", nullable=False)
    op.create_foreign_key(
        "fk_chat_requests_conversation_id",
        "chat_requests",
        "conversations",
        ["conversation_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_index("ix_chat_requests_conversation_id", "chat_requests", ["conversation_id"])

    op.drop_constraint("uq_chat_messages_user_sequence", "chat_messages", type_="unique")
    op.drop_index("ix_chat_messages_user_status_sequence", table_name="chat_messages")
    op.alter_column("chat_messages", "conversation_id", nullable=False)
    op.create_foreign_key(
        "fk_chat_messages_conversation_id",
        "chat_messages",
        "conversations",
        ["conversation_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_index("ix_chat_messages_conversation_id", "chat_messages", ["conversation_id"])
    op.create_unique_constraint(
        "uq_chat_messages_conversation_sequence",
        "chat_messages",
        ["conversation_id", "sequence"],
    )
    op.create_index(
        "ix_chat_messages_conversation_status_sequence",
        "chat_messages",
        ["conversation_id", "status", "sequence"],
    )

    op.drop_constraint("conversation_states_pkey", "conversation_states", type_="primary")
    op.alter_column("conversation_states", "conversation_id", nullable=False)
    op.create_foreign_key(
        "fk_conversation_states_conversation_id",
        "conversation_states",
        "conversations",
        ["conversation_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_primary_key("conversation_states_pkey", "conversation_states", ["conversation_id"])
    op.create_index("ix_conversation_states_user_id", "conversation_states", ["user_id"])


def downgrade() -> None:
    connection = op.get_bind()
    connection.execute(
        sa.text(
            """
            DELETE FROM conversation_states
            WHERE conversation_id IN (
                SELECT conversation_id
                FROM (
                    SELECT conversation_id,
                           row_number() OVER (
                               PARTITION BY user_id ORDER BY updated_at DESC, conversation_id
                           ) AS position
                    FROM conversation_states
                ) ranked
                WHERE position > 1
            )
            """
        )
    )
    op.drop_index("ix_conversation_states_user_id", table_name="conversation_states")
    op.drop_constraint("conversation_states_pkey", "conversation_states", type_="primary")
    op.drop_constraint(
        "fk_conversation_states_conversation_id",
        "conversation_states",
        type_="foreignkey",
    )
    op.drop_column("conversation_states", "conversation_id")
    op.create_primary_key("conversation_states_pkey", "conversation_states", ["user_id"])

    connection.execute(
        sa.text(
            """
            WITH ranked AS (
                SELECT id,
                       row_number() OVER (
                           PARTITION BY user_id ORDER BY created_at, id
                       ) AS new_sequence
                FROM chat_messages
            )
            UPDATE chat_messages
            SET sequence = ranked.new_sequence
            FROM ranked
            WHERE chat_messages.id = ranked.id
            """
        )
    )
    op.drop_index("ix_chat_messages_conversation_status_sequence", table_name="chat_messages")
    op.drop_constraint("uq_chat_messages_conversation_sequence", "chat_messages", type_="unique")
    op.drop_index("ix_chat_messages_conversation_id", table_name="chat_messages")
    op.drop_constraint("fk_chat_messages_conversation_id", "chat_messages", type_="foreignkey")
    op.drop_column("chat_messages", "conversation_id")
    op.create_unique_constraint(
        "uq_chat_messages_user_sequence", "chat_messages", ["user_id", "sequence"]
    )
    op.create_index(
        "ix_chat_messages_user_status_sequence",
        "chat_messages",
        ["user_id", "status", "sequence"],
    )

    op.drop_index("ix_chat_requests_conversation_id", table_name="chat_requests")
    op.drop_constraint("fk_chat_requests_conversation_id", "chat_requests", type_="foreignkey")
    op.drop_column("chat_requests", "conversation_id")

    op.drop_index("ix_conversations_user_updated", table_name="conversations")
    op.drop_index("ix_conversations_user_id", table_name="conversations")
    op.drop_table("conversations")
