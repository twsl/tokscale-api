from datetime import date, datetime, timedelta
from typing import Annotated

from fastapi import Query
from fastapi.responses import RedirectResponse
from nicegui import ui

from tokscale_api.services.leaderboard_service import LeaderboardService
from tokscale_api.ui.auth import require_auth
from tokscale_api.ui.components import data_table, page_header
from tokscale_api.ui.theme import (
    CHART_COLORS,
    CHART_SPLIT_LINE,
    CHART_TEXT_MUTED,
    chart_color,
)
from tokscale_api.utils import echart_number_formatter, echart_tooltip_formatter, format_cost, format_tokens


def _should_show_chart_symbols(daily_usage: list[tuple[date, dict[str, int | float]]]) -> bool:
    return len(daily_usage) == 1


def _cumulative_series(
    daily_usage: list[tuple[date, dict[str, int | float]]],
    chart_names: list[str],
    other_keys: set[str],
) -> list[dict[str, object]]:
    series: list[dict[str, object]] = []
    cumulative = [0.0 for _ in daily_usage]
    for index, name in enumerate(chart_names):
        raw_values = [
            (
                sum(value for key, value in daily_values.items() if key in other_keys)
                if name == "Other"
                else float(daily_values.get(name, 0))
            )
            for _, daily_values in daily_usage
        ]
        cumulative = [previous + raw for previous, raw in zip(cumulative, raw_values, strict=True)]
        series.append(
            {
                "name": name,
                "type": "line",
                "showSymbol": False,
                "lineStyle": {"width": 1.5},
                "areaStyle": {"opacity": 0.25, "origin": "start"},
                "emphasis": {"focus": "series", "lineStyle": {"width": 3}},
                "itemStyle": {"color": chart_color(index)},
                "data": [
                    {"value": float(total), "rawValue": float(raw)}
                    for total, raw in zip(cumulative, raw_values, strict=True)
                ],
            }
        )
    return series


