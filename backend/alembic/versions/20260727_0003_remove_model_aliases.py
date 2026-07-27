"""Replace deprecated DeepSeek model aliases.

Revision ID: 20260727_0003
Revises: 20260727_0002
Create Date: 2026-07-27 02:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "20260727_0003"
down_revision: str | None = "20260727_0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        sa.text(
            """
            UPDATE users
            SET deepseek_model = 'deepseek-v4-flash'
            WHERE deepseek_model IN ('deepseek-chat', 'deepseek-reasoner')
            """
        )
    )


def downgrade() -> None:
    # The two aliases mapped to the same current model, so their prior value
    # cannot be reconstructed without inventing user data.
    pass
