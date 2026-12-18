from collections import defaultdict
from datetime import date, timedelta
import json
from typing import Any

from nicegui import ui

from tokscale_api.models.responses.user_profile import TokenMix, UsageOverTime
from tokscale_api.services.leaderboard_service import LeaderboardService
from tokscale_api.services.user_profile_service import UserProfileService
from tokscale_api.ui.components import data_table, page_header, user_avatar
from tokscale_api.ui.theme import (
    CHART_COLORS,
    CHART_DARK_AXIS_LINE,
    CHART_DARK_SPLIT_LINE,
    CHART_DARK_TEXT_MUTED,
    HEATMAP_COLORS,
    agent_color,
)
from tokscale_api.utils import (
    echart_number_formatter,
    echart_tooltip_formatter,
    format_cost,
    format_tokens,
)

PERIOD_OPTIONS = {
    "all": "Lifetime",
    "month": "30d",
    "week": "7d",
    "this_month": "This month",
    "last-month": "Last month",
    "custom": "Custom",
}
HEATMAP_RANGES = {"3m": "Recent 3 months", "6m": "Recent 6 months", "year": "Recent year", "all": "All time"}
HEATMAP_COLOR_OPTIONS = {"Blue": "Blue", "Green": "Green", "Orange": "Orange"}


def _render_metric(label: str, value: str, classes: str = "") -> None:
    with ui.element("div").classes(f"tk-profile-metric {classes}"):
        ui.label(label).classes("tk-profile-metric-label")
        ui.label(value).classes("tk-profile-metric-value")


def _render_breakdown_metric(label: str, value: str) -> None:
    with ui.element("div").classes("tk-breakdown-metric"):
        ui.label(label).classes("tk-breakdown-label")
        ui.label(value).classes("tk-breakdown-value")


def _render_fact(label: str, value: str) -> None:
    with ui.element("div").classes("tk-fact"):
        ui.label(label).classes("tk-fact-label")
        ui.label(value).classes("tk-fact-value")


def _render_token_mix(token_mix: TokenMix) -> None:
    with ui.element("section").classes("tk-profile-panel w-full"):
        ui.label("Token mix").classes("tk-panel-title")
        ui.label("Distribution across input, output, cache, and reasoning tokens.").classes("tk-panel-description mt-1")
        categories = [
            ("Input", token_mix.input_tokens),
            ("Output", token_mix.output_tokens),
            ("Cache read", token_mix.cache_read_tokens),
            ("Cache write", token_mix.cache_write_tokens),
            ("Reasoning", token_mix.reasoning_tokens),
        ]
        total_mix = sum(amount for _, amount in categories)
        if total_mix <= 0:
            ui.label("No token data available").classes("tk-muted mt-3")
            return

        with ui.element("div").classes("tk-token-mix-bar mt-4").props('role="img" aria-label="Token mix distribution"'):
            for index, (name, amount) in enumerate(categories):
                percentage = amount / total_mix * 100
                if amount:
                    segment = (
                        ui.element("span")
                        .classes(f"tk-token-mix-segment tk-mix-{index}")
                        .style(f"width:{percentage:.4f}%")
                    )
                    segment.props(
                        f'title="{name}: {format_tokens(amount)} ({percentage:.1f}%)" '
                        f'data-tooltip="{name}: {format_tokens(amount)} ({percentage:.1f}%)"'
                    )
        with ui.element("div").classes("tk-token-mix-grid mt-4"):
            for index, (name, amount) in enumerate(categories):
                percentage = amount / total_mix * 100
                with ui.element("div").classes("tk-token-mix-item"):
                    ui.element("span").classes(f"tk-token-mix-swatch tk-mix-{index}").props(
                        f'title="{name}: {percentage:.1f}%"'
                    )
                    with ui.column().classes("gap-0 tk-token-mix-copy"):
                        ui.label(name).classes("tk-token-mix-label")
                        with ui.row().classes("items-center gap-2 tk-token-mix-values"):
                            ui.label(format_tokens(amount)).classes("tk-token-mix-amount")
                            ui.label(f"{percentage:.1f}%").classes("tk-token-mix-percentage")


