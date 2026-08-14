from fastapi.responses import RedirectResponse
from nicegui import ui

from tokscale_api.ui.auth import get_user_from_request


def create_profile_page() -> None:
    @ui.page("/profile")
    def profile_page():
        request = ui.context.client.request
        user = get_user_from_request(request)
        if user is not None:
            return RedirectResponse(url=f"/u/{user['username']}", status_code=302)
        if getattr(request.app.state, "oauth_service", None) is not None:
            return RedirectResponse(url="/oauth/login", status_code=302)
        return RedirectResponse(url="/login", status_code=302)
