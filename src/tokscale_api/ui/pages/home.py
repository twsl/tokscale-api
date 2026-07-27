from nicegui import core, ui


def create_home_page() -> None:
    @ui.page("/")
    def root_page():
        from fastapi.responses import RedirectResponse

        from tokscale_api.ui.auth import require_auth

        user_or_redirect = require_auth(ui.context.client.request)
        if isinstance(user_or_redirect, RedirectResponse):
            return user_or_redirect
        # If authenticated, redirect to leaderboard
        return RedirectResponse(url="/leaderboard", status_code=302)
