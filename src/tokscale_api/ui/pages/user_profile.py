from datetime import date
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
        period: Annotated[str, Query(description="Time period: all, month, this_month, week, custom")] = "all",
        metric: Annotated[str, Query(description="Chart metric: tokens or cost")] = "tokens",
        from_date: Annotated[str | None, Query(alias="from", description="Custom start date: YYYY-MM-DD")] = None,
        to_date: Annotated[str | None, Query(alias="to", description="Custom end date: YYYY-MM-DD")] = None,
    ):
        user_or_redirect = require_auth(ui.context.client.request)
        if isinstance(user_or_redirect, RedirectResponse):
            return user_or_redirect
        period_start = period_end = None
        if period == "custom":
            try:
                period_start = date.fromisoformat(from_date or "")
                period_end = date.fromisoformat(to_date or "")
            except ValueError:
                period_start = period_end = None
            if period_start is None or period_end is None or period_start > period_end:
                period = "all"
                period_start = period_end = None
            else:
                period = f"custom:{period_start.isoformat()}:{period_end.isoformat()}"

        render_user_profile(
            username=username,
            current_user=user_or_redirect,
            period=period,
            period_start=period_start,
            period_end=period_end,
            metric="cost" if metric == "cost" else "tokens",
            profile_service=ui.context.client.request.app.state.user_profile_service,
            leaderboard_service=ui.context.client.request.app.state.leaderboard_service,
        )
