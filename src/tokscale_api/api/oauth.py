from typing import Annotated

from fastapi import APIRouter, Depends, Query
from fastapi.responses import JSONResponse, RedirectResponse

from tokscale_api.api.dependencies import get_oauth_service
from tokscale_api.core import DeviceCodeError, OAuthError, OAuthService
from tokscale_api.utils import error_response

router = APIRouter(tags=["Authentication"])


@router.get("/oauth/authorize", include_in_schema=False, response_model=None)
def start_authorization(
    user_code: Annotated[str, Query(alias="user_code")],
    oauth_service: Annotated[OAuthService, Depends(get_oauth_service)],
) -> RedirectResponse | JSONResponse:
    try:
        return RedirectResponse(oauth_service.begin_authorization(user_code), status_code=302)
    except DeviceCodeError as error:
        return error_response(status_code=400, error=str(error))


@router.get("/oauth/callback", include_in_schema=False, response_model=None)
async def complete_authorization(
    oauth_service: Annotated[OAuthService, Depends(get_oauth_service)],
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
) -> RedirectResponse | JSONResponse:
    if error is not None:
        return error_response(status_code=400, error="OAuth authorization was denied")
    if code is None or state is None:
        return error_response(status_code=400, error="OAuth authorization callback is invalid")
    try:
        user_code = await oauth_service.complete_authorization(code=code, state=state)
    except OAuthError as oauth_error:
        return error_response(status_code=400, error=str(oauth_error))
    except DeviceCodeError as device_error:
        return error_response(status_code=400, error=str(device_error))
    return RedirectResponse(f"/device?user_code={user_code}&status=complete", status_code=302)
