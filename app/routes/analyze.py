"""
Analysis endpoint for processing product reviews
"""
import asyncio
from fastapi import APIRouter, HTTPException
from app.models.schemas import (
    AnalyzeRequest,
    ProductAnalysisResponse,
    ErrorResponse
)
from app.services.scraper import scraper_service
from app.services.ai_analyzer import get_ai_analyzer_service
from app.services.storage import get_storage_service
from app.services.cache import cache_service
from app.utils.logger import logger
from app.utils.config import get_settings


router = APIRouter()
storage_service = get_storage_service()


@router.post(
    "/analyze",
    response_model=ProductAnalysisResponse,
    responses={
        400: {"model": ErrorResponse},
        500: {"model": ErrorResponse}
    },
    tags=["analyze"]
)
async def analyze_product(request: AnalyzeRequest):
    """
    Analyze product reviews for authenticity
    
    Flow:
    1. Check cache for existing analysis
    2. Scrape reviews from product URL
    3. Analyze with Ollama AI
    4. Persist locally and cache
    5. Return results
    
    Args:
        request: Analysis request with product URL
    
    Returns:
        Product analysis with trust score and reasons
    
    Raises:
        HTTPException: If analysis fails
    """
    # Get AI analyzer service (will raise if not configured)
    try:
        ai_analyzer = get_ai_analyzer_service()
    except ValueError:
        raise HTTPException(
            status_code=503,
            detail="AI analyzer service not available. Check OLLAMA_HOST and OLLAMA_MODEL configuration."
        )
    
    # Enforce hard limit on max_reviews
    from app.utils.config import get_settings
    settings = get_settings()
    if request.max_reviews and request.max_reviews > settings.MAX_REVIEWS_HARD_LIMIT:
        raise HTTPException(
            status_code=400,
            detail=f"max_reviews exceeds hard limit of {settings.MAX_REVIEWS_HARD_LIMIT}"
        )
    
    try:
        settings = get_settings()
        
        # Wrap entire analysis in timeout
        async def perform_analysis():
            # Check cache first (include max_reviews in cache key)
            cached_result = await cache_service.get_analysis(
                str(request.product_url),
                request.max_reviews
            )
            if cached_result:
                logger.info(f"Returning cached analysis for: {request.product_url} (max_reviews={request.max_reviews})")
                return ProductAnalysisResponse(**cached_result)
            
            # Scrape complete product data
            logger.info(f"Scraping product data from: {request.product_url}")
            product_data = await scraper_service.scrape_product(
                str(request.product_url),
                max_reviews=request.max_reviews
            )
            return await _process_analysis(product_data, request, ai_analyzer)
        
        try:
            return await asyncio.wait_for(
                perform_analysis(),
                timeout=settings.ANALYSIS_TIMEOUT_SECONDS
            )
        except asyncio.TimeoutError:
            logger.error(f"Analysis timeout after {settings.ANALYSIS_TIMEOUT_SECONDS}s. "
                        f"Consider: 1) Reducing max_reviews, 2) Increasing ANALYSIS_TIMEOUT_SECONDS env var, "
                        f"3) Using a faster Ollama model, 4) Enabling AI_LOW_MEMORY_MODE")
            raise HTTPException(
                status_code=504,
                detail=(f"Analysis timed out after {settings.ANALYSIS_TIMEOUT_SECONDS} seconds. "
                       f"Try reducing max_reviews or increase ANALYSIS_TIMEOUT_SECONDS environment variable.")
            )
        except ValueError as e:
            # Catch ValueError from SSRF check or other validation
            raise HTTPException(
                status_code=400,
                detail=str(e)
            )
        
    except ValueError as e:
        # Expected errors from scraping (e.g., no reviews found)
        logger.warning(f"Validation error: {e}")
        raise HTTPException(
            status_code=400,
            detail=str(e)
        )
        
    except Exception as e:
        # Unexpected errors
        logger.error(f"Analysis failed: {e}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail="Analysis failed: internal error"
        )


