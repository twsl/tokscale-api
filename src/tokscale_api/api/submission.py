from typing import Annotated

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse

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
def submit_usage(
    payload: TokenContributionData,
    user: Annotated[UserIdentity, Depends(get_current_user)],
    submission_service: Annotated[SubmissionService, Depends(get_submission_service)],
) -> SubmitResponse | JSONResponse:
    try:
        return submission_service.submit(user, payload)
    except SubmissionValidationError as error:
        return error_response(status_code=400, error="Submission validation failed", details=error.details)
