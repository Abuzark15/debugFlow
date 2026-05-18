from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, HTTPException, status

from app.models.analyze_models import AnalyzeRequest, AnalyzeResponse, ErrorResponse
from app.services.ai_service import AIService, AIServiceError

from app.utils.logger import get_logger

logger = get_logger(__name__)

router = APIRouter()
_service: Optional[AIService] = None


def _get_service() -> AIService:
    global _service
    if _service is None:
        _service = AIService()
    return _service


@router.post(
    "/analyze",
    response_model=AnalyzeResponse,
    responses={
        400: {"model": ErrorResponse},
        429: {"model": ErrorResponse},
        500: {"model": ErrorResponse},
    },
)
async def analyze_error(payload: AnalyzeRequest) -> AnalyzeResponse:
    """
    Analyze an error log (and optional code context) and return a structured debugging report.
    """
    try:
        service = _get_service()
        result = await service.analyze(payload)
    except AIServiceError as exc:
        # Map known failures to a safe API response.
        logger.warning("AIServiceError: %s", exc, exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "code": "AI_SERVICE_ERROR",
                "message": str(exc),
            },
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "code": "INVALID_INPUT",
                "message": str(exc),
            },
        ) from exc

    return AnalyzeResponse(success=True, data=result)
