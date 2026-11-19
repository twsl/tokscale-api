from typing import Annotated

from fastapi import Query
from fastapi.responses import RedirectResponse
from nicegui import ui

from tokscale_api.ui.auth import require_auth
from tokscale_api.ui.pages.user_profile_dashboard import render_user_profile


def create_user_profile_page():
    @ui.page("/u/{username}")
    async def user_profile_page(
        username: str,
        period: Annotated[str, Query(description="Time period: all, month, this_month, week")] = "all",
    ):
        user_or_redirect = require_auth(ui.context.client.request)
        if isinstance(user_or_redirect, RedirectResponse):
            return user_or_redirect
        render_user_profile(
            username=username,
            current_user=user_or_redirect,
            period=period,
            profile_service=ui.context.client.request.app.state.user_profile_service,
            leaderboard_service=ui.context.client.request.app.state.leaderboard_service,
        )
