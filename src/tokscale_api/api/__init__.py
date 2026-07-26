from tokscale_api.api.authentication import router as authentication_router
from tokscale_api.api.oauth import router as oauth_router
from tokscale_api.api.submission import router as submission_router

__all__ = ["authentication_router", "oauth_router", "submission_router"]
