import httpx2
from nicegui import core, ui

from tokscale_api.ui.pages import (
    create_device_page,
    create_home_page,
    create_leaderboard_page,
    create_local_page,
    create_login_page,
    create_profile_page,
    create_settings_page,
    create_user_profile_page,
)
from tokscale_api.ui.theme import inject_theme

DEFAULT_FAVICON = "https://tokscale.ai/favicon.ico"


def _validate_favicon_url(url: str) -> str:
    """Validate favicon URL resolves, otherwise return default."""
    try:
        response = httpx2.head(url, follow_redirects=True, timeout=2.0)
        if response.is_success:
            return url
    except Exception:  # noqa: S110  # nosec B110
        pass
    return DEFAULT_FAVICON


def setup_nicegui(app):
    favicon_url = _validate_favicon_url(app.state.settings.favicon_url)
    ui.run_with(
        app,
        title="Tokscale",
        favicon=favicon_url,
        dark=True,
        language="en-US",
    )
    inject_theme()

    # Copy app state to NiceGUI's global app instance for access in page handlers
    # Starlette's State object stores attributes in _state dict
    if hasattr(app.state, "_state"):
        for key, value in app.state._state.items():
            setattr(core.app.state, key, value)

    create_home_page()
    create_login_page()
    create_device_page()
    create_leaderboard_page()
    create_local_page()
    create_profile_page()
    create_settings_page()
    create_user_profile_page()
