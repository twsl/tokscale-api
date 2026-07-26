from typing import Annotated

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from pydantic import AnyUrl

from tokscale_api.api.dependencies import get_auth_service, get_current_user
from tokscale_api.core import AuthenticationError, AuthService, DeviceCodeError, UserIdentity
from tokscale_api.models.requests import DeviceAuthRequest, DevicePollRequest
from tokscale_api.models.responses import (
    DeviceAuthResponse,
    DevicePollResponse,
    ErrorResponse,
    TokenValidationResponse,
    UserInfo,
)
from tokscale_api.utils import error_response

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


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
    return TokenValidationResponse(user=UserInfo(username=user.username, avatar_url=avatar_url))
