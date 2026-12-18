"""FastAPI router for authentication and session lifecycle endpoints."""

from typing import Annotated

from fastapi import APIRouter, Depends, status

from src.access.application.ports import PasswordHasher, TokenService
from src.access.application.use_cases import (
    AccessUnitOfWork,
    AuthenticateUserUseCase,
    LogoutUseCase,
    RefreshTokenUseCase,
)
from src.access.domain.entities import User
from src.access.presentation.dependencies import (
    get_access_uow,
    get_current_user,
    get_password_hasher,
    get_token_service,
)
from src.access.presentation.schemas import (
    LoginRequest,
    LogoutRequest,
    RefreshRequest,
    TokenResponse,
    UserMeResponse,
)

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


@router.post("/token", response_model=TokenResponse)
async def issue_token(
    payload: LoginRequest,
    uow: Annotated[AccessUnitOfWork, Depends(get_access_uow)],
    password_hasher: Annotated[PasswordHasher, Depends(get_password_hasher)],
    token_service: Annotated[TokenService, Depends(get_token_service)],
) -> TokenResponse:
    """Authenticate credentials and return access + refresh JWTs."""
    use_case = AuthenticateUserUseCase(
        uow=uow,
        password_hasher=password_hasher,
        token_service=token_service,
    )
    result = await use_case.execute(email=payload.email, password=payload.password)
    return TokenResponse(
        access_token=result.access_token,
        refresh_token=result.refresh_token,
        token_type=result.token_type,
        expires_in=result.expires_in,
    )


@router.post("/refresh", response_model=TokenResponse)
async def refresh_token(
    payload: RefreshRequest,
    uow: Annotated[AccessUnitOfWork, Depends(get_access_uow)],
    token_service: Annotated[TokenService, Depends(get_token_service)],
) -> TokenResponse:
    """Rotate a refresh token and return a fresh token pair."""
    use_case = RefreshTokenUseCase(uow=uow, token_service=token_service)
    result = await use_case.execute(refresh_token=payload.refresh_token)
    return TokenResponse(
        access_token=result.access_token,
        refresh_token=result.refresh_token,
        token_type=result.token_type,
        expires_in=result.expires_in,
    )


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    current_user: Annotated[User, Depends(get_current_user)],
    uow: Annotated[AccessUnitOfWork, Depends(get_access_uow)],
    token_service: Annotated[TokenService, Depends(get_token_service)],
    payload: LogoutRequest | None = None,
) -> None:
    """Revoke active tokens and increment token_version for the current user."""
    use_case = LogoutUseCase(uow=uow, token_service=token_service)
    await use_case.execute(
        user_id=current_user.id,
        refresh_token=payload.refresh_token if payload is not None else None,
    )


@router.get("/me", response_model=UserMeResponse)
async def read_current_user(
    current_user: Annotated[User, Depends(get_current_user)],
) -> UserMeResponse:
    """Return the authenticated user's profile and role."""
    return UserMeResponse.model_validate(current_user)
