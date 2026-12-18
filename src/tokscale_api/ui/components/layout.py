from pathlib import Path

from nicegui import ui

from tokscale_api.ui.theme import NICEGUI_BRAND_COLORS

THEME_COOKIE = "tk_theme"
LOGO_PATH = Path(__file__).parent.parent / "static" / "logo.png"


def _username(user: object) -> str | None:
    value = user.get("username") if isinstance(user, dict) else getattr(user, "username", None)
    return str(value) if value else None


def page_header(user: object | None = None):
    ui.colors(**NICEGUI_BRAND_COLORS)
    username = _username(user) if user else None
    settings = ui.context.client.request.app.state.settings
    show_leaderboard = settings.can_view_leaderboard(username)
    home_target = "/leaderboard" if show_leaderboard else f"/u/{username}" if username else "/login"
    with ui.header().classes("tk-header items-center justify-between px-4 py-2"):
        with ui.link(target=home_target).classes("no-underline flex items-center gap-2"):
            ui.image(LOGO_PATH).props('alt="" no-spinner no-transition').classes("w-8 h-8 rounded-md")
            ui.label("Tokscale").classes("text-2xl font-bold")
        with ui.row().classes("items-center gap-4"):
            if show_leaderboard:
                ui.link("Leaderboard", "/leaderboard").classes("no-underline")
            if username:
                with ui.link(target=f"/u/{username}").classes("no-underline"):
                    ui.label(f"@{username}")
            else:
                ui.link("Login", "/login").classes("no-underline")
            # Cookie (not localStorage) so the server renders the saved theme without a flash.
            stored = ui.context.client.request.cookies.get(THEME_COOKIE)
            dark = ui.dark_mode(stored != "light")
            dark.on_value_change(
                lambda e: ui.run_javascript(
                    f"document.cookie = '{THEME_COOKIE}={'dark' if e.value else 'light'};"
                    " path=/; max-age=31536000; SameSite=Lax'"
                )
            )
            ui.button(icon="dark_mode", on_click=dark.toggle).props("flat round dense").classes("tk-theme-toggle")
            if username:
                ui.button(
                    icon="logout",
                    on_click=lambda: ui.run_javascript(
                        "fetch('/api/auth/logout', {method: 'POST'}).then(() => window.location.assign('/login'))"
                    ),
                ).props('flat round dense aria-label="Sign out"').classes("tk-header-icon").tooltip("Sign out")


def page_layout(title: str, user: object | None = None):
    page_header(user)
    ui.label(title).classes("text-3xl font-bold mt-4 mb-6")


def stat_card(label: str, value: str, icon: str | None = None, classes: str = ""):
    with ui.card().classes(f"p-3 min-w-32 {classes}"):
        if icon:
            ui.icon(icon).classes("text-xl mb-1")
        ui.label(label).classes("text-sm tk-muted")
        ui.label(value).classes("text-xl font-bold")


def data_table(columns: list[dict[str, object]], rows: list[dict[str, object]], row_key: str):
    table = ui.table(columns=columns, rows=rows, row_key=row_key)
    table.classes("tk-data-table w-full text-sm")
    table.props("flat dense")
    return table


def user_avatar(avatar_url: str | None, username: str, size: str = "md"):
    size_map = {"sm": "w-8 h-8", "md": "w-12 h-12", "lg": "w-16 h-16"}
    size_class = size_map.get(size, "w-12 h-12")
    if avatar_url:
        return ui.image(avatar_url).classes(f"{size_class} rounded-full")
    else:
        with ui.element("div").classes(f"{size_class} rounded-full tk-surface flex items-center justify-center"):
            ui.label(username[0].upper() if username else "?").classes("text-xl font-bold tk-muted")
