"""add thread created_at indexes

Revision ID: 0004_add_thread_created_at_index
Revises: 0003__default_roles
Create Date: 2026-02-15

"""
from typing import Sequence, Union

from alembic import op

revision: str = "0004_add_thread_created_at_index"
down_revision: Union[str, None] = "0003__default_roles"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_index("ix_threads_created_at", "threads", ["created_at"])
    op.create_index("ix_threads_is_deleted_created", "threads", ["is_deleted", "created_at"])


def downgrade() -> None:
    op.drop_index("ix_threads_is_deleted_created", table_name="threads")
    op.drop_index("ix_threads_created_at", table_name="threads")
