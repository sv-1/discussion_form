"""add performance indexes for comments and notifications

Revision ID: 0005_add_perf_indexes
Revises: 0004_add_thread_created_at_index
Create Date: 2026-02-15

"""
from typing import Sequence, Union

from alembic import op

revision: str = "0005_add_perf_indexes"
down_revision: Union[str, None] = "0004_add_thread_created_at_index"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Covers: SELECT ... WHERE thread_id = ? AND is_deleted = false ORDER BY created_at
    op.create_index(
        "ix_comments_thread_is_deleted_created",
        "comments",
        ["thread_id", "is_deleted", "created_at"],
    )
    # ix_notifications_user_unread (user_id, is_read) already created in migration 0001.
    # Add (user_id, created_at) to speed up ORDER BY on the notification list query.
    op.create_index(
        "ix_notifications_user_created",
        "notifications",
        ["user_id", "created_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_notifications_user_created", table_name="notifications")
    op.drop_index("ix_comments_thread_is_deleted_created", table_name="comments")
