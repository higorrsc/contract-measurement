"""FastAPI dependencies and RBAC guards for the access bounded context."""

from collections.abc import Callable, Coroutine
from typing import Annotated, Any

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from src._shared.domain.exceptions import ForbiddenError, UnauthorizedError
from src._shared.infrastructure.config import get_settings
from src.access.application.ports import PasswordHasher, TokenService
from src.access.application.use_cases import (
    AccessUnitOfWork,
    VerifyAccessTokenUseCase,
)
from src.access.domain.entities import User
from src.access.domain.roles import Role
from src.access.infrastructure.security import Argon2PasswordHasher, JwtTokenService

_bearer_scheme = HTTPBearer(auto_error=False)


def get_access_uow(request: Request) -> AccessUnitOfWork:
    """Resolve the AccessUnitOfWork from FastAPI application state."""
    factory = getattr(request.app.state, "access_uow_factory", None)
    if factory is None:
        raise RuntimeError("access_uow_factory is not configured on app.state.")
    uow: AccessUnitOfWork = factory()
    return uow


def get_password_hasher() -> PasswordHasher:
    """Return the Argon2 password hasher adapter."""
    return Argon2PasswordHasher()


def get_token_service() -> TokenService:
    """Return the JWT token service adapter configured from Settings."""
    return JwtTokenService(get_settings())


async def get_current_user(
    credentials: Annotated[
        HTTPAuthorizationCredentials | None, Depends(_bearer_scheme)
    ],
    uow: Annotated[AccessUnitOfWork, Depends(get_access_uow)],
    token_service: Annotated[TokenService, Depends(get_token_service)],
) -> User:
    """Authenticate Bearer JWT and enforce active status and token_version."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise UnauthorizedError("Missing bearer authentication credentials.")
    use_case = VerifyAccessTokenUseCase(uow=uow, token_service=token_service)
    return await use_case.execute(credentials.credentials)


def require_roles(
    *allowed_roles: Role,
) -> Callable[[User], Coroutine[Any, Any, User]]:
    """Build a FastAPI dependency enforcing fixed-role RBAC membership."""

    async def _guard(
        current_user: Annotated[User, Depends(get_current_user)],
    ) -> User:
        if current_user.role not in allowed_roles:
            raise ForbiddenError("Insufficient permissions for this operation.")
        return current_user

    return _guard
