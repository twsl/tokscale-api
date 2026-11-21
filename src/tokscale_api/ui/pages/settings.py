from fastapi.responses import RedirectResponse
from nicegui import ui

from tokscale_api.ui.auth import get_user_from_request
from tokscale_api.ui.components import page_header


def create_settings_page() -> None:
    @ui.page("/settings")
    def settings_page():
        request = ui.context.client.request
        user = get_user_from_request(request)
        if user is None:
            return RedirectResponse(url="/login", status_code=302)

        page_header(user)
        with ui.column().classes("w-full max-w-2xl mx-auto px-4 py-6 gap-4"):
            ui.label("Settings").classes("text-3xl font-bold")
            ui.label("Manage your Tokscale account and API access.").classes("tk-muted")
            with ui.card().classes("w-full p-5 gap-2"):
                ui.label("Account").classes("text-xl font-bold")
                ui.label(f"Signed in as @{user['username']}").classes("tk-muted")
                if user.get("avatar_url"):
                    ui.image(user["avatar_url"]).classes("w-16 h-16 rounded-full")
                ui.link("View public profile", f"/u/{user['username']}").classes("mt-2")
            with ui.card().classes("w-full p-5 gap-2"):
                ui.label("API access").classes("text-xl font-bold")
                ui.label("Your API token is active for CLI submissions.").classes("tk-muted")
                ui.button(
                    "Validate API token",
                    icon="verified",
                    on_click=lambda: ui.navigate.to("/api/auth/token"),
                ).classes("tk-button-secondary").props("outline")
            ui.button(
                "Sign out",
                icon="logout",
                on_click=lambda: ui.run_javascript(
                    "fetch('/api/auth/logout', {method: 'POST'}).then(() => window.location.assign('/login'))"
                ),
            ).classes("tk-button-danger").props("outline")
