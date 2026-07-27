from datetime import date, timedelta
from typing import Annotated

from fastapi import Query
from fastapi.responses import RedirectResponse
from nicegui import ui

from tokscale_api.services.leaderboard_service import LeaderboardService
from tokscale_api.services.user_profile_service import UserProfileService
from tokscale_api.ui.auth import require_auth
from tokscale_api.ui.components import format_cost, format_tokens, page_header, stat_card, user_avatar

PERIOD_OPTIONS = {"all": "Lifetime", "month": "30 days", "this_month": "This month", "week": "7 days"}


def create_user_profile_page():
    @ui.page("/u/{username}")
    async def user_profile_page(
        username: str,
        period: Annotated[str, Query(description="Time period: all, month, this_month, week")] = "all",
    ):
        user_or_redirect = require_auth(ui.context.client.request)
        if isinstance(user_or_redirect, RedirectResponse):
            return user_or_redirect
        current_user = user_or_redirect

        profile_service: UserProfileService = ui.context.client.request.app.state.user_profile_service
        leaderboard_service: LeaderboardService = ui.context.client.request.app.state.leaderboard_service

        profile = profile_service.get_user_profile(username, period=period)
        if profile is None:
            ui.label(f"User '{username}' not found").classes("text-2xl font-bold mt-8 text-center")
            return

        rank = leaderboard_service.get_user_rank(username, period=period)

        page_header(current_user)

        with ui.row().classes("w-full items-center justify-start gap-4 mt-6 mb-4"):
            with ui.column().classes("items-start gap-1"):
                ui.label(f"@{profile.username}").classes("text-3xl font-bold")
                with ui.row().classes("items-center gap-3 tk-muted"):
                    if rank:
                        ui.label(f"Rank #{rank}").classes("text-sm")
                    if profile.first_submission_at:
                        joined = profile.first_submission_at.strftime("%b %Y")
                        ui.label(f"Joined {joined}").classes("text-sm")
            user_avatar(profile.avatar_url, profile.username, size="lg")

        with ui.element("div").classes("grid grid-cols-2 md:grid-cols-4 w-full gap-3 mb-4"):
            stat_card("Tokens", format_tokens(profile.total_tokens), "token", "w-full")
            stat_card("Cost", format_cost(profile.total_cost), "attach_money", "w-full")
            stat_card("Active Days", str(profile.active_days), "calendar_today", "w-full")
            stat_card("Submissions", str(profile.submission_count), "upload", "w-full")

        with ui.row().classes("w-full justify-end mb-5"):
            ui.select(
                options=PERIOD_OPTIONS,
                value=period,
                label="Period",
                on_change=lambda e: ui.navigate.to(
                    f"/u/{username}" if e.value == "all" else f"/u/{username}?period={e.value}"
                ),
            ).classes("w-36")

        selected_period_label = PERIOD_OPTIONS.get(period, PERIOD_OPTIONS["all"])
        contributions = profile_service.get_user_contributions(username, period=period)
        usage_data = profile_service.get_user_usage_over_time(username, period=period)
        token_mix = profile_service.get_user_token_mix(username, period=period)
        total_tokens = (
            token_mix.input_tokens
            + token_mix.output_tokens
            + token_mix.cache_read_tokens
            + token_mix.cache_write_tokens
            + token_mix.reasoning_tokens
        )
        with ui.row().classes("w-full gap-4 items-start mb-6"):
            with ui.column().classes("w-full lg:w-[calc(50%-0.5rem)] gap-0"):
                ui.label("Contributions").classes("text-2xl font-bold mb-2")
                ui.label(f"Daily contribution density for {selected_period_label.lower()}.").classes("tk-muted mb-3")
                if contributions:
                    with ui.card().classes("w-full h-56 p-4"):
                        today = date.today()
                        start_date = contributions[0][0] if period != "all" else today - timedelta(days=365)
                        contribution_data = [
                            [contrib_date.isoformat(), tokens] for contrib_date, tokens, _, _ in contributions
                        ]
                        max_tokens = max(tokens for _, tokens, _, _ in contributions)
                        ui.label(f"{profile.active_days} active days").classes("text-sm tk-muted mb-1")
                        ui.echart(
                            {
                                "tooltip": {"position": "top", "formatter": "{b}<br />{c} tokens"},
                                "visualMap": {
                                    "type": "piecewise",
                                    "pieces": [
                                        {"min": max_tokens * 0.75, "color": "#18181b"},
                                        {"min": max_tokens * 0.5, "max": max_tokens * 0.75, "color": "#52525b"},
                                        {"min": max_tokens * 0.25, "max": max_tokens * 0.5, "color": "#a1a1aa"},
                                        {"min": 1, "max": max_tokens * 0.25, "color": "#d4d4d8"},
                                    ],
                                    "text": ["More", "Less"],
                                    "orient": "horizontal",
                                    "left": "center",
                                    "bottom": 0,
                                    "itemWidth": 10,
                                    "itemHeight": 10,
                                    "textStyle": {"color": "#71717a", "fontSize": 10},
                                },
                                "calendar": {
                                    "top": 28,
                                    "left": 38,
                                    "right": 12,
                                    "bottom": 30,
                                    "cellSize": [8, 8],
                                    "range": [start_date.isoformat(), today.isoformat()],
                                    "itemStyle": {"color": "#f4f4f5", "borderWidth": 2, "borderColor": "transparent"},
                                    "yearLabel": {"show": False},
                                    "monthLabel": {"nameMap": "en", "margin": 8, "color": "#71717a", "fontSize": 10},
                                    "dayLabel": {
                                        "firstDay": 1,
                                        "nameMap": ["Sun", "", "Tue", "", "Thu", "", "Sat"],
                                        "margin": 6,
                                        "color": "#71717a",
                                        "fontSize": 9,
                                    },
                                },
                                "series": [
                                    {"type": "heatmap", "coordinateSystem": "calendar", "data": contribution_data}
                                ],
                            }
                        ).style("height: 160px")
                else:
                    ui.label("No contribution data available").classes("tk-muted")

            with ui.column().classes("w-full lg:w-[calc(50%-0.5rem)] gap-0"):
                ui.label("Token mix").classes("text-2xl font-bold mb-2")
                ui.label("Distribution across input, output, cache, and reasoning tokens.").classes("tk-muted mb-3")
                if total_tokens > 0:
                    token_categories = [
                        ("Input", token_mix.input_tokens),
                        ("Output", token_mix.output_tokens),
                        ("Cache read", token_mix.cache_read_tokens),
                        ("Cache write", token_mix.cache_write_tokens),
                        ("Reasoning", token_mix.reasoning_tokens),
                    ]
                    with (
                        ui.card().classes("w-full h-56 p-4 flex items-center"),
                        ui.row().classes("w-full items-center gap-3"),
                    ):
                        ui.echart(
                            {
                                "color": ["#18181b", "#52525b", "#71717a", "#a1a1aa", "#d4d4d8"],
                                "textStyle": {"color": "#71717a"},
                                "tooltip": {"trigger": "item"},
                                "series": [
                                    {
                                        "type": "pie",
                                        "radius": ["52%", "76%"],
                                        "label": {"show": False},
                                        "itemStyle": {"borderColor": "#ffffff", "borderWidth": 2},
                                        "data": [
                                            {"name": category, "value": tokens} for category, tokens in token_categories
                                        ],
                                    }
                                ],
                            }
                        ).style("width: 180px; height: 160px")
                        with ui.column().classes("grow gap-1"):
                            for category, tokens in token_categories:
                                percentage = tokens / total_tokens * 100
                                with ui.row().classes("w-full justify-between gap-2"):
                                    ui.label(category).classes("text-sm tk-muted")
                                    ui.label(f"{format_tokens(tokens)}  {percentage:.1f}%").classes(
                                        "text-sm font-medium"
                                    )
                else:
                    ui.label("No token data available").classes("tk-muted")

        ui.label("Usage over time").classes("text-2xl font-bold mb-2")
        ui.label("Model activity for the selected period, grouped by model.").classes("tk-muted mb-3")
        if usage_data:
            model_totals: dict[str, int] = {}
            for usage in usage_data:
                for model, tokens in usage.by_model.items():
                    model_totals[model] = model_totals.get(model, 0) + tokens
            models = [model for model, _ in sorted(model_totals.items(), key=lambda item: item[1], reverse=True)[:6]]
            dates = [usage.date.isoformat() for usage in usage_data]
            with ui.card().classes("w-full p-4 mb-6"):
                ui.label(f"{format_tokens(sum(usage.total_tokens for usage in usage_data))} total").classes(
                    "text-sm font-bold mb-1"
                )
                ui.echart(
                    {
                        "color": ["#18181b", "#3f3f46", "#52525b", "#71717a", "#a1a1aa", "#d4d4d8"],
                        "textStyle": {"color": "#71717a"},
                        "tooltip": {"trigger": "axis"},
                        "legend": {"type": "scroll", "bottom": 0, "textStyle": {"color": "#71717a", "fontSize": 10}},
                        "grid": {"left": 48, "right": 16, "top": 16, "bottom": 40},
                        "xAxis": {
                            "type": "category",
                            "data": dates,
                            "boundaryGap": False,
                            "axisLabel": {"hideOverlap": True, "color": "#71717a", "fontSize": 10},
                            "axisLine": {"lineStyle": {"color": "#d4d4d8"}},
                        },
                        "yAxis": {
                            "type": "value",
                            "axisLabel": {"color": "#71717a", "fontSize": 10},
                            "splitLine": {"lineStyle": {"color": "#e4e4e7"}},
                        },
                        "series": [
                            {
                                "name": model,
                                "type": "line",
                                "stack": "tokens",
                                "showSymbol": False,
                                "areaStyle": {"opacity": 0.65},
                                "data": [usage.by_model.get(model, 0) for usage in usage_data],
                            }
                            for model in models
                        ],
                    }
                ).style("height: 280px")
        else:
            ui.label("No usage data available").classes("tk-muted mb-6")

        ui.label("Devices").classes("text-2xl font-bold mb-4")
        devices = profile_service.get_user_devices(username, period=period)
        if devices:
            with ui.table(
                columns=[
                    {"name": "device", "label": "Device", "field": "device_name", "align": "left"},
                    {"name": "tokens", "label": "Tokens", "field": "total_tokens", "align": "right"},
                    {"name": "cost", "label": "Cost", "field": "total_cost", "align": "right"},
                    {"name": "submissions", "label": "Submissions", "field": "submission_count", "align": "right"},
                ],
                rows=[
                    {
                        "device_name": device.device_name or "Unnamed device",
                        "total_tokens": format_tokens(device.total_tokens),
                        "total_cost": format_cost(device.total_cost),
                        "submission_count": str(device.submission_count),
                    }
                    for device in devices
                ],
            ).classes("w-full text-sm"):
                pass
        else:
            ui.label("No device data available").classes("tk-muted")
