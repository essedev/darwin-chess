"""unsubmitted status

An iteration that ends without a submission is `unsubmitted`, no longer `abandoned`: its work
stays on the agent's workbench (DECISIONS #32).

Revision ID: e3c41a7b9d20
Revises: a1912a6a9a4d
Create Date: 2026-12-03 12:30:00.000000

"""

from collections.abc import Sequence

from alembic import op

revision: str = "e3c41a7b9d20"
down_revision: str | Sequence[str] | None = "a1912a6a9a4d"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("UPDATE experiments SET status = 'unsubmitted' WHERE status = 'abandoned'")


def downgrade() -> None:
    op.execute("UPDATE experiments SET status = 'abandoned' WHERE status = 'unsubmitted'")
