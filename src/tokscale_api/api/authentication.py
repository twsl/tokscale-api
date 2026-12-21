from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import JSONResponse, RedirectResponse
from pydantic import AnyUrl

from tokscale_api.api.dependencies import get_auth_service, get_current_user
from tokscale_api.core import AuthenticationError, AuthService, DeviceCodeError, UserIdentity
from tokscale_api.models.requests import DeviceAuthorizeRequest, DeviceAuthRequest, DevicePollRequest
from tokscale_api.models.responses import (
    DeviceAuthResponse,
    DevicePollResponse,
    ErrorResponse,
    TokenValidationResponse,
    UserInfo,
)
from tokscale_api.utils import error_response

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


@router.get("/session", operation_id="getSession")
def get_session(request: Request) -> dict[str, UserInfo | None]:
    token = request.cookies.get("auth_token")
    if token is None:
        return {"user": None}
    try:
        user = request.app.state.auth_service.authenticate_token(token)
    except AuthenticationError:
        return {"user": None}
    avatar_url = AnyUrl(user.avatar_url) if user.avatar_url is not None else None
    return {"user": UserInfo(username=user.username, avatar_url=avatar_url, display_name=user.display_name)}


@router.post("/logout", operation_id="logout")
def logout(response: Response) -> dict[str, bool]:
    response.delete_cookie(key="auth_token", path="/", samesite="lax")
    response.set_cookie(key="auth_token", value="", max_age=0, expires=0, path="/", samesite="lax")
    return {"success": True}


@router.post(
    "/device/authorize",
    operation_id="authorizeDevice",
    response_model=None,
    responses={
        400: {"description": "Invalid user code", "model": ErrorResponse},
        401: {"description": "Authentication required", "model": ErrorResponse},
    },
)
def authorize_device(
    payload: DeviceAuthorizeRequest,
    request: Request,
) -> dict[str, bool] | JSONResponse:
    token = request.cookies.get("auth_token")
    if token is None:
        return error_response(status_code=401, error="Not authenticated")
    try:
        user = request.app.state.auth_service.authenticate_token(token)
    except AuthenticationError:
        return error_response(status_code=401, error="Not authenticated")

    normalized_code = "".join(character for character in payload.user_code.upper() if character.isalnum())
    if len(normalized_code) == 8:
        normalized_code = f"{normalized_code[:4]}-{normalized_code[4:]}"
    authorization = request.app.state.auth_service.device_authorizations.get_by_user_code(normalized_code)
    if authorization is None:
        return error_response(status_code=400, error="Invalid or expired code")
    try:
        request.app.state.auth_service.approve_device_authorization(authorization.device_code, user)
    except DeviceCodeError:
        return error_response(status_code=400, error="Invalid or expired code")
    return {"success": True}


@router.get("/device", include_in_schema=False)
def redirect_device_authorization_page() -> RedirectResponse:
    return RedirectResponse(url="/device", status_code=302)


@router.post(
    "/device",
    operation_id="initiateDeviceAuth",
    response_model=DeviceAuthResponse,
    responses={
        400: {"description": "Invalid request", "model": ErrorResponse},
        500: {"description": "Server error", "model": ErrorResponse},
    },
    summary="Initialize device authorization flow",
)
def initiate_device_auth(
    payload: DeviceAuthRequest,
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
) -> DeviceAuthResponse:
    return auth_service.initiate_device_authorization(payload.device_name)


@router.post(
    "/device/poll",
    operation_id="pollDeviceAuth",
    response_model=DevicePollResponse,
    response_model_exclude_none=True,
    responses={400: {"description": "Invalid device code", "model": ErrorResponse}},
    summary="Poll for device authorization completion",
)
def poll_device_auth(
    payload: DevicePollRequest,
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
) -> DevicePollResponse | JSONResponse:
    try:
        return auth_service.poll_device_authorization(payload.device_code)
    except DeviceCodeError as error:
        return error_response(status_code=400, error=str(error))


@router.get(
    "/token",
    operation_id="validateToken",
    response_model=TokenValidationResponse,
    responses={401: {"description": "Invalid or expired token", "model": ErrorResponse}},
    summary="Validate API token",
)
def validate_token(user: Annotated[UserIdentity, Depends(get_current_user)]) -> TokenValidationResponse:
    avatar_url = AnyUrl(user.avatar_url) if user.avatar_url is not None else None
    return TokenValidationResponse(
        user=UserInfo(username=user.username, avatar_url=avatar_url, display_name=user.display_name)
    )
