"""
Pydantic models for request/response validation
"""
import ipaddress
import socket
from datetime import datetime
from typing import List, Optional
from urllib.parse import urlparse

from pydantic import BaseModel, Field, HttpUrl, field_validator

from app.utils.config import get_settings

settings = get_settings()


class AnalyzeRequest(BaseModel):
    """Request model for product analysis"""
    product_url: HttpUrl = Field(..., description="URL of the product page")
    max_reviews: Optional[int] = Field(None, ge=1, description="Maximum number of reviews to analyze (unlimited by default)")

    @field_validator("product_url")
    @classmethod
    def validate_public_url(cls, value: HttpUrl) -> HttpUrl:
        from pydantic_core import PydanticCustomError
        
        parsed = urlparse(str(value))
        if parsed.scheme not in settings.ALLOWED_URL_SCHEMES:
            raise PydanticCustomError(
                'url_scheme',
                'URL scheme not allowed. Must be one of: {schemes}',
                {'schemes': ', '.join(settings.ALLOWED_URL_SCHEMES)}
            )

        host = parsed.hostname
        if not host:
            raise PydanticCustomError(
                'url_hostname',
                'URL must include a hostname',
                {}
            )

        if settings.BLOCK_PRIVATE_NETWORKS:
            try:
                addr_info = socket.getaddrinfo(host, None)
            except socket.gaierror as exc:
                raise PydanticCustomError(
                    'url_resolution',
                    'Unable to resolve host: {error}',
                    {'error': str(exc)}
                )

            for info in addr_info:
                ip = info[4][0]
                ip_obj = ipaddress.ip_address(ip)
                if not ip_obj.is_global:
                    raise PydanticCustomError(
                        'url_private',
                        'URL must resolve to a public IP address, got private IP: {ip}',
                        {'ip': ip}
                    )
        return value


# ============= SCRAPED DATA MODELS =============

class ReviewData(BaseModel):
    """Raw review data from scraper"""
    reviewer_name: Optional[str] = Field(None, description="Name of the reviewer")
    review_text: str = Field(..., description="The review text content")
    review_rating: Optional[float] = Field(None, ge=0.0, le=5.0, description="Star rating (0-5)")
    review_date: Optional[str] = Field(None, description="Date the review was posted")
    verified_purchase: Optional[bool] = Field(None, description="Whether this is a verified purchase")
    review_media: List[str] = Field(default_factory=list, description="URLs of images/videos in review")
    red_flags: List[str] = Field(default_factory=list, description="Simple rule-based red flags")


class SellerData(BaseModel):
    """Seller/merchant information"""
    seller_name: Optional[str] = Field(None, description="Name of the seller/merchant")
    seller_contact_info: Optional[str] = Field(None, description="Seller contact information")
    refund_policy: Optional[str] = Field(None, description="Refund/return policy")
    store_age: Optional[str] = Field(None, description="How long the store has existed")
    red_flags: List[str] = Field(default_factory=list, description="Seller-level red flags")


class ProductData(BaseModel):
    """Complete product data from scraper"""
    product_url: str = Field(..., description="URL of the product page")
    product_title: Optional[str] = Field(None, description="Product title")
    product_description: Optional[str] = Field(None, description="Product description")
    product_price: Optional[str] = Field(None, description="Product price")
    product_images: List[str] = Field(default_factory=list, description="Product image URLs")
    product_rating: Optional[float] = Field(None, ge=0.0, le=5.0, description="Overall product rating")
    total_review_count: int = Field(0, ge=0, description="Total number of reviews available")
    reviews: List[ReviewData] = Field(default_factory=list, description="Scraped reviews")
    seller: Optional[SellerData] = Field(None, description="Seller information")
    red_flags: List[str] = Field(default_factory=list, description="Product-level red flags")


# ============= AI ANALYSIS MODELS =============

