from fastapi.responses import JSONResponse

from tokscale_api.models.responses import ErrorResponse, SubmitErrorResponse


def error_response(status_code: int, error: str, details: list[str] | None = None) -> JSONResponse:
    if details is not None:
        content = SubmitErrorResponse(error=error, details=details)
        return JSONResponse(status_code=status_code, content=content.__dict__)
    content = ErrorResponse(error=error)

    return JSONResponse(status_code=status_code, content=content.__dict__)
