from pathlib import Path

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

FAVICON_PATH = Path(__file__).parent / "static" / "favicon.ico"


def _validate_favicon_url(url: str | None) -> str | None:
    """Validate favicon URL resolves, otherwise disable custom favicon."""
    if not url:
        return None
    try:
        response = httpx2.head(url, follow_redirects=True, timeout=2.0)
        content_type = response.headers.get("content-type", "")
        if response.is_success and content_type.lower().startswith("image/"):
            return url
    except Exception:  # noqa: S110  # nosec B110
        pass
    return None


def setup_nicegui(app):
    favicon = _validate_favicon_url(app.state.settings.favicon_url) or FAVICON_PATH
    ui.run_with(
        app,
        title="Tokscale",
        favicon=favicon,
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
