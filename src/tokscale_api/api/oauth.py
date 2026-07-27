from typing import Annotated
from urllib.parse import urlparse

from fastapi import APIRouter, Depends, Query
from fastapi.responses import JSONResponse, RedirectResponse

from tokscale_api.api.dependencies import get_oauth_service, get_settings
from tokscale_api.core import DeviceCodeError, OAuthError, OAuthService, Settings
from tokscale_api.utils import error_response

router = APIRouter(prefix="/oauth", tags=["Authentication"], include_in_schema=False)


@router.get("/login", response_model=None)
def start_direct_login(
    oauth_service: Annotated[OAuthService, Depends(get_oauth_service)],
) -> RedirectResponse | JSONResponse:
    try:
        return RedirectResponse(oauth_service.begin_direct_authorization(), status_code=302)
    except OAuthError as error:
        return error_response(status_code=400, error=str(error))


@router.get("/authorize", response_model=None)
def start_authorization(
    user_code: Annotated[str, Query(alias="user_code")],
    oauth_service: Annotated[OAuthService, Depends(get_oauth_service)],
) -> RedirectResponse | JSONResponse:
    try:
        return RedirectResponse(oauth_service.begin_authorization(user_code), status_code=302)
    except DeviceCodeError as error:
        return error_response(status_code=400, error=str(error))


@router.get("/callback", response_model=None)
async def complete_authorization(
    oauth_service: Annotated[OAuthService, Depends(get_oauth_service)],
    settings: Annotated[Settings, Depends(get_settings)],
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
) -> RedirectResponse | JSONResponse:
    if error is not None:
        return error_response(status_code=400, error="OAuth authorization was denied")
    if code is None or state is None:
        return error_response(status_code=400, error="OAuth authorization callback is invalid")
    try:
        user_code, token = await oauth_service.complete_authorization_with_token(code=code, state=state)
    except OAuthError as oauth_error:
        return error_response(status_code=400, error=str(oauth_error))
    except DeviceCodeError as device_error:
        return error_response(status_code=400, error=str(device_error))
    response = RedirectResponse("/leaderboard", status_code=302)
    response.set_cookie(
        key="auth_token",
        value=token,
        httponly=True,
        max_age=60 * 60 * 24 * 365,
        path="/",
        samesite="lax",
        secure=urlparse(settings.oauth_callback_url or "").scheme == "https",
    )
    return response
