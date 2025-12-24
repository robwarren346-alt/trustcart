"""
Health check endpoint
"""
from fastapi import APIRouter
from app.models.schemas import HealthResponse
from app.utils.config import get_settings


router = APIRouter()
settings = get_settings()


@router.get("/health", response_model=HealthResponse, tags=["health"])
async def health_check():
    """
    Health check endpoint
    
    Returns:
        Service health status
    """
    return HealthResponse(
        status="ok",
        version=settings.APP_VERSION
    )

