from nicegui import core, ui


def create_home_page() -> None:
    @ui.page("/")
    def root_page():
        from fastapi.responses import RedirectResponse

        from tokscale_api.ui.auth import require_auth

        request = ui.context.client.request
        user_or_redirect = require_auth(request)
        if isinstance(user_or_redirect, RedirectResponse):
            return user_or_redirect
        username = user_or_redirect["username"]
        destination = "/leaderboard" if request.app.state.settings.can_view_leaderboard(username) else f"/u/{username}"
        return RedirectResponse(url=destination, status_code=302)
