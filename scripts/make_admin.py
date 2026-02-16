#!/usr/bin/env python3
"""
Script to assign admin role to a user by email.
Usage: python scripts/make_admin.py <email>
"""

import sys
import os
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from sqlalchemy import text
from sqlalchemy.orm import Session
from app.core.database import new_session
from app.core.logging import get_logger

logger = get_logger(__name__)


def make_user_admin(email: str) -> None:
    """
    Assign admin role to a user by email.
    
    Args:
        email: User's email address
    """
    session: Session = new_session()
    
    try:
        # Find user by email
        result = session.execute(
            text("SELECT id, email, name FROM users WHERE email = :email"),
            {"email": email}
        )
        user = result.fetchone()
        
        if not user:
            print(f"❌ User with email '{email}' not found.")
            print("   Please register first at http://localhost:3002/register")
            return
        
        user_id = user[0]
        user_email = user[1]
        user_name = user[2]
        
        # Find admin role
        result = session.execute(
            text("SELECT id FROM roles WHERE name = 'admin'")
        )
        admin_role = result.fetchone()
        
        if not admin_role:
            print("❌ Admin role not found in database.")
            print("   Run migrations first: docker compose exec app alembic upgrade head")
            return
        
        role_id = admin_role[0]
        
        # Check if user already has admin role
        result = session.execute(
            text("SELECT 1 FROM user_roles WHERE user_id = :user_id AND role_id = :role_id"),
            {"user_id": user_id, "role_id": role_id}
        )
        if result.fetchone():
            print(f"✓ User '{user_name}' ({user_email}) already has admin role.")
            return
        
        # Assign admin role
        session.execute(
            text("""
                INSERT INTO user_roles (user_id, role_id, assigned_by, assigned_at)
                VALUES (:user_id, :role_id, :user_id, now())
            """),
            {"user_id": user_id, "role_id": role_id}
        )
        session.commit()
        
        print(f"✅ Successfully assigned admin role to:")
        print(f"   Name: {user_name}")
        print(f"   Email: {user_email}")
        print(f"   User ID: {user_id}")
        print()
        print("   The user can now access admin features after logging in again.")
        
    except Exception as e:
        session.rollback()
        print(f"❌ Error: {e}")
        raise
    finally:
        session.close()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python scripts/make_admin.py <email>")
        print()
        print("Example:")
        print("  python scripts/make_admin.py admin@example.com")
        print()
        print("Or run in Docker:")
        print("  docker compose exec app python scripts/make_admin.py admin@example.com")
        sys.exit(1)
    
    email = sys.argv[1]
    make_user_admin(email)
