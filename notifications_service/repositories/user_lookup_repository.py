"""
Repository layer abstractions and implementations.
"""

from __future__ import annotations

from sqlalchemy import bindparam, text
from sqlalchemy.orm import Session


class UserLookupRepository:
    """
    UserLookupRepository.

    This class encapsulates related behavior for its module layer.
    """

    def __init__(self, session: Session) -> None:
        self.session = session

    def find_user_ids_by_mentions(self, mentions: list[str]) -> dict[str, list[str]]:
        """
        Find user ids by mentions.

        Args:
            mentions: Mentions.

        Returns:
            dict[str, list[str]]: Result of the operation.

        Example:
            >>> find_user_ids_by_mentions(...)
        """
        normalized = sorted(
            {mention.strip().lower() for mention in mentions if mention.strip()}
        )
        if not normalized:
            return {}

        stmt = text(
            """
            SELECT
                id::text AS user_id,
                lower(name) AS normalized_name,
                lower(split_part(email, '@', 1)) AS normalized_email_local
            FROM users
            WHERE is_active = true
              AND (
                    lower(name) IN :mention_tokens
                 OR lower(split_part(email, '@', 1)) IN :mention_tokens
              )
            """
        ).bindparams(bindparam("mention_tokens", expanding=True))
        rows = (
            self.session.execute(stmt, {"mention_tokens": normalized}).mappings().all()
        )

        name_matches: dict[str, set[str]] = {}
        email_local_matches: dict[str, set[str]] = {}
        for row in rows:
            user_id = str(row["user_id"])
            name_key = row.get("normalized_name")
            email_local_key = row.get("normalized_email_local")
            if isinstance(name_key, str) and name_key and name_key in normalized:
                name_matches.setdefault(name_key, set()).add(user_id)
            if (
                isinstance(email_local_key, str)
                and email_local_key
                and email_local_key in normalized
            ):
                email_local_matches.setdefault(email_local_key, set()).add(user_id)

        resolved: dict[str, list[str]] = {}
        for token in normalized:
            direct_matches = email_local_matches.get(token, set())
            if direct_matches:
                resolved[token] = sorted(direct_matches)
                continue

            candidate_name_matches = name_matches.get(token, set())
            if len(candidate_name_matches) == 1:
                resolved[token] = [next(iter(candidate_name_matches))]
        return resolved

    def get_user_email(self, user_id: str) -> str | None:
        """
        Get user email for email notification delivery.

        Args:
            user_id: User id.

        Returns:
            str | None: Email address or None if user not found / inactive.

        Example:
            >>> get_user_email(...)
        """
        stmt = text(
            """
            SELECT email
            FROM users
            WHERE id::text = :user_id
              AND is_active = true
            """
        )
        row = self.session.execute(stmt, {"user_id": user_id}).mappings().first()
        if row is None:
            return None
        return str(row["email"])

    def get_comment_author_id(self, comment_id: str) -> str | None:
        """
        Get comment author id.

        Args:
            comment_id: Comment id.

        Returns:
            str | None: Result of the operation.

        Example:
            >>> get_comment_author_id(...)
        """
        stmt = text(
            """
            SELECT author_id::text AS author_id
            FROM comments
            WHERE id::text = :comment_id
              AND is_deleted = false
            """
        )
        row = self.session.execute(stmt, {"comment_id": comment_id}).mappings().first()
        if row is None:
            return None
        return str(row["author_id"])
