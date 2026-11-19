from typing import Annotated

from fastapi import Depends, HTTPException, Request, Security
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from tokscale_api.core import AuthenticationError, AuthService, OAuthService, Settings, SubmissionService, UserIdentity

bearer_auth = HTTPBearer(
    auto_error=False,
    bearerFormat="API Token",
    description="API token starting with `tt_`.",
    scheme_name="bearerAuth",
)


def get_auth_service(request: Request) -> AuthService:
    return request.app.state.auth_service


def get_submission_service(request: Request) -> SubmissionService:
    return request.app.state.submission_service


def get_oauth_service(request: Request) -> OAuthService:
    oauth_service = request.app.state.oauth_service
    if oauth_service is None:
        raise AuthenticationError("OAuth is not configured")
    return oauth_service


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


def require_admin(request: Request) -> UserIdentity:
    token = request.cookies.get("auth_token")
    if token is None:
        authorization = request.headers.get("Authorization", "")
        token = authorization[7:] if authorization.startswith("Bearer ") else None
    if not token:
        raise HTTPException(status_code=401, detail="Not authenticated")
    try:
        user = request.app.state.auth_service.authenticate_token(token)
    except AuthenticationError as error:
        raise HTTPException(status_code=401, detail="Not authenticated") from error
    if not request.app.state.settings.is_admin(user.username):
        raise HTTPException(status_code=403, detail="Forbidden")
    return user


def require_leaderboard_access(request: Request) -> None:
    if request.app.state.settings.leaderboard_admin_only:
        require_admin(request)


def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Security(bearer_auth)],
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
) -> UserIdentity:
    if credentials is None:
        raise AuthenticationError("Authentication required")
    return auth_service.authenticate_token(credentials.credentials)
