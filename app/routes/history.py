"""
History endpoint for retrieving past analyses
"""
from fastapi import APIRouter, HTTPException, Query
from app.models.schemas import HistoryResponse
from app.services.storage import get_storage_service
from app.utils.logger import logger


router = APIRouter()
storage_service = get_storage_service()


@router.get("/history", response_model=HistoryResponse, tags=["history"])
async def get_history(
    limit: int = Query(50, ge=1, le=100, description="Maximum number of results"),
    offset: int = Query(0, ge=0, description="Offset for pagination")
):
    """
    Get analysis history
    
    Args:
        limit: Maximum number of results to return
        offset: Offset for pagination
    
    Returns:
        List of past analyses
    
    Raises:
        HTTPException: If history retrieval fails
    """
    try:
        analyses = await storage_service.get_history(limit=limit, offset=offset)
        return HistoryResponse(
            count=len(analyses),
            analyses=analyses
        )
    except Exception as exc:
        logger.error(f"History retrieval failed: {exc}")
        raise HTTPException(
            status_code=500,
            detail="Failed to retrieve history"
        )

