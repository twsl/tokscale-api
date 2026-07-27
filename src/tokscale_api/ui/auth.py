from fastapi import Request
from fastapi.responses import RedirectResponse
from nicegui import core

from tokscale_api.core import AuthService


def get_token_from_request(request: Request) -> str | None:
    token = request.cookies.get("auth_token")
    if token and token.startswith("tt_"):
        return token
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        token = auth_header[7:]
        if token.startswith("tt_"):
            return token
    return None


def get_user_from_request(request: Request) -> dict | None:
    token = get_token_from_request(request)
    if not token:
        return None
    # Try to get auth_service from request.app.state first, then from NiceGUI's global app
    try:
        auth_service: AuthService = request.app.state.auth_service
    except AttributeError:
        # Fallback to NiceGUI's global app instance
        auth_service = core.app.state.auth_service
    try:
        user = auth_service.authenticate_token(token)
    except Exception:
        return None
    else:
        return {"username": user.username, "avatar_url": user.avatar_url}


def require_auth(request: Request) -> dict | RedirectResponse:
    user = get_user_from_request(request)
    if user is None:
        return RedirectResponse(url="/login", status_code=302)
    return user
