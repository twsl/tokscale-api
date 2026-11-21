from typing import Annotated

from fastapi import Query
from fastapi.responses import RedirectResponse
from nicegui import ui

from tokscale_api.services.leaderboard_service import LeaderboardService
from tokscale_api.ui.auth import require_auth
from tokscale_api.ui.components import data_table, page_header, stat_card
from tokscale_api.ui.theme import (
    CHART_AXIS_LINE,
    CHART_COLORS,
    CHART_SPLIT_LINE,
    CHART_TEXT_MUTED,
    chart_color,
)
from tokscale_api.utils import echart_number_formatter, echart_tooltip_formatter, format_cost, format_tokens


def create_leaderboard_page():
    @ui.page("/leaderboard")
    async def leaderboard_page(
        period: Annotated[str, Query(description="Time period: all, month, this_month, week")] = "all",
        sort: Annotated[str, Query(description="Sort by: tokens or cost")] = "tokens",
        dimension: Annotated[str, Query(description="Leaderboard: users, models, agents, or groups")] = "users",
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

        dimension = dimension if dimension in {"users", "models", "agents", "groups"} else "users"
        sort = sort if sort in {"tokens", "cost"} else "tokens"
        request = ui.context.client.request
        service: LeaderboardService = request.app.state.leaderboard_service

        identity = request.app.state.token_store.get_by_username(user["username"])
        groups = request.app.state.group_service.list_groups(identity)
        group_members = {group.name: set(group.members) for group in groups}

        if dimension == "users":
            stats = service.get_leaderboard_stats(period=period)
            entries = service.get_leaderboard(period=period, sort_by=sort, limit=limit, offset=offset)
        else:
            stats = service.get_leaderboard_stats(period=period)
            entries = service.get_dimension_leaderboard(
                dimension=dimension,
                period=period,
                sort_by=sort,
                limit=limit,
                offset=offset,
                group_members=group_members,
            )

        chart_dimension = {
            "users": "model",
            "models": "model",
            "agents": "agent",
            "groups": "group",
        }[dimension]
        usage_totals, daily_usage = service.get_usage_summary(
            period=period,
            metric=sort,
            dimension=chart_dimension,
            group_members=group_members,
        )

        with ui.row().classes("w-full items-end justify-between gap-4 mt-4 mb-4"):
            with ui.column().classes("gap-0"):
                ui.label("Leaderboard").classes("text-3xl font-bold")
                ui.label("Community usage, ranked by contribution.").classes("tk-muted")
            with ui.row().classes("gap-3"):
                ui.select(
                    options={"all": "Lifetime", "month": "30 days", "this_month": "This month", "week": "7 days"},
                    value=period,
                    label="Period",
                    on_change=lambda e: ui.navigate.to(
                        f"/leaderboard?period={e.value}&sort={sort}&dimension={dimension}"
                    ),
                ).props("dense outlined").classes("w-36 tk-control")
                ui.select(
                    options={"tokens": "Tokens", "cost": "Cost"},
                    value=sort,
                    label="Rank by",
                    on_change=lambda e: ui.navigate.to(
                        f"/leaderboard?period={period}&sort={e.value}&dimension={dimension}"
                    ),
                ).props("dense outlined").classes("w-32 tk-control")

        with ui.row().classes("tk-leaderboard-tabs w-full gap-2 mb-4"):
            dimension_options = {"users": "Users", "models": "Models", "agents": "Agents", "groups": "Groups"}
            for value, label in dimension_options.items():
                button = ui.button(
                    label,
                    on_click=lambda _, v=value: ui.navigate.to(
                        f"/leaderboard?period={period}&sort={sort}&dimension={v}"
                    ),
                )
                button.classes("tk-profile-tab")
                if value == dimension:
                    button.classes("tk-profile-tab--active")

        ranked_label = "Ranked Users" if dimension == "users" else f"Ranked {dimension.title()}"
        ranked_count = stats.ranked_users if dimension == "users" else len(entries)
        total_models = len(usage_totals) if dimension in {"models", "users", "agents"} else len(groups)
        with ui.element("div").classes("grid grid-cols-2 md:grid-cols-4 w-full gap-3 mb-5"):
            stat_card(ranked_label, str(ranked_count), "people", "w-full")
            stat_card("Total Tokens", format_tokens(stats.total_tokens), "token", "w-full")
            stat_card("Total Cost", format_cost(stats.total_cost), "attach_money", "w-full")
            stat_card(
                "Total Models" if dimension in {"users", "models"} else f"Total {dimension.title()}",
                str(total_models),
                "hub",
                "w-full",
            )

        if usage_totals:
            metric_label = "Cost" if sort == "cost" else "Tokens"
            chart_labels = {
                "users": "model",
                "models": "model",
                "agents": "agent",
                "groups": "group",
            }
            split_label = chart_labels[dimension]
            ui.label(f"{metric_label} over time").classes("text-xl font-bold mb-1")
            ui.label(f"Daily community usage, split by {split_label}.").classes("text-sm tk-muted mb-3")
            ranked_usage = sorted(usage_totals.items(), key=lambda item: item[1], reverse=True)
            chart_keys = [key for key, _ in ranked_usage[:6]]
            other_keys = {key for key, _ in ranked_usage[6:]}
            chart_names = chart_keys + (["Other"] if other_keys else [])
            with ui.card().classes("w-full p-4 mb-5"):
                ui.echart(
                    {
                        "color": CHART_COLORS,
                        "textStyle": {"color": CHART_TEXT_MUTED},
                        "tooltip": {
                            "trigger": "axis",
                            ":formatter": echart_tooltip_formatter(sort),
                        },
                        "legend": {
                            "type": "scroll",
                            "bottom": 0,
                            "textStyle": {"color": CHART_TEXT_MUTED, "fontSize": 10},
                        },
                        "grid": {"left": 46, "right": 12, "top": 12, "bottom": 40},
                        "xAxis": {
                            "type": "category",
                            "data": [day.isoformat() for day, _ in daily_usage],
                            "boundaryGap": False,
                            "axisLabel": {"hideOverlap": True, "color": CHART_TEXT_MUTED, "fontSize": 10},
                            "axisLine": {"lineStyle": {"color": CHART_AXIS_LINE}},
                        },
                        "yAxis": {
                            "type": "value",
                            "axisLabel": {
                                "color": CHART_TEXT_MUTED,
                                "fontSize": 10,
                                ":formatter": echart_number_formatter(sort),
                            },
                            "splitLine": {"lineStyle": {"color": CHART_SPLIT_LINE}},
                        },
                        "series": [
                            {
                                "name": name,
                                "type": "line",
                                "stack": metric_label.lower(),
                                "smooth": True,
                                "showSymbol": False,
                                "lineStyle": {"width": 1},
                                "areaStyle": {"opacity": 0.65},
                                "itemStyle": {"color": chart_color(index)},
                                "data": [
                                    (
                                        sum(value for key, value in daily_values.items() if key in other_keys)
                                        if name == "Other"
                                        else daily_values.get(name, 0)
                                    )
                                    for _, daily_values in daily_usage
                                ],
                            }
                            for index, name in enumerate(chart_names)
                        ],
                    }
                ).classes("tk-chart--small")

        name_label = {"users": "User", "models": "Model", "agents": "Agent", "groups": "Group"}[dimension]
        columns = [
            {"name": "rank", "label": "#", "field": "rank", "align": "left"},
            {"name": "name", "label": name_label, "field": "name", "align": "left"},
            {"name": "cost", "label": "Cost", "field": "total_cost", "align": "right"},
            {"name": "tokens", "label": "Tokens", "field": "total_tokens", "align": "right"},
        ]
        rows = [
            {
                "rank": f"#{entry.rank}",
                "name": entry.username,
                "username": entry.username,
                "avatar_url": entry.avatar_url,
                "total_cost": format_cost(entry.total_cost),
                "total_tokens": format_tokens(entry.total_tokens),
            }
            for entry in entries
        ]
        with data_table(columns=columns, rows=rows, row_key="name") as table:
            if dimension == "users":
                table.add_slot(
                    "body-cell-name",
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
                    f"/leaderboard?period={period}&sort={sort}&dimension={dimension}&limit={limit + 50}&offset={offset}"
                ),
            ).classes("mt-4")
