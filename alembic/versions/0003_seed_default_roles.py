""" default roles

Revision ID: 0003__default_roles
Revises: 0002_add_notification_link
Create Date: 2026-02-13

"""
from typing import Sequence, Union

import uuid
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '0003__default_roles'
down_revision: Union[str, None] = '0002_add_notification_link'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """ default roles."""
    # Create a connection
    conn = op.get_bind()
    
    # Insert default roles
    roles = [
        {'id': str(uuid.uuid4()), 'name': 'member', 'description': 'Regular member with basic permissions'},
        {'id': str(uuid.uuid4()), 'name': 'moderator', 'description': 'Moderator with content management permissions'},
        {'id': str(uuid.uuid4()), 'name': 'admin', 'description': 'Administrator with full system access'},
    ]
    
    for role in roles:
        # Check if role already exists
        result = conn.execute(
            sa.text("SELECT id FROM roles WHERE name = :name"),
            {'name': role['name']}
        )
        if result.fetchone() is None:
            conn.execute(
                sa.text("INSERT INTO roles (id, name, description) VALUES (:id, :name, :description)"),
                role
            )


def downgrade() -> None:
    """Remove default roles."""
    conn = op.get_bind()
    conn.execute(
        sa.text("DELETE FROM roles WHERE name IN ('member', 'moderator', 'admin')")
    )
