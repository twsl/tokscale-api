from typing import Annotated

from fastapi import Query
from fastapi.responses import RedirectResponse
from nicegui import ui

from tokscale_api.services.leaderboard_service import LeaderboardService
from tokscale_api.ui.auth import require_auth
from tokscale_api.ui.components import format_cost, format_tokens, page_header, stat_card
from tokscale_api.ui.theme import CHART_COLORS, chart_color


def create_leaderboard_page():
    @ui.page("/leaderboard")
    async def leaderboard_page(
        period: Annotated[str, Query(description="Time period: all, month, this_month, week")] = "all",
        sort: Annotated[str, Query(description="Sort by: tokens or cost")] = "tokens",
        limit: Annotated[int, Query(ge=1, le=100)] = 50,
        offset: Annotated[int, Query(ge=0)] = 0,
    ):
        user_or_redirect = require_auth(ui.context.client.request)
        if isinstance(user_or_redirect, RedirectResponse):
            return user_or_redirect
        user = user_or_redirect
        settings = ui.context.client.request.app.state.settings
        if not settings.can_view_leaderboard(user["username"]):
            return RedirectResponse(url=f"/u/{user['username']}", status_code=302)

        page_header(user)

        service: LeaderboardService = ui.context.client.request.app.state.leaderboard_service
        stats = service.get_leaderboard_stats(period=period)
        entries = service.get_leaderboard(period=period, sort_by=sort, limit=limit, offset=offset)
        model_totals, daily_models = service.get_usage_summary(period=period)

        with ui.row().classes("w-full items-end justify-between gap-4 mt-4 mb-4"):
            with ui.column().classes("gap-0"):
                ui.label("Leaderboard").classes("text-3xl font-bold")
                ui.label("Community usage, ranked by contribution.").classes("tk-muted")
            with ui.row().classes("gap-3"):
                ui.select(
                    options={"all": "Lifetime", "month": "30 days", "this_month": "This month", "week": "7 days"},
                    value=period,
                    label="Period",
                    on_change=lambda e: ui.navigate.to(f"/leaderboard?period={e.value}&sort={sort}"),
                ).classes("w-36")
                ui.select(
                    options={"tokens": "Tokens", "cost": "Cost"},
                    value=sort,
                    label="Rank by",
                    on_change=lambda e: ui.navigate.to(f"/leaderboard?period={period}&sort={e.value}"),
                ).classes("w-32")

        with ui.element("div").classes("grid grid-cols-2 md:grid-cols-4 w-full gap-3 mb-5"):
            stat_card("Ranked Users", str(stats.ranked_users), "people", "w-full")
            stat_card("Total Tokens", format_tokens(stats.total_tokens), "token", "w-full")
            stat_card("Total Cost", format_cost(stats.total_cost), "attach_money", "w-full")
            stat_card("Total Models", str(len(model_totals)), "hub", "w-full")

        if model_totals:
            ui.label("Tokens over time").classes("text-xl font-bold mb-1")
            ui.label("Daily community usage, split by model.").classes("text-sm tk-muted mb-3")
            ranked_models = sorted(model_totals.items(), key=lambda item: item[1], reverse=True)
            models = [model for model, _ in ranked_models[:6]]
            other_models = {model for model, _ in ranked_models[6:]}
            chart_models = models + (["Other"] if other_models else [])
            with ui.card().classes("w-full p-4 mb-5"):
                ui.echart(
                    {
                        "color": CHART_COLORS,
                        "textStyle": {"color": "#71717a"},
                        "tooltip": {"trigger": "axis"},
                        "legend": {"type": "scroll", "bottom": 0, "textStyle": {"color": "#71717a", "fontSize": 10}},
                        "grid": {"left": 46, "right": 12, "top": 12, "bottom": 40},
                        "xAxis": {
                            "type": "category",
                            "data": [day.isoformat() for day, _ in daily_models],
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
                                "smooth": True,
                                "showSymbol": False,
                                "lineStyle": {"width": 1},
                                "areaStyle": {"opacity": 0.65},
                                "itemStyle": {"color": chart_color(index)},
                                "data": [
                                    (
                                        sum(tokens for name, tokens in daily_by_model.items() if name in other_models)
                                        if model == "Other"
                                        else daily_by_model.get(model, 0)
                                    )
                                    for _, daily_by_model in daily_models
                                ],
                            }
                            for index, model in enumerate(chart_models)
                        ],
                    }
                ).style("height: 250px")

        with ui.table(
            columns=[
                {"name": "rank", "label": "#", "field": "rank", "align": "left"},
                {"name": "user", "label": "User", "field": "username", "align": "left"},
                {"name": "cost", "label": "Cost", "field": "total_cost", "align": "right"},
                {"name": "tokens", "label": "Tokens", "field": "total_tokens", "align": "right"},
            ],
            rows=[
                {
                    "rank": f"#{entry.rank}",
                    "username": entry.username,
                    "avatar_url": entry.avatar_url,
                    "total_cost": format_cost(entry.total_cost),
                    "total_tokens": format_tokens(entry.total_tokens),
                }
                for entry in entries
            ],
        ).classes("w-full text-sm") as table:
            table.add_slot(
                "body-cell-user",
                """
                <q-td :props="props">
                    <a :href="'/u/' + props.row.username" class="flex items-center gap-2 no-underline">
                        <img v-if="props.row.avatar_url" :src="props.row.avatar_url" class="w-8 h-8 rounded-full" />
                        <div v-else class="w-8 h-8 rounded-full tk-surface flex items-center justify-center">
                            <span class="text-sm font-bold tk-muted">{{ props.row.username[0].toUpperCase() }}</span>
                        </div>
                        <span class="font-medium">@{{ props.row.username }}</span>
                    </a>
                </q-td>
                """,
            )

        if len(entries) == limit:
            ui.button(
                "Load More",
                on_click=lambda: ui.navigate.to(
                    f"/leaderboard?period={period}&sort={sort}&limit={limit + 50}&offset={offset}"
                ),
            ).classes("mt-4")