class ReviewAnalysis(BaseModel):
    """Individual review analysis result (AI-generated)"""
    review_text: str = Field(..., description="The review text analyzed")
    trust_score: float = Field(..., ge=0.0, le=1.0, description="Trustworthiness score (0-1)")
    is_fake: bool = Field(..., description="Whether the review is likely fake")
    red_flags: List[str] = Field(default_factory=list, description="List of red flags detected")
    reasoning: str = Field(..., description="AI reasoning for the assessment")


class ProductAnalysisResponse(BaseModel):
    """Response model for product analysis"""
    product_url: str = Field(..., description="Analyzed product URL")
    
    # Product metadata
    product_title: Optional[str] = Field(None, description="Product title")
    product_price: Optional[str] = Field(None, description="Product price")
    product_rating: Optional[float] = Field(None, description="Overall product rating")
    total_review_count: int = Field(0, description="Total reviews available")
    
    # Analysis results
    trust_score: float = Field(..., ge=0.0, le=1.0, description="Overall product trust score (0-1)")
    total_reviews_analyzed: int = Field(..., ge=0, description="Number of reviews analyzed")
    fake_percentage: float = Field(..., ge=0.0, le=100.0, description="Percentage of fake reviews")
    reasons: List[str] = Field(..., description="Summary of findings")
    review_analyses: List[ReviewAnalysis] = Field(default_factory=list, description="Individual review analyses")
    analysis_mode: str = Field(
        "full",
        description="How complete the AI analysis was: e.g. 'full', 'partial', or 'fallback'.",
    )
    
    # Metadata
    analyzed_at: datetime = Field(default_factory=datetime.utcnow, description="Analysis timestamp")
    
    class Config:
        json_schema_extra = {
            "example": {
                "product_url": "https://example.com/product",
                "trust_score": 0.72,
                "total_reviews_analyzed": 42,
                "fake_percentage": 28.5,
                "reasons": [
                    "Multiple reviews show AI-generated patterns",
                    "Unusual spike in 5-star reviews on same date"
                ],
                "review_analyses": [],
                "analyzed_at": "2024-01-15T10:30:00Z"
            }
        }


class HistoryEntry(BaseModel):
    """History entry model"""
    id: str
    product_url: str
    product_title: Optional[str] = None
    product_price: Optional[str] = None
    product_rating: Optional[float] = None
    total_review_count: int = 0
    trust_score: float
    total_reviews_analyzed: int
    fake_percentage: float
    reasons: List[str]
    analyzed_at: datetime
    
    class Config:
        json_schema_extra = {
            "example": {
                "id": "123e4567-e89b-12d3-a456-426614174000",
                "product_url": "https://example.com/product",
                "trust_score": 0.72,
                "total_reviews_analyzed": 42,
                "fake_percentage": 28.5,
                "reasons": ["Multiple AI-generated patterns detected"],
                "analyzed_at": "2024-01-15T10:30:00Z"
            }
        }


class HistoryResponse(BaseModel):
    """Response model for history endpoint"""
    count: int = Field(..., description="Total number of analyses")
    analyses: List[HistoryEntry] = Field(..., description="List of past analyses")


class HealthResponse(BaseModel):
    """Response model for health check"""
    status: str = Field("ok", description="Service status")
    version: str = Field(..., description="API version")
    timestamp: datetime = Field(default_factory=datetime.utcnow, description="Check timestamp")
    
    class Config:
        json_schema_extra = {
            "example": {
                "status": "ok",
                "version": "0.1.0",
                "timestamp": "2024-01-15T10:30:00Z"
            }
        }


class ErrorResponse(BaseModel):
    """Error response model"""
    error: str = Field(..., description="Error type")
    message: str = Field(..., description="Error message")
    details: Optional[dict] = Field(None, description="Additional error details")
    status_code: Optional[int] = Field(None, description="HTTP status code for the error, if available")
    
    class Config:
        json_schema_extra = {
            "example": {
                "error": "scrape_failed",
                "message": "No reviews found for this URL",
                "details": None,
                "status_code": 400
            }
        }