async def _process_analysis(product_data, request, ai_analyzer):
    """Helper function to process analysis after scraping"""
    from app.services.storage import get_storage_service
    storage_service = get_storage_service()
    
    if not product_data.reviews:
        raise ValueError("No reviews found for this URL")
    
    logger.info(
        f"Product: {product_data.product_title or 'Unknown'}, "
        f"Rating: {product_data.product_rating or 'N/A'}, "
        f"Reviews: {len(product_data.reviews)}, "
        f"Red flags: {len(product_data.red_flags)}"
    )
    
    # Extract review texts for AI analysis (filter out empty/invalid ones)
    review_texts = []
    for r in product_data.reviews:
        if r.review_text and len(r.review_text.strip()) >= 10:
            review_texts.append(r.review_text.strip())
    
    if not review_texts:
        raise ValueError("No valid reviews found (all reviews too short or empty)")
    
    # Analyze reviews with AI
    logger.info(f"Analyzing {len(review_texts)} reviews")
    review_analyses, overall_score = await ai_analyzer.analyze_reviews(review_texts)
    
    # Generate sophisticated AI summary
    ai_summary = ai_analyzer.summarize_findings(review_analyses, overall_score)
    
    # Build narrative-style reasons list
    reasons = []
    
    # Section 1: Overall Verdict
    reasons.append("📊 Overall Verdict")
    reasons.append(ai_summary["overall_verdict"])
    reasons.append("")
    
    # Section 2: Suspicious Review Ratio
    reasons.append(f"⚠️ Suspicious Review Ratio: {ai_summary['suspicious_percentage']:.0f}%")
    reasons.append("")
    
    # Section 3: What Appears Legitimate
    reasons.append("✅ What Appears Legitimate")
    for signal in ai_summary["legitimate_signals"]:
        reasons.append(f"  • {signal}")
    reasons.append("")
    
    # Section 4: What Appears Suspicious (combine AI + scraper findings intelligently)
    suspicious_items = []
    
    # Add AI findings (already filtered for technical messages)
    suspicious_items.extend(ai_summary["suspicious_signals"])
    
    # Add product-level red flags (from scraper)
    if product_data.red_flags:
        # Filter out technical/verbose scraper messages
        for flag in product_data.red_flags[:3]:  # Top 3 product issues
            # Make it more user-friendly
            if 'duplicate' in flag.lower():
                suspicious_items.append(flag)
            elif 'same' in flag.lower() and 'rating' in flag.lower():
                suspicious_items.append(flag)
            elif 'missing' not in flag.lower():  # Skip "missing" items unless critical
                suspicious_items.append(flag)
    
    # Add seller-level red flags (only critical ones)
    if product_data.seller and product_data.seller.red_flags:
        for flag in product_data.seller.red_flags[:2]:  # Top 2 seller issues
            if 'missing' in flag.lower() and 'contact' in flag.lower():
                suspicious_items.append("Seller has no visible contact information")
            elif 'new seller' in flag.lower():
                suspicious_items.append("Recently established seller (limited history)")
            else:
                suspicious_items.append(f"Seller: {flag}")
    
    reasons.append("🚨 What Appears Suspicious")
    if suspicious_items:
        # Deduplicate and limit
        seen = set()
        unique_items = []
        for item in suspicious_items:
            if item not in seen:
                seen.add(item)
                unique_items.append(item)
        
        for item in unique_items[:6]:  # Limit to top 6 total
            reasons.append(f"  • {item}")
    else:
        reasons.append("  • No significant suspicious patterns detected.")
    reasons.append("")
    
    # Section 5: Final Verdict
    reasons.append("🎯 Final Verdict")
    reasons.append(ai_summary["final_verdict"])
    
    # Create response
    fake_count = sum(1 for a in review_analyses if a.is_fake)
    fake_percentage = (fake_count / len(review_analyses) * 100) if review_analyses else 0
    
    analysis_response = ProductAnalysisResponse(
        product_url=str(request.product_url),
        product_title=product_data.product_title,
        product_price=product_data.product_price,
        product_rating=product_data.product_rating,
        total_review_count=product_data.total_review_count,
        trust_score=overall_score,
        total_reviews_analyzed=len(review_analyses),
        fake_percentage=round(fake_percentage, 1),
        reasons=reasons,
        review_analyses=review_analyses[:20]  # Limit to top 20 for response
    )
    
    # Persist locally (best-effort)
    try:
        await storage_service.add_analysis(analysis_response)
    except Exception as storage_error:
        logger.warning(f"Failed to persist analysis history: {storage_error}")
    
    # Cache result (best-effort, include max_reviews in cache key)
    try:
        await cache_service.set_analysis(
            str(request.product_url),
            analysis_response.model_dump(mode="json"),
            max_reviews=request.max_reviews
        )
    except Exception as cache_error:
        logger.warning(f"Failed to cache analysis: {cache_error}")
    
    logger.info(
        f"Analysis complete: trust_score={overall_score:.2f}, "
        f"fake_percentage={fake_percentage:.1f}%"
    )
    
    return analysis_response

