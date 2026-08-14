from tokscale_api.api.analytics import router as analytics_router
from tokscale_api.api.authentication import router as authentication_router
from tokscale_api.api.compatibility import router as compatibility_router
from tokscale_api.api.oauth import router as oauth_router
from tokscale_api.api.submission import router as submission_router

__all__ = ["analytics_router", "authentication_router", "compatibility_router", "oauth_router", "submission_router"]
