from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.routing import APIRouter
import httpx2
from nicegui import ui

from tokscale_api.__about__ import __version__
from tokscale_api.api import (
    analytics_router,
    authentication_router,
    compatibility_router,
    oauth_router,
    submission_router,
)
from tokscale_api.core import (
    AuthenticationError,
    AuthService,
    DeviceAuthorizationStore,
    OAuthAuthorizationStore,
    OAuthClient,
    OAuthService,
    Settings,
    SubmissionService,
    SubmissionStore,
    TokenStore,
)
from tokscale_api.core.database import SessionFactory, database_session_factory, init_database
from tokscale_api.services import GroupService, LeaderboardService, UserProfileService
from tokscale_api.ui import setup_nicegui
from tokscale_api.utils import error_response


def create_app(
    settings: Settings | None = None,
    auth_service: AuthService | None = None,
    oauth_service: OAuthService | None = None,
    submission_service: SubmissionService | None = None,
) -> FastAPI:
    load_dotenv()
    application_settings = settings or Settings.from_environment()
    application = FastAPI(
        title="Tokscale API",
        description="Tokscale social platform API for AI token usage analytics.",
        version=__version__,
        contact={"name": "Tokscale", "url": application_settings.base_url},
        license_info={"name": "MIT", "url": "https://github.com/twsl/tokscale-api/blob/main/LICENSE"},
        servers=[
            {"url": application_settings.base_url, "description": "Production server"},
            {"url": "http://localhost:3000", "description": "Local development server"},
        ],
        openapi_tags=[
            {"name": "Authentication", "description": "Device flow and token-based authentication"},
            {"name": "Submission", "description": "Usage data submission endpoints"},
            {"name": "User", "description": "User profile and account management"},
        ],
    )
    session_factory = database_session_factory(application_settings.database_url)
    init_database(session_factory)
    application.state.database_session_factory = session_factory
    application.state.settings = application_settings
    application.state.auth_service = auth_service or _auth_service(application_settings, session_factory)
    application.state.oauth_service = (
        oauth_service or _oauth_service(application_settings, application.state.auth_service, session_factory)
        if application_settings.require_oauth
        else None
    )
    if application_settings.require_oauth and application.state.oauth_service is None:
        raise RuntimeError(
            "OAuth is required but not configured. Set OAUTH_CLIENT_ID/OAUTH_CLIENT_SECRET together with "
            "OAUTH_AUTHORIZATION_URL, OAUTH_TOKEN_URL, and OAUTH_USERINFO_URL. Set REQUIRE_OAUTH=false to run "
            "without OAuth."
        )
    application.state.oauth_provider_name = application_settings.oauth_provider_name
    submission_store = SubmissionStore(session_factory)
    application.state.submission_store = submission_store
    application.state.submission_service = submission_service or SubmissionService(store=submission_store)
    token_store = application.state.auth_service._token_store
    application.state.token_store = token_store
    if application_settings.use_github_oauth:
        _reconcile_public_github_groups(token_store)
    application.state.group_service = GroupService(session_factory)
    application.state.leaderboard_service = LeaderboardService(
        submission_store=submission_store, token_store=token_store
    )
    application.state.user_profile_service = UserProfileService(
        submission_store=submission_store, token_store=token_store
    )
    application.state.moderation_state = {}
    application.include_router(authentication_router)
    application.include_router(analytics_router)
    application.include_router(oauth_router)
    application.include_router(submission_router)
    application.include_router(compatibility_router)
    setup_nicegui(application)
    application.include_router(_health_router())
    _register_exception_handlers(application)
    return application


def _reconcile_public_github_groups(token_store: TokenStore) -> None:
    for identity in token_store.list_identities():
        try:
            response = httpx2.get(
                f"https://api.github.com/users/{identity.username}/orgs",
                headers={"Accept": "application/vnd.github+json"},
                timeout=5.0,
            )
            response.raise_for_status()
        except httpx2.HTTPError:
            continue
        organizations = response.json()
        if not isinstance(organizations, list):
            continue
        groups = tuple(
            organization["login"]
            for organization in organizations
            if isinstance(organization, dict) and isinstance(organization.get("login"), str) and organization["login"]
        )
        token_store.merge_groups_for_user(identity.username, groups)


def _health_router() -> APIRouter:
    router = APIRouter(tags=["Health"])

    @router.get("/health", include_in_schema=False)
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    return router


def _auth_service(settings: Settings, session_factory: SessionFactory) -> AuthService:
    token_store = TokenStore(session_factory)
    if settings.bootstrap_token is not None and settings.bootstrap_user is not None:
        token_store.add(settings.bootstrap_token, settings.bootstrap_user)
    return AuthService(
        token_store=token_store,
        device_authorizations=DeviceAuthorizationStore(session_factory),
        verification_url=settings.verification_url,
    )


def _oauth_service(
    settings: Settings, auth_service: AuthService, session_factory: SessionFactory
) -> OAuthService | None:
    if not settings.require_oauth:
        return None
    if (
        settings.oauth_authorization_url is None
        or settings.oauth_callback_url is None
        or settings.oauth_client_id is None
        or settings.oauth_client_secret is None
        or settings.oauth_token_url is None
        or settings.oauth_userinfo_url is None
    ):
        return None
    return OAuthService(
        auth_service=auth_service,
        device_authorizations=auth_service.device_authorizations,
        authorizations=OAuthAuthorizationStore(session_factory),
        oauth_client=OAuthClient(
            client_id=settings.oauth_client_id,
            client_secret=settings.oauth_client_secret,
            callback_url=settings.oauth_callback_url,
            authorization_url=settings.oauth_authorization_url,
            token_url=settings.oauth_token_url,
            userinfo_url=settings.oauth_userinfo_url,
            scopes=settings.oauth_scopes,
            username_field=settings.oauth_username_field,
            avatar_url_field=settings.oauth_avatar_url_field,
            display_name_field=settings.oauth_display_name_field,
            allowed_groups=settings.oauth_groups_allowed,
            groups_field=settings.oauth_groups_field,
            use_github_oauth=settings.use_github_oauth,
        ),
    )


def _register_exception_handlers(application: FastAPI) -> None:
    application.add_exception_handler(AuthenticationError, _authentication_error_handler)
    application.add_exception_handler(RequestValidationError, _request_validation_error_handler)
    application.add_exception_handler(Exception, _server_error_handler)


async def _authentication_error_handler(_: Request, error: Exception) -> JSONResponse:
    return error_response(status_code=401, error=str(error))


async def _request_validation_error_handler(request: Request, error: Exception) -> JSONResponse:
    if not isinstance(error, RequestValidationError):
        return error_response(status_code=500, error="Server error")
    if request.url.path == "/api/submit":
        details = [validation_error["msg"] for validation_error in error.errors()]
        return error_response(status_code=400, error="Submission validation failed", details=details)
    return error_response(status_code=400, error="Invalid request")


async def _server_error_handler(_: Request, __: Exception) -> JSONResponse:
    return error_response(status_code=500, error="Server error")


def __getattr__(name: str) -> FastAPI:
    # Build the default app lazily so that importing `create_app` (as tests do to build
    # their own explicitly-configured apps) doesn't force full, OAuth-checked startup.
    if name == "app":
        return create_app()
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
