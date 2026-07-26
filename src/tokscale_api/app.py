from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.routing import APIRouter

from tokscale_api.__about__ import __version__
from tokscale_api.api import authentication_router, oauth_router, submission_router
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
from tokscale_api.utils import error_response


def create_app(
    settings: Settings | None = None,
    auth_service: AuthService | None = None,
    oauth_service: OAuthService | None = None,
    submission_service: SubmissionService | None = None,
) -> FastAPI:
    application_settings = settings or Settings.from_environment()
    application = FastAPI(
        title="Tokscale API",
        description="Tokscale social platform API for AI token usage analytics.",
        version=__version__,
        contact={"name": "Tokscale", "url": "https://tokscale.twsl.dev"},
        license_info={"name": "MIT", "url": "https://github.com/twsl/tokscale-api/blob/main/LICENSE"},
        openapi_version="3.1.0",
        servers=[
            {"url": "https://tokscale.twsl.dev", "description": "Production server"},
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
    application.state.auth_service = auth_service or _auth_service(application_settings, session_factory)
    application.state.oauth_service = oauth_service or _oauth_service(
        application_settings, application.state.auth_service, session_factory
    )
    application.state.submission_service = submission_service or SubmissionService(
        store=SubmissionStore(session_factory)
    )
    application.include_router(authentication_router)
    application.include_router(oauth_router)
    application.include_router(submission_router)
    application.include_router(_health_router())
    _register_exception_handlers(application)
    return application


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


app = create_app()
