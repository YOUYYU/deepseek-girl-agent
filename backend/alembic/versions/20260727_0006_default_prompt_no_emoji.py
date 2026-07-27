"""Retain the prompt-update revision for upgrade-chain compatibility.

Revision ID: 20260727_0006
Revises: 20260727_0005
Create Date: 2026-07-27 18:30:00
"""

from collections.abc import Sequence

revision: str = "20260727_0006"
down_revision: str | None = "20260727_0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Fresh databases already receive the current prompt from revision 0004.
    pass


def downgrade() -> None:
    pass