def _rolling_average(values: list[float | None], window: int) -> list[float | None]:
    if window <= 1:
        return values
    averaged: list[float | None] = []
    for index, value in enumerate(values):
        if value is None:
            averaged.append(None)
            continue
        start = max(0, index - window + 1)
        segment = [item for item in values[start : index + 1] if item is not None]
        averaged.append(sum(segment) / len(segment))
    return averaged


def _usage_chart_options(
    usage_data: list[UsageOverTime],
    metric: str,
    smoothing: int,
    newest_first: bool,
    provider: str,
    period_start: date | None = None,
    period_end: date | None = None,
) -> dict[str, Any]:
    usage_by_date = {usage.date: usage for usage in usage_data}
    if period_start is not None:
        first_date = period_start
    elif usage_by_date:
        first_date = min(usage_by_date)
    else:
        return {}
    if period_end is not None:
        last_date = period_end
    elif usage_by_date:
        last_date = max(usage_by_date)
    else:
        return {}
    dates = [first_date + timedelta(days=index) for index in range((last_date - first_date).days + 1)]
    if newest_first:
        dates.reverse()
    model_totals: dict[str, float] = defaultdict(float)
    model_provider_totals: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    for usage in usage_data:
        if metric == "cost":
            values = usage.by_model_cost if provider == "All" else usage.by_provider_model_cost.get(provider, {})
        else:
            values = usage.by_model if provider == "All" else usage.by_provider_model.get(provider, {})
        for model, value in values.items():
            model_totals[model] += value
        if provider == "All":
            provider_values = usage.by_provider_model_cost if metric == "cost" else usage.by_provider_model
            for provider_name, provider_models in provider_values.items():
                for model, value in provider_models.items():
                    model_provider_totals[model][provider_name] += float(value)

    models = [model for model, _ in sorted(model_totals.items(), key=lambda item: item[1], reverse=True)[:8]]
    series = []
    for model in models:
        points: list[list[object]] = []
        for day in dates:
            usage = usage_by_date.get(day)
            if usage is None:
                points.append([day.isoformat(), 0.0])
                continue
            if metric == "cost":
                by_model = usage.by_model_cost if provider == "All" else usage.by_provider_model_cost.get(provider, {})
            else:
                by_model = usage.by_model if provider == "All" else usage.by_provider_model.get(provider, {})
            value = float(by_model.get(model, 0))
            points.append([day.isoformat(), value])
        raw_values = [float(point[1]) for point in points]
        if smoothing > 1:
            averaged = _rolling_average(
                list(reversed(raw_values)) if newest_first else raw_values,
                smoothing,
            )
            if newest_first:
                averaged = list(reversed(averaged))
            points = [[point[0], value] for point, value in zip(points, averaged, strict=True)]
        series.append(
            {
                "name": model,
                "type": "line",
                "stack": "usage",
                "stackStrategy": "positive",
                "smooth": 0.35,
                "showSymbol": False,
                "lineStyle": {"width": 1.5},
                "areaStyle": {"opacity": 0.35, "origin": "start"},
                "data": points,
                "itemStyle": {
                    "color": (
                        agent_color(provider)
                        if provider != "All"
                        else agent_color(
                            max(model_provider_totals[model].items(), key=lambda item: item[1])[0]
                            if model_provider_totals[model]
                            else "Other"
                        )
                    )
                },
            }
        )

    if not series:
        return {}
    return {
        "color": CHART_COLORS,
        "animationDuration": 250,
        "tooltip": {
            "trigger": "axis",
            ":formatter": echart_tooltip_formatter(metric, preserve_series_order=True),
        },
        "legend": {
            "type": "scroll",
            "data": models,
            "bottom": 0,
            "textStyle": {"color": CHART_DARK_TEXT_MUTED, "fontSize": 10},
        },
        "grid": {"left": 52, "right": 16, "top": 20, "bottom": 46},
        "xAxis": {
            "type": "time",
            "boundaryGap": False,
            "axisLabel": {"hideOverlap": True, "color": CHART_DARK_TEXT_MUTED, "fontSize": 10},
            "axisLine": {"lineStyle": {"color": CHART_DARK_AXIS_LINE, "opacity": 0.25}},
        },
        "yAxis": {
            "type": "value",
            "axisLabel": {
                "color": CHART_DARK_TEXT_MUTED,
                "fontSize": 10,
                ":formatter": echart_number_formatter(metric),
            },
            "splitLine": {"lineStyle": {"color": CHART_DARK_SPLIT_LINE, "width": 1, "opacity": 0.28}},
        },
        "series": series,
    }


