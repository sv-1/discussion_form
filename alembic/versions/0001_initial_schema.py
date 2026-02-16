"""initial_schema

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-02-11 18:30:00
"""

from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision = "0001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "roles",
        sa.Column("name", sa.String(length=50), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.CheckConstraint("length(trim(name)) > 0", name="ck_roles_name_not_blank"),
        sa.PrimaryKeyConstraint("id", name="pk_roles"),
        sa.UniqueConstraint("name", name="uq_roles_name"),
    )
    op.create_index("ix_roles_name", "roles", ["name"], unique=False)

    op.create_table(
        "users",
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=True),
        sa.Column("avatar_url", sa.String(length=512), nullable=True),
        sa.Column("bio", sa.Text(), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default="true", nullable=False),
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("length(trim(email)) > 3", name="ck_users_email_not_blank"),
        sa.CheckConstraint(
            "length(password_hash) >= 32", name="ck_users_password_hash_len"
        ),
        sa.CheckConstraint(
            "name IS NULL OR length(trim(name)) > 0", name="ck_users_name_not_blank"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_users"),
    )
    op.create_index("ix_users_created_at", "users", ["created_at"], unique=False)
    op.create_index("ix_users_email", "users", ["email"], unique=True)
    op.create_index("ix_users_is_active", "users", ["is_active"], unique=False)

    op.create_table(
        "likes",
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("likeable_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("likeable_type", sa.String(length=20), nullable=False),
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "likeable_type IN ('thread', 'comment')", name="ck_likes_likeable_type"
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="fk_likes_user_id_users"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_likes"),
        sa.UniqueConstraint(
            "user_id", "likeable_id", "likeable_type", name="uq_likes_user_target"
        ),
    )
    op.create_index(
        "ix_likes_likeable", "likes", ["likeable_type", "likeable_id"], unique=False
    )
    op.create_index("ix_likes_user_id", "likes", ["user_id"], unique=False)

    op.create_table(
        "moderation_queue",
        sa.Column("item_type", sa.String(length=20), nullable=False),
        sa.Column("item_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("action", sa.String(length=30), nullable=False),
        sa.Column("moderator_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "status", sa.String(length=20), server_default="pending", nullable=False
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.CheckConstraint(
            "action IN ('delete', 'restore', 'warn', 'ban', 'approve', 'reject')",
            name="ck_mod_queue_action",
        ),
        sa.CheckConstraint(
            "item_type IN ('thread', 'comment')", name="ck_mod_queue_item_type"
        ),
        sa.CheckConstraint(
            "status IN ('pending', 'in_review', 'approved', 'rejected')",
            name="ck_mod_queue_status",
        ),
        sa.ForeignKeyConstraint(
            ["moderator_id"],
            ["users.id"],
            name="fk_moderation_queue_moderator_id_users",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_moderation_queue"),
    )
    op.create_index(
        "ix_mod_queue_item", "moderation_queue", ["item_type", "item_id"], unique=False
    )
    op.create_index(
        "ix_mod_queue_moderator_id", "moderation_queue", ["moderator_id"], unique=False
    )
    op.create_index(
        "ix_mod_queue_status_created",
        "moderation_queue",
        ["status", "created_at"],
        unique=False,
    )

    op.create_table(
        "notifications",
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("type", sa.String(length=50), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("is_read", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "length(trim(content)) > 0", name="ck_notifications_content_not_blank"
        ),
        sa.CheckConstraint(
            "length(trim(type)) > 0", name="ck_notifications_type_not_blank"
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="fk_notifications_user_id_users"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_notifications"),
    )
    op.create_index(
        "ix_notifications_created_at", "notifications", ["created_at"], unique=False
    )
    op.create_index(
        "ix_notifications_user_id", "notifications", ["user_id"], unique=False
    )
    op.create_index(
        "ix_notifications_user_unread",
        "notifications",
        ["user_id", "is_read"],
        unique=False,
    )

    op.create_table(
        "threads",
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("author_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("is_deleted", sa.Boolean(), server_default="false", nullable=False),
        sa.CheckConstraint(
            "length(trim(description)) > 0", name="ck_threads_description_not_blank"
        ),
        sa.CheckConstraint(
            "length(trim(title)) > 0", name="ck_threads_title_not_blank"
        ),
        sa.ForeignKeyConstraint(
            ["author_id"], ["users.id"], name="fk_threads_author_id_users"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_threads"),
    )
    op.create_index("ix_threads_author_id", "threads", ["author_id"], unique=False)
    op.create_index("ix_threads_is_deleted", "threads", ["is_deleted"], unique=False)
    op.create_index(
        "ix_threads_is_deleted_updated",
        "threads",
        ["is_deleted", "updated_at"],
        unique=False,
    )
    op.create_index("ix_threads_title", "threads", ["title"], unique=False)
    op.create_index("ix_threads_updated_at", "threads", ["updated_at"], unique=False)

    op.create_table(
        "user_roles",
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("role_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "assigned_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("assigned_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["assigned_by"], ["users.id"], name="fk_user_roles_assigned_by_users"
        ),
        sa.ForeignKeyConstraint(
            ["role_id"], ["roles.id"], name="fk_user_roles_role_id_roles"
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="fk_user_roles_user_id_users"
        ),
        sa.PrimaryKeyConstraint("user_id", "role_id", name="pk_user_roles"),
        sa.UniqueConstraint("user_id", "role_id", name="uq_user_roles_user_role"),
    )
    op.create_index(
        "ix_user_roles_assigned_by", "user_roles", ["assigned_by"], unique=False
    )
    op.create_index("ix_user_roles_role_id", "user_roles", ["role_id"], unique=False)

    op.create_table(
        "comments",
        sa.Column("thread_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("parent_comment_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("author_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("depth", sa.Integer(), server_default="0", nullable=False),
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("is_deleted", sa.Boolean(), server_default="false", nullable=False),
        sa.CheckConstraint("depth >= 0", name="ck_comments_depth_non_negative"),
        sa.CheckConstraint(
            "(parent_comment_id IS NULL) OR depth > 0",
            name="ck_comments_depth_when_parent",
        ),
        sa.CheckConstraint(
            "(parent_comment_id IS NOT NULL) OR depth = 0",
            name="ck_comments_root_depth",
        ),
        sa.CheckConstraint(
            "length(trim(content)) > 0", name="ck_comments_content_not_blank"
        ),
        sa.ForeignKeyConstraint(
            ["author_id"], ["users.id"], name="fk_comments_author_id_users"
        ),
        sa.ForeignKeyConstraint(
            ["parent_comment_id"],
            ["comments.id"],
            name="fk_comments_parent_comment_id_comments",
        ),
        sa.ForeignKeyConstraint(
            ["thread_id"], ["threads.id"], name="fk_comments_thread_id_threads"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_comments"),
    )
    op.create_index("ix_comments_author_id", "comments", ["author_id"], unique=False)
    op.create_index("ix_comments_is_deleted", "comments", ["is_deleted"], unique=False)
    op.create_index(
        "ix_comments_parent_comment_id", "comments", ["parent_comment_id"], unique=False
    )
    op.create_index(
        "ix_comments_thread_created",
        "comments",
        ["thread_id", "created_at"],
        unique=False,
    )
    op.create_index("ix_comments_thread_id", "comments", ["thread_id"], unique=False)

    op.create_table(
        "thread_tags",
        sa.Column("thread_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tag_name", sa.String(length=64), nullable=False),
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.CheckConstraint(
            "length(trim(tag_name)) > 0", name="ck_thread_tags_tag_not_blank"
        ),
        sa.ForeignKeyConstraint(
            ["thread_id"], ["threads.id"], name="fk_thread_tags_thread_id_threads"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_thread_tags"),
        sa.UniqueConstraint("thread_id", "tag_name", name="uq_thread_tags_thread_tag"),
    )
    op.create_index(
        "ix_thread_tags_tag_name", "thread_tags", ["tag_name"], unique=False
    )
    op.create_index(
        "ix_thread_tags_thread_id", "thread_tags", ["thread_id"], unique=False
    )

    roles_table = sa.table(
        "roles",
        sa.column("id", postgresql.UUID(as_uuid=True)),
        sa.column("name", sa.String(length=50)),
        sa.column("description", sa.Text()),
    )
    op.bulk_insert(
        roles_table,
        [
            {
                "id": "00000000-0000-0000-0000-000000000001",
                "name": "admin",
                "description": "Platform administrator",
            },
            {
                "id": "00000000-0000-0000-0000-000000000002",
                "name": "moderator",
                "description": "Content moderator",
            },
            {
                "id": "00000000-0000-0000-0000-000000000003",
                "name": "member",
                "description": "Standard community member",
            },
        ],
    )


def downgrade() -> None:
    op.drop_index("ix_thread_tags_thread_id", table_name="thread_tags")
    op.drop_index("ix_thread_tags_tag_name", table_name="thread_tags")
    op.drop_table("thread_tags")

    op.drop_index("ix_comments_thread_id", table_name="comments")
    op.drop_index("ix_comments_thread_created", table_name="comments")
    op.drop_index("ix_comments_parent_comment_id", table_name="comments")
    op.drop_index("ix_comments_is_deleted", table_name="comments")
    op.drop_index("ix_comments_author_id", table_name="comments")
    op.drop_table("comments")

    op.drop_index("ix_user_roles_role_id", table_name="user_roles")
    op.drop_index("ix_user_roles_assigned_by", table_name="user_roles")
    op.drop_table("user_roles")

    op.drop_index("ix_threads_updated_at", table_name="threads")
    op.drop_index("ix_threads_title", table_name="threads")
    op.drop_index("ix_threads_is_deleted_updated", table_name="threads")
    op.drop_index("ix_threads_is_deleted", table_name="threads")
    op.drop_index("ix_threads_author_id", table_name="threads")
    op.drop_table("threads")

    op.drop_index("ix_notifications_user_unread", table_name="notifications")
    op.drop_index("ix_notifications_user_id", table_name="notifications")
    op.drop_index("ix_notifications_created_at", table_name="notifications")
    op.drop_table("notifications")

    op.drop_index("ix_mod_queue_status_created", table_name="moderation_queue")
    op.drop_index("ix_mod_queue_moderator_id", table_name="moderation_queue")
    op.drop_index("ix_mod_queue_item", table_name="moderation_queue")
    op.drop_table("moderation_queue")

    op.drop_index("ix_likes_user_id", table_name="likes")
    op.drop_index("ix_likes_likeable", table_name="likes")
    op.drop_table("likes")

    op.drop_index("ix_users_is_active", table_name="users")
    op.drop_index("ix_users_email", table_name="users")
    op.drop_index("ix_users_created_at", table_name="users")
    op.drop_table("users")

    op.drop_index("ix_roles_name", table_name="roles")
    op.drop_table("roles")
