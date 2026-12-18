import json
from typing import Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from pydantic import TypeAdapter, ValidationError

from tokscale_api.api.dependencies import get_current_user, get_submission_service
from tokscale_api.core import SubmissionService, SubmissionValidationError, UserIdentity
from tokscale_api.models.requests import TokenContributionData
from tokscale_api.models.responses import ErrorResponse, SubmitErrorResponse, SubmitResponse
from tokscale_api.utils import error_response

router = APIRouter(prefix="/api", tags=["Submission"])


@router.post(
    "/submit",
    operation_id="submitUsage",
    response_model=SubmitResponse,
    responses={
        400: {"description": "Invalid submission data", "model": SubmitErrorResponse},
        401: {"description": "Authentication required", "model": ErrorResponse},
        500: {"description": "Server error", "model": ErrorResponse},
    },
    summary="Submit usage data",
)
async def submit_usage(
    request: Request,
    user: Annotated[UserIdentity, Depends(get_current_user)],
    submission_service: Annotated[SubmissionService, Depends(get_submission_service)],
) -> SubmitResponse | JSONResponse:
    raw_body = await request.body()
    try:
        raw_payload = json.loads(raw_body)
    except json.JSONDecodeError:
        return error_response(status_code=400, error="Invalid JSON body", details=["Request body must be valid JSON"])
    try:
        payload = TypeAdapter(TokenContributionData).validate_python(raw_payload)
    except ValidationError as error:
        details = [f"{'.'.join(str(part) for part in item['loc'])}: {item['msg']}" for item in error.errors()]
        return error_response(status_code=400, error="Submission validation failed", details=details)
    try:
        return submission_service.submit(user, payload, raw_payload=raw_body.decode("utf-8"))
    except SubmissionValidationError as error:
        return error_response(status_code=400, error="Submission validation failed", details=error.details)
