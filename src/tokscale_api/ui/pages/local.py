from nicegui import ui

from tokscale_api.ui.components import format_cost, format_tokens
from tokscale_api.ui.data_validation import parse_contribution_data


def create_local_page() -> None:
    @ui.page("/local")
    def local_page() -> None:
        ui.label("Local viewer").classes("text-3xl font-bold")
        ui.label("Inspect a Tokscale export in your browser without submitting it.").classes("tk-muted mb-4")

        with ui.card().classes("w-full p-4 mb-4"):
            input_field = ui.textarea(
                label="Token contribution JSON",
                placeholder='Paste an export containing "meta", "summary", "years", and "contributions".',
            ).classes("w-full font-mono")
            status = ui.label().classes("text-sm")
            output = ui.column().classes("w-full gap-4")

            def render() -> None:
                data, error = parse_contribution_data(input_field.value or "")
                output.clear()
                if error:
                    status.text = error
                    status.classes("text-red-500", remove="text-green-500")
                    return
                if data is None:
                    return
                status.text = "Valid contribution data"
                status.classes("text-green-500", remove="text-red-500")
                with output:
                    with ui.element("div").classes("grid grid-cols-2 md:grid-cols-4 w-full gap-3"):
                        for label, value, icon in (
                            ("Tokens", format_tokens(data.summary.total_tokens), "token"),
                            ("Cost", format_cost(data.summary.total_cost), "attach_money"),
                            ("Days", str(data.summary.total_days), "calendar_today"),
                            ("Models", str(len(data.summary.models)), "hub"),
                        ):
                            from tokscale_api.ui.components import stat_card

                            stat_card(label, value, icon, "w-full")
                    ui.label("Contributions").classes("text-xl font-bold")
                    dates = [contribution.date.isoformat() for contribution in data.contributions]
                    values = [contribution.totals.tokens for contribution in data.contributions]
                    if not values:
                        ui.label("No contribution days in this export.").classes("tk-muted")
                        return
                    with ui.card().classes("w-full p-4"):
                        ui.echart(
                            {
                                "tooltip": {"trigger": "axis"},
                                "grid": {"left": 48, "right": 16, "top": 16, "bottom": 32},
                                "xAxis": {"type": "category", "data": dates, "axisLabel": {"hideOverlap": True}},
                                "yAxis": {"type": "value", "axisLabel": {"hideOverlap": True}},
                                "series": [
                                    {
                                        "name": "Tokens",
                                        "type": "bar",
                                        "data": values,
                                        "itemStyle": {"color": "var(--chart-2)"},
                                    }
                                ],
                            }
                        ).style("height: 280px")

            ui.button("Render", icon="visibility", on_click=render).props("color=primary")
