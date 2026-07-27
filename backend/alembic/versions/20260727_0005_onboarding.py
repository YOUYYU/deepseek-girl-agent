"""Track first-run onboarding completion.

Revision ID: 20260727_0005
Revises: 20260727_0004
Create Date: 2026-07-27 20:30:00
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "20260727_0005"
down_revision: str | None = "20260727_0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Existing accounts have already used the application, so only accounts
    # created after this migration should enter the first-run guide.
    op.add_column(
        "users",
        sa.Column(
            "onboarding_completed",
            sa.Boolean(),
            nullable=False,
            server_default=sa.true(),
        ),
    )
    op.alter_column("users", "onboarding_completed", server_default=sa.false())


def downgrade() -> None:
    op.drop_column("users", "onboarding_completed")
