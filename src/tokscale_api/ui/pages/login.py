from nicegui import core, ui

from tokscale_api.ui.components import page_header


def create_login_page() -> None:
    @ui.page("/login")
    def login_page():
        page_header()

        with (
            ui.column().classes("w-full min-h-screen items-center justify-center gap-2 px-4"),
            ui.card().classes("w-full max-w-sm items-center text-center gap-2 p-8"),
        ):
            ui.label("Login").classes("text-3xl font-bold mb-2")

            # create_app() requires OAuth (raises RuntimeError at startup) unless
            # settings.require_oauth is False, so oauth_service is None here only
            # when OAuth has been intentionally disabled.
            oauth_service = getattr(core.app.state, "oauth_service", None)
            if oauth_service is not None:
                provider_name = getattr(core.app.state, "oauth_provider_name", "OAuth")
                ui.label(f"Sign in with {provider_name} to continue.").classes("tk-muted mb-2")
                ui.button(f"Sign in with {provider_name}", on_click=lambda: ui.navigate.to("/oauth/login"))
            else:
                ui.label("OAuth sign-in is not configured.").classes("tk-muted")
