"""add_notification_link

Revision ID: 0002_add_notification_link
Revises: 0001_initial_schema
Create Date: 2026-02-12 07:15:00
"""

from __future__ import annotations

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision = "0002_add_notification_link"
down_revision = "0001_initial_schema"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "notifications", sa.Column("link", sa.String(length=512), nullable=True)
    )
    op.create_check_constraint(
        "ck_notifications_link_not_blank",
        "notifications",
        "link IS NULL OR length(trim(link)) > 0",
    )


def downgrade() -> None:
    op.drop_constraint(
        "ck_notifications_link_not_blank", "notifications", type_="check"
    )
    op.drop_column("notifications", "link")
