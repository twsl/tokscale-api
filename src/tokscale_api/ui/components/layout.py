from nicegui import ui

from tokscale_api.ui.theme import NICEGUI_BRAND_COLORS


def _username(user: object) -> str | None:
    value = user.get("username") if isinstance(user, dict) else getattr(user, "username", None)
    return str(value) if value else None


def format_tokens(tokens: int) -> str:
    if tokens >= 1_000_000_000_000:
        return f"{tokens / 1_000_000_000_000:.2f}T"
    elif tokens >= 1_000_000_000:
        return f"{tokens / 1_000_000_000:.2f}B"
    elif tokens >= 1_000_000:
        return f"{tokens / 1_000_000:.2f}M"
    elif tokens >= 1_000:
        return f"{tokens / 1_000:.2f}K"
    return str(tokens)


def format_cost(cost: float) -> str:
    if cost >= 1_000_000:
        return f"${cost / 1_000_000:.2f}M"
    elif cost >= 1_000:
        return f"${cost / 1_000:.2f}K"
    return f"${cost:.2f}"


def page_header(user: object | None = None):
    ui.colors(**NICEGUI_BRAND_COLORS)
    username = _username(user) if user else None
    settings = ui.context.client.request.app.state.settings
    show_leaderboard = settings.can_view_leaderboard(username)
    home_target = "/leaderboard" if show_leaderboard else f"/u/{username}" if username else "/login"
    with ui.header().classes("tk-header items-center justify-between px-4 py-2"):
        with ui.link(target=home_target).classes("no-underline"):
            ui.label("Tokscale").classes("text-2xl font-bold")
        with ui.row().classes("items-center gap-4"):
            if show_leaderboard:
                ui.link("Leaderboard", "/leaderboard").classes("no-underline")
            if username:
                with ui.link(target=f"/u/{username}").classes("no-underline"):
                    ui.label(f"@{username}")
            else:
                ui.link("Login", "/login").classes("no-underline")
            dark = ui.dark_mode(True)
            ui.button(icon="dark_mode", on_click=dark.toggle).props("flat round dense").classes("tk-theme-toggle")


def page_layout(title: str, user: object | None = None):
    page_header(user)
    ui.label(title).classes("text-3xl font-bold mt-4 mb-6")


def stat_card(label: str, value: str, icon: str | None = None, classes: str = ""):
    with ui.card().classes(f"p-3 min-w-32 {classes}"):
        if icon:
            ui.icon(icon).classes("text-xl mb-1")
        ui.label(label).classes("text-sm tk-muted")
        ui.label(value).classes("text-xl font-bold")


def user_avatar(avatar_url: str | None, username: str, size: str = "md"):
    size_map = {"sm": "w-8 h-8", "md": "w-12 h-12", "lg": "w-16 h-16"}
    size_class = size_map.get(size, "w-12 h-12")
    if avatar_url:
        return ui.image(avatar_url).classes(f"{size_class} rounded-full")
    else:
        with ui.element("div").classes(f"{size_class} rounded-full tk-surface flex items-center justify-center"):
            ui.label(username[0].upper() if username else "?").classes("text-xl font-bold tk-muted")