def create_leaderboard_page():
    @ui.page("/leaderboard")
    async def leaderboard_page(
        period: Annotated[str, Query(description="Time period: all, month, this_month, week")] = "all",
        sort: Annotated[str, Query(description="Sort by: tokens or cost")] = "tokens",
        dimension: Annotated[str, Query(description="Leaderboard: users, models, agents, or groups")] = "users",
        scope: Annotated[str, Query(description="Usage scope: all or mine")] = "all",
        from_date: Annotated[str | None, Query(alias="from", description="Custom start date: YYYY-MM-DD")] = None,
        to_date: Annotated[str | None, Query(alias="to", description="Custom end date: YYYY-MM-DD")] = None,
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
        scope = scope if scope in {"all", "mine"} else "all"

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

        today = datetime.now().date()
        custom_start = period_start.isoformat() if period_start else (today - timedelta(days=29)).isoformat()
        custom_end = period_end.isoformat() if period_end else today.isoformat()

        request = ui.context.client.request
        service: LeaderboardService = request.app.state.leaderboard_service

        identity = request.app.state.token_store.get_by_username(user["username"])
        groups = request.app.state.group_service.list_groups(identity)
        manual_groups = {group.name: set(group.members) for group in groups}
        group_members = service.get_group_memberships(manual_groups)
        if dimension == "groups" and scope == "mine":
            group_members = {
                group_name: usernames
                for group_name, usernames in group_members.items()
                if user["username"] in usernames
            }
        usernames = {user["username"]} if scope == "mine" and dimension in {"models", "agents"} else None

        if dimension == "users":
            stats = service.get_leaderboard_stats(
                period=period,
                period_start=period_start,
                period_end=period_end,
            )
            entries = service.get_leaderboard(
                period=period,
                sort_by=sort,
                limit=limit,
                offset=offset,
                period_start=period_start,
                period_end=period_end,
            )
        else:
            stats = service.get_leaderboard_stats(
                period=period,
                period_start=period_start,
                period_end=period_end,
            )
            entries = service.get_dimension_leaderboard(
                dimension=dimension,
                period=period,
                sort_by=sort,
                limit=limit,
                offset=offset,
                group_members=group_members,
                usernames=usernames,
                period_start=period_start,
                period_end=period_end,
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
            usernames=usernames,
            period_start=period_start,
            period_end=period_end,
        )

        with ui.row().classes("tk-leaderboard-header w-full mb-4"):
            with ui.column().classes("gap-1"):
                ui.label("Leaderboard").classes("text-3xl font-bold")
                ui.label("Community usage, ranked by contribution.").classes("tk-muted")
            with ui.row().classes("tk-period-tabs tk-leaderboard-tabs"):
                dimension_options = {"users": "Users", "models": "Models", "agents": "Agents", "groups": "Groups"}
                for value, label in dimension_options.items():
                    target = f"/leaderboard?period={period}&sort={sort}&dimension={value}&scope={scope}"
                    if period == "custom":
                        target += f"&from={custom_start}&to={custom_end}"
                    button = ui.button(
                        label,
                        on_click=lambda _, url=target: ui.navigate.to(url),
                    ).props("flat dense no-caps")
                    button.classes("tk-period-button")
                    if value == dimension:
                        button.classes("tk-period-button--active")

        if dimension == "groups" and not group_members:
            oauth_service = getattr(request.app.state, "oauth_service", None)
            if oauth_service is not None:
                ui.link("Re-link GitHub groups", "/oauth/login").classes("tk-button-secondary mb-3")

        with ui.row().classes("tk-leaderboard-controls w-full items-center gap-4 mb-4 flex-wrap"):
            with ui.row().classes("items-center gap-2 flex-wrap"):
                ui.label("Period").classes("text-sm tk-muted")
                with ui.row().classes("tk-period-tabs"):
                    period_options = {
                        "week": "7 days",
                        "month": "30 days",
                        "this_month": "This month",
                        "all": "Lifetime",
                        "custom": "Custom",
                    }
                    for value, label in period_options.items():
                        target = f"/leaderboard?period={value}&sort={sort}&dimension={dimension}&scope={scope}"
                        if value == "custom":
                            target += f"&from={custom_start}&to={custom_end}"
                        button = ui.button(
                            label,
                            on_click=lambda url=target: ui.navigate.to(url),
                        ).props("flat dense no-caps")
                        button.classes("tk-period-button")
                        if value == period:
                            button.classes("tk-period-button--active")
            with ui.row().classes("items-center gap-2 flex-wrap"):
                ui.label("Sort").classes("text-sm tk-muted")
                with ui.row().classes("tk-period-tabs"):
                    for value, label in {"tokens": "Tokens", "cost": "Cost"}.items():
                        target = f"/leaderboard?period={period}&sort={value}&dimension={dimension}&scope={scope}"
                        if period == "custom":
                            target += f"&from={custom_start}&to={custom_end}"
                        button = ui.button(
                            label,
                            on_click=lambda url=target: ui.navigate.to(url),
                        ).props("flat dense no-caps")
                        button.classes("tk-period-button")
                        if value == sort:
                            button.classes("tk-period-button--active")
            # Always rendered so selecting "Custom" doesn't shift the layout.
            date_range = ui.row().classes("tk-leaderboard-dates items-center gap-2 no-wrap")
            if period != "custom":
                date_range.classes("invisible").props("aria-hidden=true")
            with date_range:
                ui.input("Start date", value=custom_start).props("type=date dense outlined").classes(
                    "w-40 tk-control"
                ).on(
                    "change",
                    lambda e: ui.navigate.to(
                        f"/leaderboard?period=custom&sort={sort}&dimension={dimension}&scope={scope}&from={e.value}&to={custom_end}"
                    ),
                )
                ui.input("End date", value=custom_end).props("type=date dense outlined").classes("w-40 tk-control").on(
                    "change",
                    lambda e: ui.navigate.to(
                        f"/leaderboard?period=custom&sort={sort}&dimension={dimension}&scope={scope}&from={custom_start}&to={e.value}"
                    ),
                )

        ranked_label = "Ranked Users" if dimension == "users" else f"Ranked {dimension.title()}"
        ranked_count = stats.ranked_users if dimension == "users" else len(entries)
        total_dimension = len(usage_totals) if dimension in {"models", "users", "agents"} else len(group_members)

        if period == "custom":
            date_label = f"{custom_start} - {custom_end} (UTC)"
        elif period == "week":
            date_label = f"{(today - timedelta(days=6)).isoformat()} - {today.isoformat()} (UTC)"
        elif period == "month" or period == "this_month":
            date_label = f"{today.replace(day=1).isoformat()} - {today.isoformat()} (UTC)"
        else:
            date_label = "All time"

        with ui.row().classes("tk-leaderboard-meta w-full items-center gap-4 mb-4 flex-wrap"):
            ui.label(date_label)
            ui.label(f"{ranked_count:,} {dimension}")
            ui.label("Selected community usage")
            ui.label(f"Data through {today.strftime('%b %d, %Y, %I:%M %p UTC')}")

        with ui.element("div").classes("tk-leaderboard-summary w-full mb-5"):
            summary_items = (
                (ranked_label, str(ranked_count)),
                ("Total Tokens", format_tokens(stats.total_tokens)),
                ("Total Cost", format_cost(stats.total_cost)),
                (
                    "Total Models" if dimension in {"users", "models"} else f"Total {dimension.title()}",
                    str(total_dimension),
                ),
            )
            for label, value in summary_items:
                with ui.element("div").classes("tk-leaderboard-metric"):
                    ui.label(label).classes("tk-profile-metric-label")
                    ui.label(value).classes("tk-profile-metric-value")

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
            with ui.card().classes("tk-chart-card w-full p-4 mb-5"):
                ui.echart(
                    {
                        "color": CHART_COLORS,
                        "animationDuration": 250,
                        "textStyle": {"color": CHART_TEXT_MUTED},
                        "tooltip": {
                            "trigger": "axis",
                            ":formatter": echart_tooltip_formatter(sort),
                        },
                        "legend": {
                            "type": "scroll",
                            "bottom": 0,
                            "textStyle": {"color": CHART_TEXT_MUTED, "fontSize": 11},
                        },
                        "grid": {"left": 46, "right": 12, "top": 16, "bottom": 44},
                        "xAxis": {
                            "type": "category",
                            "data": [bucket.isoformat() for bucket, _ in daily_usage],
                            "boundaryGap": False,
                            "axisLabel": {"hideOverlap": True, "color": CHART_TEXT_MUTED, "fontSize": 10, "margin": 12},
                            "axisTick": {"show": False},
                            "axisLine": {"show": False},
                            "splitLine": {"show": False},
                        },
                        "yAxis": {
                            "type": "value",
                            "axisLabel": {
                                "color": CHART_TEXT_MUTED,
                                "fontSize": 10,
                                ":formatter": echart_number_formatter(sort),
                            },
                            "axisTick": {"show": False},
                            "axisLine": {"show": False},
                            "splitLine": {
                                "show": True,
                                "lineStyle": {"color": CHART_SPLIT_LINE, "width": 1, "opacity": 0.28},
                            },
                        },
                        "series": [
                            {
                                "name": name,
                                "type": "line",
                                "stack": "usage",
                                "stackStrategy": "positive",
                                "smooth": 0.35,
                                "showSymbol": _should_show_chart_symbols(daily_usage),
                                "symbol": "circle",
                                "symbolSize": 7,
                                "lineStyle": {"width": 1.5},
                                "areaStyle": {"opacity": 0.35, "origin": "start"},
                                "emphasis": {"focus": "series", "lineStyle": {"width": 3}},
                                "itemStyle": {"color": chart_color(index)},
                                "data": [
                                    (
                                        sum(value for key, value in daily_values.items() if key in other_keys)
                                        if name == "Other"
                                        else float(daily_values.get(name, 0))
                                    )
                                    for _, daily_values in daily_usage
                                ],
                            }
                            for index, name in enumerate(chart_names)
                        ],
                    }
                ).classes("tk-chart--small")

        if dimension in {"models", "agents", "groups"}:
            with ui.row().classes("items-center gap-2 flex-wrap mb-4"):
                ui.label("Scope").classes("text-sm tk-muted")
                with ui.row().classes("tk-period-tabs"):
                    for value, label in {"all": "All", "mine": "Mine"}.items():
                        target = f"/leaderboard?period={period}&sort={sort}&dimension={dimension}&scope={value}"
                        if period == "custom":
                            target += f"&from={custom_start}&to={custom_end}"
                        button = ui.button(
                            label,
                            on_click=lambda url=target: ui.navigate.to(url),
                        ).props("flat dense no-caps")
                        button.classes("tk-period-button")
                        if value == scope:
                            button.classes("tk-period-button--active")

        name_label = {"users": "User", "models": "Model", "agents": "Agent", "groups": "Group"}[dimension]
        columns: list[dict[str, object]] = [
            {"name": "rank", "label": "#", "field": "rank", "align": "left"},
            {"name": "name", "label": name_label, "field": "name", "align": "left"},
            {"name": "cost", "label": "Cost", "field": "total_cost", "align": "right"},
            {"name": "tokens", "label": "Tokens", "field": "total_tokens", "align": "right"},
        ]
        rows: list[dict[str, object]] = [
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
                    f"/leaderboard?period={period}&sort={sort}&dimension={dimension}&scope={scope}&limit={limit + 50}&offset={offset}"
                    + (f"&from={custom_start}&to={custom_end}" if period == "custom" else "")
                ),
            ).classes("mt-4")