def _token_total(breakdown: Any) -> int:
    return breakdown.input + breakdown.output + breakdown.cache_read + breakdown.cache_write + breakdown.reasoning


def render_user_profile(
    username: str,
    current_user: object,
    period: str,
    metric: str,
    profile_service: UserProfileService,
    leaderboard_service: LeaderboardService,
    period_start: date | None = None,
    period_end: date | None = None,
) -> None:
    profile = profile_service.get_user_profile(username, period=period)
    if profile is None:
        ui.label(f"User '{username}' not found").classes("text-2xl font-bold mt-8 text-center")
        return

    all_time_profile = (
        profile if period == "all" else profile_service.get_user_profile(username, period="all") or profile
    )
    all_contributions = profile_service.get_user_contributions(username, period="all")
    contributions = (
        profile_service.get_user_contributions(username, period=period)
        if period.startswith("custom:")
        else all_contributions
    )
    usage_data = profile_service.get_user_usage_over_time(username, period=period)
    token_mix = profile_service.get_user_token_mix(username, period=period)
    rank = leaderboard_service.get_user_rank(username, period="all")
    selected_period_label = (
        PERIOD_OPTIONS["custom"] if period.startswith("custom:") else PERIOD_OPTIONS.get(period, PERIOD_OPTIONS["all"])
    )
    today = date.today()
    year_start = today - timedelta(days=364)
    active_days_1y = len(
        {
            contribution_date
            for contribution_date, tokens, _, messages in all_contributions
            if year_start <= contribution_date <= today and (tokens > 0 or messages > 0)
        }
    )
    profile_url = f"{str(ui.context.client.request.base_url).rstrip('/')}/u/{username}"

    page_header(current_user)
    with ui.element("div").classes("tk-profile-page"):
        with ui.element("section").classes("tk-profile-header"):
            with ui.row().classes("tk-profile-hero w-full items-center justify-between gap-4"):
                with ui.row().classes("items-center gap-4"):
                    avatar = user_avatar(profile.avatar_url, profile.username, size="lg")
                    if avatar is not None and profile.avatar_url:
                        avatar.classes(remove="rounded-full").classes(add="rounded-xl")
                    with ui.column().classes("gap-1"):
                        ui.label(f"@{profile.username}").classes("tk-profile-name")
                        with ui.row().classes("items-center gap-2 flex-wrap tk-profile-meta"):
                            if rank:
                                ui.label(f"All-time rank  #{rank}").classes("tk-rank-badge")
                            if all_time_profile.first_submission_at:
                                ui.label(f"Joined {all_time_profile.first_submission_at.strftime('%b %Y')}")
                            if all_time_profile.last_submission_at:
                                ui.label(
                                    f"Updated {all_time_profile.last_submission_at.strftime('%m/%d/%Y, %I:%M %p')}"
                                )

                with ui.row().classes("tk-profile-actions items-center gap-2"):
                    with ui.dialog() as embed_dialog, ui.card().classes("min-w-80 max-w-lg p-5"):
                        ui.label("Embed profile").classes("text-xl font-bold")
                        ui.label("Add a link to this public usage profile.").classes("tk-muted mb-3")
                        ui.textarea("Profile URL", value=profile_url).props("readonly autogrow")
                        ui.button("Copy URL", icon="content_copy", on_click=lambda: _copy_text(profile_url)).props(
                            "outline"
                        )
                    ui.button("Embed", icon="code", on_click=embed_dialog.open).props("unelevated").classes(
                        "tk-embed-button"
                    )
                    ui.button("Share", icon="share", on_click=_copy_current_url).classes("tk-button-secondary").props(
                        "outline"
                    )
                    ui.link("GitHub", f"https://github.com/{profile.username}").props(
                        'target="_blank" rel="noopener noreferrer"'
                    ).classes("q-btn q-btn-item non-selectable no-outline row inline items-center q-btn--outline")

            with ui.element("div").classes("tk-profile-summary"):
                _render_metric("All-time tokens", format_tokens(all_time_profile.total_tokens))
                _render_metric("All-time cost", format_cost(all_time_profile.total_cost))
                _render_metric("Active days (1y)", str(active_days_1y))
                _render_metric("All submissions", str(all_time_profile.submission_count))

        with ui.row().classes("tk-profile-controls"):
            with ui.tabs().classes("tk-profile-tabs") as profile_tabs:
                ui.tab("Usage")
                ui.tab("Models")
            with ui.row().classes("tk-period-tabs"):
                for option, label in PERIOD_OPTIONS.items():
                    if option == "all":
                        target = f"/u/{username}?metric=tokens"
                    elif option == "custom":
                        custom_start = (
                            period_start.isoformat() if period_start else (today - timedelta(days=29)).isoformat()
                        )
                        custom_end = period_end.isoformat() if period_end else today.isoformat()
                        target = f"/u/{username}?period=custom&from={custom_start}&to={custom_end}&metric=tokens"
                    else:
                        target = f"/u/{username}?period={option}&metric=tokens"
                    button_classes = "tk-period-button"
                    if option == period or (option == "custom" and period.startswith("custom:")):
                        button_classes += " tk-period-button--active"
                    ui.button(label, on_click=lambda url=target: ui.navigate.to(url)).classes(button_classes).props(
                        "flat dense no-caps"
                    )

        if period.startswith("custom:"):
            custom_start = period_start.isoformat() if period_start else today.isoformat()
            custom_end = period_end.isoformat() if period_end else today.isoformat()
            with ui.row().classes("w-full items-end justify-end gap-2 mb-4 flex-wrap"):
                ui.input("Start date", value=custom_start).props("type=date dense outlined").classes(
                    "w-40 tk-control"
                ).on(
                    "change",
                    lambda e: ui.navigate.to(
                        f"/u/{username}?period=custom&from={e.value}&to={custom_end}&metric={metric}"
                    ),
                )
                ui.input("End date", value=custom_end).props("type=date dense outlined").classes("w-40 tk-control").on(
                    "change",
                    lambda e: ui.navigate.to(
                        f"/u/{username}?period=custom&from={custom_start}&to={e.value}&metric={metric}"
                    ),
                )

        with ui.tab_panels(profile_tabs, value="Usage").classes("w-full"):
            with ui.tab_panel("Usage").classes("p-0"), ui.element("div").classes("tk-profile-grid"):
                with ui.element("section").classes("tk-profile-panel tk-contribution-panel"):
                    with ui.row().classes("w-full items-center justify-between gap-3 flex-wrap"):
                        ui.label("Contributions").classes("tk-panel-title")
                        date_range = ui.select(HEATMAP_RANGES, value="year", label="Range").props("dense outlined")
                    ui.label("Daily contribution density across the selected range.").classes(
                        "tk-panel-description mt-1"
                    )
                    with ui.row().classes("w-full items-center justify-between gap-3 mt-2 flex-wrap"):
                        ui.label(f"{active_days_1y} active days in the latest year").classes("text-sm font-medium")
                        if contributions:
                            range_start = max(year_start, min(item[0] for item in contributions))
                        else:
                            range_start = year_start
                        ui.label(f"{range_start:%b %d, %Y} - {today:%b %d, %Y}").classes("text-sm tk-muted")
                    with ui.row().classes("items-center gap-2 mt-2"):
                        color_select = ui.select(HEATMAP_COLOR_OPTIONS, value="Blue", label="Color").props(
                            "dense outlined"
                        )
                    with ui.element("div").classes("tk-calendar-scroll") as calendar_host:
                        pass
                    with ui.row().classes("tk-heatmap-legend w-full"):
                        ui.label("Low")
                        with ui.row().classes("tk-heatmap-swatches"):
                            for level in range(5):
                                ui.element("span").classes(f"tk-heatmap-swatch tk-heatmap-level-{level}")
                        ui.label("High")

                with ui.element("section").classes("tk-profile-panel tk-day-panel"):
                    ui.label("Day Breakdown").classes("tk-panel-title")
                    with ui.element("div").classes("mt-1") as day_breakdown_host:
                        pass

                with ui.element("div").classes("tk-usage-stack"):
                    with ui.element("section").classes("tk-profile-panel tk-usage-panel"):
                        with ui.row().classes("w-full items-start justify-between gap-3"):
                            with ui.column().classes("gap-1"):
                                ui.label("Usage over time").classes("tk-panel-title")
                                ui.label(
                                    f"Model activity for {selected_period_label.lower()}, grouped by model."
                                ).classes("tk-panel-description")
                            with ui.column().classes("items-end gap-0"):
                                range_metric_label = ui.label("Range total tokens").classes("tk-profile-meta")
                                range_metric_value = ui.label(format_tokens(profile.total_tokens)).classes(
                                    "text-xl font-bold"
                                )
                        with ui.row().classes("tk-chart-controls w-full"):
                            metric_toggle = (
                                ui.toggle({"tokens": "Tokens", "cost": "Cost"}, value=metric)
                                .props("dense unelevated")
                                .classes("tk-chart-mode")
                            )
                            smoothing_select = (
                                ui.select(
                                    {"1": "Daily", "7": "7d average", "30": "30d average"},
                                    value="1",
                                    label="Display",
                                )
                                .props("dense outlined")
                                .classes("tk-chart-control tk-chart-control--display")
                            )
                            provider_options = {"All": "All"}
                            providers = {provider for usage in usage_data for provider in usage.by_provider_model}
                            for provider in sorted(providers):
                                provider_options[provider] = provider
                            provider_select = (
                                ui.select(provider_options, value="All", label="Provider")
                                .props("dense outlined")
                                .classes("tk-chart-control tk-chart-control--provider")
                            )
                            newest_checkbox = ui.checkbox("Newest first", value=False).classes(
                                "tk-chart-control--newest"
                            )
                        with ui.element("div").classes("w-full") as chart_host:
                            pass
                        with (
                            ui.element("q-intersection").props("once") as below_fold_intersection,
                            below_fold_intersection.add_slot("hidden"),
                        ):
                            ui.element("div").classes("tk-intersection-spacer")
                    with ui.element("div").classes("w-full") as usage_below_fold_host:
                        pass
                    _render_token_mix(token_mix)

            with ui.tab_panel("Models").classes("p-0"), ui.element("section").classes("tk-profile-panel w-full"):
                ui.label("Model usage").classes("tk-panel-title")
                ui.label(f"Model totals for {selected_period_label.lower()}.").classes("tk-panel-description mt-1 mb-3")
                model_rows = _model_rows(usage_data)
                if model_rows:
                    with data_table(
                        columns=[
                            {"name": "model", "label": "Model", "field": "model", "align": "left"},
                            {"name": "tokens", "label": "Tokens", "field": "tokens", "align": "right"},
                            {"name": "cost", "label": "Cost", "field": "cost", "align": "right"},
                            {"name": "share", "label": "Share", "field": "share", "align": "right"},
                        ],
                        rows=model_rows,
                        row_key="model",
                    ):
                        pass
                else:
                    ui.label("No model usage data available").classes("tk-muted")

        with ui.element("div").classes("w-full") as device_host:
            pass

    selected_day = {"value": today}
    calendar_grid_ref: dict[str, Any] = {}

    def render_day_breakdown(day: date) -> None:
        selected_day["value"] = day
        day_breakdown_host.clear()
        daily_details = profile_service.get_user_daily_details(username, day)
        totals = [
            sum(getattr(detail.token_breakdown, field) for detail in daily_details)
            for field in ("input", "output", "cache_read", "cache_write", "reasoning")
        ]
        tokens = sum(detail.totals.tokens for detail in daily_details)
        cost = sum(detail.totals.cost for detail in daily_details)
        messages = sum(detail.totals.messages for detail in daily_details)
        with day_breakdown_host:
            ui.label(day.strftime("%A, %B %d, %Y")).classes("text-lg font-semibold mt-1")
            with ui.element("div").classes("tk-breakdown-metrics"):
                _render_breakdown_metric("Total tokens", format_tokens(tokens))
                _render_breakdown_metric("Cost", format_cost(cost))
                _render_breakdown_metric("Messages", f"{messages:,}")
            with ui.row().classes("w-full items-start gap-6 mt-3 flex-wrap"):
                with ui.column().classes("gap-1"):
                    ui.label("Token categories").classes("text-sm font-semibold")
                    for label, amount in zip(
                        ("Input", "Output", "Cache read", "Cache write", "Reasoning"), totals, strict=True
                    ):
                        with ui.row().classes("w-full justify-between gap-6 text-sm"):
                            ui.label(label).classes("tk-muted")
                            ui.label(format_tokens(amount))
                source_rows: dict[tuple[str, str], dict[str, int | float]] = {}
                for detail in daily_details:
                    for source in detail.clients:
                        key = (source.client, source.model_id)
                        values = source_rows.setdefault(key, {"tokens": 0, "cost": 0.0})
                        values["tokens"] = int(values["tokens"]) + _token_total(source.tokens)
                        values["cost"] = float(values["cost"]) + source.cost
                with ui.column().classes("gap-1"):
                    ui.label("Clients and models").classes("text-sm font-semibold")
                    if source_rows:
                        for (client, model), values in sorted(
                            source_rows.items(), key=lambda item: int(item[1]["tokens"]), reverse=True
                        )[:6]:
                            ui.label(
                                f"{client} · {model}  {format_tokens(int(values['tokens']))} · "
                                f"{format_cost(float(values['cost']))}"
                            ).classes("text-sm tk-muted")
                    else:
                        ui.label("No client or model detail was recorded for this day.").classes("text-sm tk-muted")
        render_calendar()

    def render_calendar() -> None:
        calendar_host.clear()
        range_key = "year"
        if date_range is not None:
            range_key = date_range.value
        range_days = {"3m": 90, "6m": 182, "year": 365}
        if range_key == "all" and contributions:
            range_start = min(item[0] for item in contributions)
        else:
            range_start = today - timedelta(days=range_days.get(range_key, 365) - 1)
        first_day = range_start - timedelta(days=range_start.weekday())
        week_count = (today - first_day).days // 7 + 1
        calendar_days = [first_day + timedelta(days=index) for index in range(week_count * 7)]
        values_by_day = {item[0]: item[1] for item in contributions}
        max_tokens = max(values_by_day.values(), default=0)
        palette_name = color_select.value if color_select is not None else "Blue"
        palette_name = palette_name if palette_name in HEATMAP_COLORS else "Blue"
        with calendar_host:
            month_row = ui.element("div").classes("tk-calendar-month-row")
            month_row.style(f"--calendar-weeks:{week_count}")
            with month_row:
                month_marks: dict[int, str] = {}
                for week_index in range(week_count):
                    week_days = calendar_days[week_index * 7 : week_index * 7 + 7]
                    month_start = next((day for day in week_days if day.day == 1 and day >= range_start), None)
                    if month_start:
                        month_marks[week_index] = month_start.strftime("%b")
                for week_index in range(week_count):
                    month_label = month_marks.get(week_index, "")
                    month = ui.label(month_label).classes("tk-calendar-month")
                    month.props(f'style="grid-column:{week_index + 1}"')
            with ui.element("div").classes("tk-calendar-body"):
                with ui.element("div").classes("tk-calendar-weekdays"):
                    for label in ("Mon", "", "Wed", "", "Fri", "", ""):
                        ui.label(label)
                grid_classes = f"tk-heatmap-grid tk-heatmap--{palette_name.lower()}"
                with ui.element("div").classes(grid_classes) as calendar_grid:
                    calendar_grid.style(f"--calendar-weeks:{week_count}")
                    calendar_grid_ref["element"] = calendar_grid
                    for day in calendar_days:
                        if day < range_start or day > today:
                            ui.element("span").classes("tk-calendar-empty")
                            continue
                        amount = values_by_day.get(day, 0)
                        level = (
                            0
                            if amount <= 0 or max_tokens <= 0
                            else min(4, max(1, (amount * 4 + max_tokens - 1) // max_tokens))
                        )
                        label = f"{day:%b %d, %Y}: {format_tokens(amount)}"
                        cell = ui.button(on_click=lambda _, selected=day: render_day_breakdown(selected)).props(
                            "flat dense unelevated"
                        )
                        cell.classes("tk-calendar-cell")
                        if day == selected_day["value"]:
                            cell.classes(add="tk-calendar-cell--selected")
                        cell.props(f'data-level="{level}" aria-label="{label}" title="{label}" data-tooltip="{label}"')
                        cell.classes(f"tk-calendar-cell tk-calendar-level-{level}")

    def update_chart(_: Any = None) -> None:
        chart_host.clear()
        metric = metric_toggle.value
        smoothing = int(smoothing_select.value)
        period_start, period_end = profile_service._parse_period(period)
        options = _usage_chart_options(
            usage_data,
            metric,
            smoothing,
            newest_checkbox.value,
            provider_select.value,
            period_start,
            period_end,
        )
        range_total = (
            sum(usage.total_cost for usage in usage_data)
            if metric == "cost"
            else sum(usage.total_tokens for usage in usage_data)
        )
        range_metric_label.text = f"Range total {metric}"
        range_metric_value.text = format_cost(range_total) if metric == "cost" else format_tokens(int(range_total))
        if not options:
            with chart_host:
                ui.label("No usage data available").classes("tk-muted py-12")
            return
        with chart_host:
            ui.echart(options).classes("tk-chart")

    below_fold_loaded = False

    def load_below_fold() -> None:
        nonlocal below_fold_loaded
        if below_fold_loaded:
            return
        below_fold_loaded = True

        usage_details = profile_service.get_user_usage_details(username)
        all_usage_data = (
            usage_data if period == "all" else profile_service.get_user_usage_over_time(username, period="all")
        )
        favorite_model = _favorite_model(all_usage_data, year_start)
        with usage_below_fold_host, ui.element("section").classes("tk-profile-panel w-full"):
            ui.label("Usage details").classes("tk-panel-title")
            ui.label("Scope is shown for each fact.").classes("tk-panel-description mt-1")
            with ui.element("div").classes("tk-fact-grid"):
                _render_fact("Favorite model (1y)", favorite_model or "Not reported")
                _render_fact(
                    "Sessions (all-time)",
                    f"{usage_details.session_count:,}" if usage_details.session_count else "Not reported",
                )
                _render_fact("Models", str(len(usage_details.models)))
            if usage_details.providers:
                with ui.row().classes("items-center gap-2 mt-3 flex-wrap"):
                    ui.label("Providers (latest)").classes("tk-muted text-sm")
                    for provider in usage_details.providers:
                        ui.label(provider).classes("tk-surface rounded px-2 py-1 text-sm").style(
                            f"border-left:3px solid {agent_color(provider)}"
                        )
            if usage_details.mcp_servers:
                with ui.row().classes("items-center gap-2 mt-3 flex-wrap"):
                    ui.label("MCP servers (latest)").classes("tk-muted text-sm")
                    for server in usage_details.mcp_servers:
                        ui.label(server).classes("tk-surface rounded px-2 py-1 text-sm")

        devices = profile_service.get_user_devices(username, period="all")
        with device_host, ui.element("section").classes("tk-profile-panel mt-4"):
            with ui.row().classes("items-center justify-between mb-2"):
                ui.label("Devices · all-time").classes("tk-panel-title")
                ui.label("Usage by device").classes("tk-panel-description")
            if devices:
                with data_table(
                    columns=[
                        {"name": "device", "label": "Device", "field": "device", "align": "left"},
                        {"name": "tokens", "label": "Tokens", "field": "tokens", "align": "right"},
                        {"name": "cost", "label": "Cost", "field": "cost", "align": "right"},
                        {"name": "active_days", "label": "Active days", "field": "active_days", "align": "right"},
                    ],
                    rows=[
                        {
                            "device": device.device_name or "Unnamed device",
                            "tokens": format_tokens(device.total_tokens),
                            "cost": format_cost(device.total_cost),
                            "active_days": device.active_days,
                        }
                        for device in devices
                    ],
                    row_key="device",
                ):
                    pass
            else:
                ui.label("No device data available").classes("tk-muted")

    date_range.on_value_change(lambda _: render_calendar())
    color_select.on_value_change(lambda _: render_calendar())
    metric_toggle.on_value_change(update_chart)
    smoothing_select.on_value_change(update_chart)
    provider_select.on_value_change(update_chart)
    newest_checkbox.on_value_change(update_chart)
    below_fold_intersection.on(
        "visibility",
        load_below_fold,
        js_handler="(visible) => visible && emit(visible)",
    )
    render_calendar()
    render_day_breakdown(today)
    update_chart()


def _favorite_model(usage_data: list[UsageOverTime], start_day: date) -> str | None:
    totals: dict[str, int] = defaultdict(int)
    for usage in usage_data:
        if usage.date < start_day:
            continue
        for model, tokens in usage.by_model.items():
            totals[model] += tokens
    return max(totals, key=totals.__getitem__) if totals else None


def _model_rows(usage_data: list[UsageOverTime]) -> list[dict[str, str]]:
    token_totals: dict[str, int] = defaultdict(int)
    cost_totals: dict[str, float] = defaultdict(float)
    for usage in usage_data:
        for model, tokens in usage.by_model.items():
            token_totals[model] += tokens
        for model, cost in usage.by_model_cost.items():
            cost_totals[model] += cost
    total_tokens = sum(token_totals.values())
    return [
        {
            "model": model,
            "tokens": format_tokens(tokens),
            "cost": format_cost(cost_totals[model]),
            "share": f"{tokens / total_tokens * 100:.1f}%" if total_tokens else "0.0%",
        }
        for model, tokens in sorted(token_totals.items(), key=lambda item: item[1], reverse=True)
    ]


def _copy_text(value: str) -> None:
    ui.run_javascript(f"navigator.clipboard.writeText({json.dumps(value)})")
    ui.notify("Profile URL copied", type="positive")


def _copy_current_url() -> None:
    ui.run_javascript("navigator.clipboard.writeText(window.location.href)")
    ui.notify("Profile link copied", type="positive")
