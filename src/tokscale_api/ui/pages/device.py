from typing import Annotated

from fastapi import Query
from nicegui import ui

from tokscale_api.core import AuthenticationError, AuthService, DeviceCodeError, OAuthService, UserIdentity
from tokscale_api.ui.auth import get_token_from_request
from tokscale_api.ui.components import page_header


def create_device_page():
    @ui.page("/device")
    def device_page(user_code: Annotated[str | None, Query(alias="user_code")] = None):
        request = ui.context.client.request
        auth_service: AuthService = request.app.state.auth_service
        oauth_service: OAuthService | None = getattr(request.app.state, "oauth_service", None)

        token = get_token_from_request(request)
        current_user: UserIdentity | None = None
        if token is not None:
            try:
                current_user = auth_service.authenticate_token(token)
            except AuthenticationError:
                current_user = None

        page_header(current_user)

        with (
            ui.column().classes("w-full min-h-screen items-center justify-center gap-2 px-4"),
            ui.card().classes("w-full max-w-sm items-center text-center gap-2 p-8"),
        ):
            ui.label("Authorize Device").classes("text-3xl font-bold mb-2")
            ui.label("Enter the code shown by the Tokscale CLI.").classes("tk-muted mb-2")

            if current_user is not None:
                # Already authenticated via an existing OAuth session cookie: go straight to code input.
                ui.label(f"Signed in as @{_display_username(current_user)}.").classes("mb-2 tk-muted")
            elif oauth_service is not None:
                provider_name = getattr(request.app.state, "oauth_provider_name", "OAuth")
                ui.label(f"Sign in with {provider_name}:").classes("mb-2")
                ui.button(f"Sign in with {provider_name}", on_click=lambda: ui.navigate.to("/oauth/login")).classes(
                    "mb-2"
                )
                ui.label("Or enter the device code:").classes("mb-2")
            else:
                ui.label("Or run: bunx tokscale login").classes("font-mono tk-surface p-2 rounded mb-2")

            code_input = (
                ui.input("Device code", value=_format_user_code(user_code or ""))
                .props("outlined autofocus")
                .classes("w-80 max-w-full uppercase")
            )
            status = ui.label().classes("tk-status tk-status--error mt-4")

            def submit_code() -> None:
                normalized_code = _format_user_code(code_input.value or "")
                code_input.value = normalized_code
                if not normalized_code:
                    status.text = "Enter the device code from your CLI."
                    return

                if current_user is not None:
                    authorization = auth_service.device_authorizations.get_by_user_code(normalized_code)
                    if authorization is None:
                        status.text = "Invalid or expired user code"
                        return
                    try:
                        auth_service.approve_device_authorization(authorization.device_code, current_user)
                    except DeviceCodeError:
                        status.text = "Unable to authorize this device"
                        return
                    ui.label(f"Device authorized for @{_display_username(current_user)}.").classes(
                        "tk-status tk-status--success mt-4 font-medium"
                    )
                    return

                if oauth_service is not None:
                    try:
                        ui.navigate.to(oauth_service.begin_authorization(normalized_code))
                    except DeviceCodeError as error:
                        status.text = str(error)
                    return

                ui.navigate.to("/login")

            code_input.on("keydown.enter", lambda: submit_code())
            ui.button("Continue", on_click=submit_code).classes("mt-4")


def _format_user_code(code: str) -> str:
    characters = "".join(character for character in code.upper() if character.isalnum())
    if len(characters) == 8:
        return f"{characters[:4]}-{characters[4:]}"
    return code.strip().upper()


def _display_username(user: UserIdentity) -> str:
    return user.username
