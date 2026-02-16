"""
Service layer orchestration and business logic.
"""

from __future__ import annotations

from collections.abc import Generator
from contextlib import contextmanager
from uuid import UUID

from sqlalchemy.orm import Session

from app.core.database import new_session
from app.core.exceptions import (
    AuthenticationException,
    NotFoundException,
    ValidationException,
)
from app.core.logging import get_logger
from app.core.security import (
    ACCESS_TOKEN_TYPE,
    EMAIL_VERIFICATION_TOKEN_TYPE,
    PASSWORD_RESET_TOKEN_TYPE,
    REFRESH_TOKEN_TYPE,
    create_access_token,
    create_email_verification_token,
    create_password_reset_token,
    create_refresh_token,
    hash_password,
    validate_token,
    verify_password,
)
from app.models.user import User
from app.repositories.user_repository import UserRepository
from app.utils.decorators import password_complexity_required, rate_limit_login_attempts
from app.utils.helpers import normalize_email, sanitize_text


class AuthService:
    """
    AuthService.

    This class encapsulates related behavior for its module layer.
    """

    def __init__(self, db: Session | None = None) -> None:
        self._db = db
        self.logger = get_logger(__name__)

    @contextmanager
    def session_scope(self) -> Generator[Session, None, None]:
        """
        Session scope.

        Returns:
            Generator[Session, None, None]: Result of the operation.

        Raises:
            Exception: Propagates validation, authorization, or infrastructure errors.

        Example:
            >>> session_scope(...)
        """
        if self._db is not None:
            yield self._db
            return

        session = new_session()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    def issue_token(self, subject: str) -> str:
        """
        Issue token.

        Args:
            subject: Subject.

        Returns:
            str: Result of the operation.

        Example:
            >>> issue_token(...)
        """
        return create_access_token(subject)

    def verify_access_token(self, token: str) -> dict[str, str]:
        """
        Verify access token.

        Args:
            token: Token.

        Returns:
            dict[str, str]: Result of the operation.

        Example:
            >>> verify_access_token(...)
        """
        payload = validate_token(token, expected_type=ACCESS_TOKEN_TYPE)
        result = {
            "sub": str(payload["sub"]),
            "typ": str(payload.get("typ")),
            "jti": str(payload.get("jti", "")),
        }
        role = payload.get("role")
        if role is not None:
            result["role"] = str(role)
        return result

    @password_complexity_required("password")
    async def register_user(
        self,
        *,
        email: str,
        password: str,
        name: str | None = None,
    ) -> User:
        """
        Register user.

        Args:
            email: Email.
            password: Password.
            name: Name.

        Returns:
            User: Result of the operation.

        Raises:
            Exception: Propagates validation, authorization, or infrastructure errors.

        Example:
            >>> await register_user(...)
        """
        normalized_email = normalize_email(email)
        sanitized_name = sanitize_text(name)
        with self.session_scope() as db:
            user_repo = UserRepository(db)
            existing = await user_repo.find_by_email(normalized_email)
            if existing is not None:
                self.logger.warning(
                    "User registration rejected because email already exists",
                    extra={
                        "event": "security.registration.duplicate_email",
                        "email": normalized_email,
                    },
                )
                raise ValidationException(message="Email is already registered")

            user = await user_repo.create_user(
                email=normalized_email,
                password_hash=await hash_password(password),
                name=sanitized_name,
            )
            self.logger.info(
                "User registration successful",
                extra={
                    "event": "security.registration.success",
                    "user_id": str(user.id),
                    "email": user.email,
                },
            )
            return user

    @rate_limit_login_attempts("email")
    async def authenticate_user(self, *, email: str, password: str) -> User:
        """
        Authenticate user.

        Args:
            email: Email.
            password: Password.

        Returns:
            User: Result of the operation.

        Raises:
            Exception: Propagates validation, authorization, or infrastructure errors.

        Example:
            >>> await authenticate_user(...)
        """
        normalized_email = normalize_email(email)
        with self.session_scope() as db:
            user_repo = UserRepository(db)
            user = await user_repo.find_by_email(normalized_email)
            if user is None:
                self.logger.warning(
                    "Authentication failed: user not found",
                    extra={
                        "event": "security.auth.login_failed",
                        "email": normalized_email,
                        "reason": "user_not_found",
                    },
                )
                raise AuthenticationException(message="Invalid email or password")

            if not user.is_active:
                self.logger.warning(
                    "Authentication failed: inactive user",
                    extra={
                        "event": "security.auth.login_failed",
                        "email": normalized_email,
                        "user_id": str(user.id),
                        "reason": "inactive_user",
                    },
                )
                raise AuthenticationException(message="Account is inactive")

            if not await verify_password(password, user.password_hash):
                self.logger.warning(
                    "Authentication failed: password mismatch",
                    extra={
                        "event": "security.auth.login_failed",
                        "email": normalized_email,
                        "user_id": str(user.id),
                        "reason": "password_mismatch",
                    },
                )
                raise AuthenticationException(message="Invalid email or password")

            self.logger.info(
                "Authentication successful",
                extra={
                    "event": "security.auth.login_success",
                    "email": normalized_email,
                    "user_id": str(user.id),
                },
            )
            return user

    async def login(self, *, email: str, password: str) -> dict:
        """
        Login.

        Args:
            email: Email.
            password: Password.

        Returns:
            dict: Token pair plus the authenticated user object.

        Example:
            >>> await login(...)
        """
        user = await self.authenticate_user(email=email, password=password)
        tokens = self._build_token_pair(user)
        return {**tokens, "user": user}

    async def register_and_login(
        self,
        *,
        email: str,
        password: str,
        name: str | None = None,
    ) -> dict:
        """
        Register a new user and immediately issue tokens without a second bcrypt verify.

        Args:
            email: Email.
            password: Password.
            name: Name.

        Returns:
            dict: Token pair plus the newly created user object.

        Example:
            >>> await register_and_login(...)
        """
        user = await self.register_user(email=email, password=password, name=name)
        tokens = self._build_token_pair(user)
        return {**tokens, "user": user}

    async def refresh_access_token(self, *, refresh_token: str) -> dict[str, str]:
        """
        Refresh access token.

        Args:
            refresh_token: Refresh token.

        Returns:
            dict[str, str]: Result of the operation.

        Example:
            >>> await refresh_access_token(...)
        """
        payload = validate_token(refresh_token, expected_type=REFRESH_TOKEN_TYPE)
        subject = str(payload["sub"])
        user = await self._get_active_user_by_subject(subject)
        self.logger.info(
            "Refresh token accepted",
            extra={
                "event": "security.auth.refresh_success",
                "user_id": str(user.id),
                "email": user.email,
            },
        )
        return self._build_token_pair(user)

    async def generate_password_reset_token(self, *, email: str) -> str | None:
        """
        Generate password reset token.

        Args:
            email: Email.

        Returns:
            str | None: Result of the operation.

        Example:
            >>> await generate_password_reset_token(...)
        """
        normalized_email = normalize_email(email)
        with self.session_scope() as db:
            user_repo = UserRepository(db)
            user = await user_repo.find_by_email(normalized_email)
            if user is None:
                self.logger.warning(
                    "Password reset token requested for unknown email",
                    extra={
                        "event": "security.password_reset.request_unknown_email",
                        "email": normalized_email,
                    },
                )
                return None

            token = create_password_reset_token(str(user.id))
            self.logger.info(
                "Password reset token generated",
                extra={
                    "event": "security.password_reset.token_generated",
                    "user_id": str(user.id),
                    "email": user.email,
                },
            )
            return token

    @password_complexity_required("new_password")
    async def reset_password(self, *, reset_token: str, new_password: str) -> bool:
        """
        Reset password.

        Args:
            reset_token: Reset token.
            new_password: New password.

        Returns:
            bool: Result of the operation.

        Raises:
            Exception: Propagates validation, authorization, or infrastructure errors.

        Example:
            >>> await reset_password(...)
        """
        payload = validate_token(reset_token, expected_type=PASSWORD_RESET_TOKEN_TYPE)
        subject = str(payload["sub"])
        with self.session_scope() as db:
            user_repo = UserRepository(db)
            user = await user_repo.get_by_id(self._parse_subject(subject))
            if user is None:
                raise NotFoundException(
                    message="User not found for password reset token"
                )

            updated = await user_repo.update_password_hash(
                user.id, await hash_password(new_password)
            )
            if updated is None:
                raise NotFoundException(
                    message="User not found for password reset token"
                )
            self.logger.info(
                "Password reset successful",
                extra={
                    "event": "security.password_reset.success",
                    "user_id": str(user.id),
                    "email": user.email,
                },
            )
            return True

    async def generate_email_verification_token(self, *, email: str) -> str | None:
        """
        Generate email verification token.

        Args:
            email: Email.

        Returns:
            str | None: Result of the operation.

        Example:
            >>> await generate_email_verification_token(...)
        """
        normalized_email = normalize_email(email)
        with self.session_scope() as db:
            user_repo = UserRepository(db)
            user = await user_repo.find_by_email(normalized_email)
            if user is None:
                self.logger.warning(
                    "Email verification token requested for unknown email",
                    extra={
                        "event": "security.email_verification.request_unknown_email",
                        "email": normalized_email,
                    },
                )
                return None

            token = create_email_verification_token(str(user.id))
            self.logger.info(
                "Email verification token generated",
                extra={
                    "event": "security.email_verification.token_generated",
                    "user_id": str(user.id),
                    "email": user.email,
                },
            )
            return token

    async def verify_email_token(self, *, verification_token: str) -> dict[str, str]:
        """
        Verify email token.

        Args:
            verification_token: Verification token.

        Returns:
            dict[str, str]: Result of the operation.

        Example:
            >>> await verify_email_token(...)
        """
        payload = validate_token(
            verification_token, expected_type=EMAIL_VERIFICATION_TOKEN_TYPE
        )
        subject = str(payload["sub"])
        user = await self._get_active_user_by_subject(subject)
        self.logger.info(
            "Email verification token validated",
            extra={
                "event": "security.email_verification.verified",
                "user_id": str(user.id),
                "email": user.email,
            },
        )
        return {"user_id": str(user.id), "email": user.email, "status": "verified"}

    async def _get_active_user_by_subject(self, subject: str) -> User:
        with self.session_scope() as db:
            user_repo = UserRepository(db)
            user = await user_repo.get_by_id(self._parse_subject(subject))
            if user is None:
                raise AuthenticationException(message="Token user does not exist")
            if not user.is_active:
                raise AuthenticationException(message="Token user is inactive")
            return user

    def _build_token_pair(self, user: User) -> dict[str, str]:
        subject = str(user.id)
        role_names = [
            str(role.name).lower()
            for role in getattr(user, "roles", [])
            if getattr(role, "name", None)
        ]
        highest_role = self._resolve_highest_role(role_names)

        access_claims: dict[str, object] = {"email": user.email}
        if role_names:
            access_claims["roles"] = role_names
        if highest_role is not None:
            access_claims["role"] = highest_role

        access_token = create_access_token(subject, extra_claims=access_claims)
        refresh_token = create_refresh_token(subject)
        return {
            "access_token": access_token,
            "refresh_token": refresh_token,
            "token_type": "bearer",
        }

    def _parse_subject(self, subject: str) -> UUID:
        try:
            return UUID(subject)
        except ValueError as exc:
            raise AuthenticationException(message="Token subject is malformed") from exc

    def _resolve_highest_role(self, role_names: list[str]) -> str | None:
        if "admin" in role_names:
            return "admin"
        if "moderator" in role_names:
            return "moderator"
        if "member" in role_names:
            return "member"
        return None
