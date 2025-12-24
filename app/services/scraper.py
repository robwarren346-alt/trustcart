"""
Advanced web scraper service using Crawl4AI
Extracts comprehensive product, review, and seller data
"""
import re
from typing import List, Optional, Dict, Any
from crawl4ai import AsyncWebCrawler, CrawlerRunConfig, CacheMode

from app.utils.config import get_settings
from app.utils.logger import logger
from app.utils.red_flags import red_flag_detector
from app.models.schemas import ProductData, ReviewData, SellerData


settings = get_settings()


# Precompile regex patterns for better performance
PRICE_PATTERN = re.compile(r'\$\s*[\d,]+\.?\d*|USD\s*[\d,]+\.?\d*|Price:\s*\$?[\d,]+\.?\d*|€\s*[\d,]+\.?\d*|£\s*[\d,]+\.?\d*', re.IGNORECASE)
RATING_PATTERN = re.compile(r'(\d\.?\d?)\s*(?:out of|/)\s*5|Rating:\s*(\d\.?\d?)|★+\s*(\d\.?\d?)|⭐+\s*(\d\.?\d?)', re.IGNORECASE)
REVIEW_COUNT_PATTERN = re.compile(r'([\d,]+)\s*(?:customer\s*)?reviews?|([\d,]+)\s*ratings?|Total:\s*([\d,]+)', re.IGNORECASE)
IMG_PATTERN = re.compile(r'!\[.*?\]\((https?://[^\)]+)\)')
IMG_URL_PATTERN = re.compile(r'https?://[^\s<>"]+\.(?:jpg|jpeg|png|gif|webp)', re.IGNORECASE)
STAR_PATTERN = re.compile(r'([★⭐]{1,5})|(\d\.?\d?)\s*(?:out of|/)\s*5|(\d)\s*star', re.IGNORECASE)
DATE_PATTERN = re.compile(r'(?:on|date:|posted:|reviewed:)?\s*(\w+\s+\d{1,2},?\s+\d{4}|\d{1,2}[/-]\d{1,2}[/-]\d{2,4})', re.IGNORECASE)
SELLER_PATTERN = re.compile(r'(?:sold|shipped)\s+by:?\s*([^\n]+)|seller:?\s*([^\n]+)|merchant:?\s*([^\n]+)|store:?\s*([^\n]+)', re.IGNORECASE)
CONTACT_PATTERN = re.compile(r'(?:contact|email|phone):\s*([^\n]+)|customer\s+(?:service|support):\s*([^\n]+)', re.IGNORECASE)


class ScraperService:
    """Comprehensive scraper for e-commerce product pages"""
    
    def _validate_url_safety(self, url: str) -> None:
        """
        Validate URL to prevent SSRF attacks
        Raises ValueError if URL is unsafe
        """
        from urllib.parse import urlparse
        import socket
        import ipaddress
        
        parsed = urlparse(url)
        hostname = parsed.hostname
        
        if not hostname:
            raise ValueError("Invalid URL: missing hostname")
        
        # Block internal/private IPs if BLOCK_PRIVATE_NETWORKS is enabled
        if settings.BLOCK_PRIVATE_NETWORKS:
            try:
                # Resolve hostname to IP
                addr_info = socket.getaddrinfo(hostname, None)
                for info in addr_info:
                    ip_str = info[4][0]
                    ip_obj = ipaddress.ip_address(ip_str)
                    
                    # Block private, loopback, and link-local addresses
                    if not ip_obj.is_global:
                        raise ValueError(f"URL resolves to private/internal IP address: {ip_str}")
                    
            except socket.gaierror as e:
                raise ValueError(f"Cannot resolve hostname: {e}")

    async def scrape_product(
        self,
        product_url: str,
        max_reviews: Optional[int] = None
    ) -> ProductData:
        """
        Scrape complete product data including reviews and seller info
        
        Args:
            product_url: URL of the product page
            max_reviews: Maximum reviews to extract (None = unlimited)
        
        Returns:
            ProductData object with all scraped information
        """
        logger.info(f"Scraping product from: {product_url}")

        try:
            # Validate URL safety before crawling
            self._validate_url_safety(product_url)
            
            async with AsyncWebCrawler(verbose=False) as crawler:
                # Configure crawler for comprehensive scraping
                config = CrawlerRunConfig(
                    word_count_threshold=5,
                    cache_mode=CacheMode.BYPASS,
                    screenshot=False,
                    js_code=[
                        # Scroll to load all content
                        "window.scrollTo(0, document.body.scrollHeight);",
                        "await new Promise(resolve => setTimeout(resolve, 2000));",
                        "window.scrollTo(0, document.body.scrollHeight / 2);",
                        "await new Promise(resolve => setTimeout(resolve, 1000));",
                        "window.scrollTo(0, 0);",
                        "await new Promise(resolve => setTimeout(resolve, 1000));"
                    ]
                )

                # Crawl the page
                result = await crawler.arun(url=str(product_url), config=config)

                if not result or not hasattr(result, 'markdown'):
                    raise ValueError("Failed to extract content from the product page")

                # Extract all data
                product_data = await self._extract_product_data(
                    url=product_url,
                    markdown=result.markdown,
                    html=getattr(result, 'cleaned_html', None),
                    max_reviews=max_reviews
                )

                logger.info(
                    f"Extracted: {product_data.total_review_count} total reviews, "
                    f"{len(product_data.reviews)} scraped, "
                    f"{len(product_data.red_flags)} product red flags"
                )
                
                return product_data

        except Exception as e:
            logger.error(f"Scraping failed: {e}")
            raise

    async def _extract_product_data(
        self,
        url: str,
        markdown: str,
        html: Optional[str],
        max_reviews: Optional[int]
    ) -> ProductData:
        """Extract all product information from scraped content"""
        
        # Extract basic product info
        title = self._extract_title(markdown, html)
        description = self._extract_description(markdown, html)
        price = self._extract_price(markdown, html)
        images = self._extract_images(markdown, html)
        rating = self._extract_rating(markdown, html)
        total_count = self._extract_total_review_count(markdown, html)
        
        # Extract reviews
        reviews = self._extract_reviews(markdown, html, max_reviews)
        
        # Extract seller info
        seller = self._extract_seller_info(markdown, html, url)
        
        # Detect product-level red flags
        product_red_flags = red_flag_detector.check_product_red_flags(
            title=title,
            description=description,
            price=price,
            images=images
        )
        
        # Detect batch review red flags
        batch_flags = red_flag_detector.check_batch_review_red_flags(
            [r.model_dump() for r in reviews]
        )
        product_red_flags.extend(batch_flags)
        
        return ProductData(
            product_url=url,
            product_title=title,
            product_description=description,
            product_price=price,
            product_images=images,
            product_rating=rating,
            total_review_count=total_count,
            reviews=reviews,
            seller=seller,
            red_flags=product_red_flags
        )

    def _extract_title(self, markdown: str, html: Optional[str]) -> Optional[str]:
        """Extract product title"""
        # Look for h1 headers or common title patterns
        lines = markdown.split('\n')
        for line in lines[:20]:  # Check first 20 lines
            line = line.strip()
            if line.startswith('# ') and len(line) > 5:
                title = line.replace('# ', '').strip()
                # Remove markdown images from title
                title = IMG_PATTERN.sub('', title).strip()
                if 10 < len(title) < 200:
                    return title
        
        # Fallback: look for any substantial header
        for line in lines[:30]:
            line_clean = line.strip()
            # Remove markdown images
            line_clean = IMG_PATTERN.sub('', line_clean).strip()
            if len(line_clean) > 15 and not line_clean.startswith(('http', 'www', '{')):
                return line_clean[:200]
        
        return None

    def _extract_description(self, markdown: str, html: Optional[str]) -> Optional[str]:
        """Extract product description"""
        # Look for substantial paragraphs that might be descriptions
        paragraphs = markdown.split('\n\n')
        
        for para in paragraphs[:10]:
            para = para.strip()
            # Skip very short or very long paragraphs
            if 50 < len(para) < 1000:
                # Skip if it looks like navigation or boilerplate
                if not any(skip in para.lower() for skip in ['cookie', 'copyright', 'sign in', 'cart', 'menu']):
                    return para[:1000]
        
        return None

    def _extract_price(self, markdown: str, html: Optional[str]) -> Optional[str]:
        """Extract product price"""
        match = PRICE_PATTERN.search(markdown)
        if match:
            return match.group(0).strip()
        return None

    def _extract_images(self, markdown: str, html: Optional[str]) -> List[str]:
        """Extract product image URLs"""
        images = []
        
        # Extract from markdown image syntax
        matches = IMG_PATTERN.findall(markdown)
        images.extend(matches)
        
        # Also look for direct URLs that might be images
        if html:
            html_images = IMG_URL_PATTERN.findall(html)
            images.extend(html_images)
        
        # Deduplicate and limit
        unique_images = list(dict.fromkeys(images))  # Preserve order
        return unique_images[:20]  # Max 20 images

    def _extract_rating(self, markdown: str, html: Optional[str]) -> Optional[float]:
        """Extract overall product rating"""
        match = RATING_PATTERN.search(markdown)
        if match:
            try:
                # Try each group in the match
                for group in match.groups():
                    if group:
                        rating = float(group)
                        if 0 <= rating <= 5:
                            return rating
            except (ValueError, TypeError):
                pass
        return None

    def _extract_total_review_count(self, markdown: str, html: Optional[str]) -> int:
        """Extract total number of reviews"""
        match = REVIEW_COUNT_PATTERN.search(markdown)
        if match:
            try:
                # Try each group in the match
                for group in match.groups():
                    if group:
                        count_str = group.replace(',', '')
                        count = int(count_str)
                        if count > 0:
                            return count
            except (ValueError, TypeError):
                pass
        return 0

    def _extract_reviews(
        self,
        markdown: str,
        html: Optional[str],
        max_reviews: Optional[int]
    ) -> List[ReviewData]:
        """Extract individual reviews with metadata"""
        reviews = []
        
        # Split content into potential review blocks
        # Try multiple splitting strategies for different site structures
        
        # Strategy 1: Common separators (works for many sites)
        blocks = re.split(r'\n---+\n|\n={3,}\n|\n\n\n+', markdown)
        
        logger.info(f"Split markdown into {len(blocks)} blocks for review extraction")
        
        for block in blocks:
            if max_reviews and len(reviews) >= max_reviews:
                break
            
            block = block.strip()
            if len(block) < 20:  # Too short to be a review
                continue
            
            # Try to extract review components
            review_data = self._parse_review_block(block)
            
            if review_data and review_data.review_text:
                reviews.append(review_data)
        
        logger.info(f"Structured extraction found {len(reviews)} reviews")
        
        # If we didn't find enough reviews, try fallback extraction
        # Only use fallback if we have very few reviews (< 5) or if we want more and found less than 50% of desired
        should_try_fallback = (
            len(reviews) < 5 or 
            (max_reviews and len(reviews) < max_reviews * 0.5)
        )
        
        if should_try_fallback:
            logger.info("Trying fallback extraction for more reviews")
            fallback_reviews = self._extract_reviews_fallback(markdown, max_reviews)
            if len(fallback_reviews) > len(reviews):
                logger.info(f"Fallback found more reviews ({len(fallback_reviews)} vs {len(reviews)}), using fallback")
                reviews = fallback_reviews
        
        # Add red flags to each review
        all_texts = [r.review_text for r in reviews]
        for review in reviews:
            review.red_flags = red_flag_detector.check_review_red_flags(
                reviewer_name=review.reviewer_name,
                review_text=review.review_text,
                review_rating=review.review_rating,
                review_date=review.review_date,
                all_review_texts=all_texts
            )
        
        logger.info(f"Final: Extracted {len(reviews)} reviews with metadata")
        return reviews

    def _parse_review_block(self, block: str) -> Optional[ReviewData]:
        """Parse a single review block"""
        lines = block.split('\n')
        
        reviewer_name = None
        review_text = []
        review_rating = None
        review_date = None
        verified = None
        
        for i, line in enumerate(lines):
            line = line.strip()
            
            if not line:
                continue
            
            # Look for reviewer name (usually first few lines or has "By" prefix)
            if not reviewer_name and i < 3:
                if line.startswith('By '):
                    reviewer_name = line.replace('By ', '').strip()
                elif 3 < len(line) < 50 and not line.startswith(('★', '⭐', '#', 'http')):
                    # Could be a name if it doesn't have review indicators
                    if not any(word in line.lower() for word in ['good', 'bad', 'great', 'product', 'works', 'bought']):
                        reviewer_name = line
            
            # Look for rating (stars or numeric)
            if not review_rating:
                star_match = STAR_PATTERN.search(line)
                if star_match:
                    if star_match.group(1):
                        review_rating = float(len(star_match.group(1)))
                    elif star_match.group(2):
                        review_rating = float(star_match.group(2))
                    elif star_match.group(3):
                        review_rating = float(star_match.group(3))
            
            # Look for date
            if not review_date:
                date_match = DATE_PATTERN.search(line)
                if date_match:
                    review_date = date_match.group(1)
            
            # Look for verified purchase indicator
            if 'verified' in line.lower() and 'purchase' in line.lower():
                verified = True
            
            # Collect review text - be more lenient
            # Skip obvious metadata but include most content
            if len(line) > 10:
                # Skip URLs and very short metadata
                if not line.startswith(('http://', 'https://', 'www.')):
                    # Skip lines that are ONLY numbers or ratings
                    if not re.match(r'^[\d\s\.\★⭐/]+$', line):
                        review_text.append(line)
        
        # Combine review text
        combined_text = ' '.join(review_text).strip()
        
        # Be more lenient - accept shorter reviews too
        if combined_text and len(combined_text) >= 15:
            return ReviewData(
                reviewer_name=reviewer_name,
                review_text=combined_text[:1000],  # Limit length
                review_rating=review_rating,
                review_date=review_date,
                verified_purchase=verified,
                review_media=[],  # Could be enhanced to extract media
                red_flags=[]  # Will be added later
            )
        
        return None

    def _extract_reviews_fallback(
        self,
        markdown: str,
        max_reviews: Optional[int]
    ) -> List[ReviewData]:
        """Fallback review extraction using simple patterns"""
        reviews = []
        
        # Strategy 1: Look for lines/paragraphs with personal indicators
        # Split by single or double newlines to get smaller chunks
        chunks = re.split(r'\n{1,2}', markdown)
        
        current_chunk = []
        
        for chunk in chunks:
            if max_reviews and len(reviews) >= max_reviews:
                break
            
            chunk = chunk.strip()
            
            # Skip very short lines or obvious non-review content
            if len(chunk) < 15:
                continue
            
            # Skip navigation/boilerplate patterns
            skip_patterns = [
                r'^https?://',
                r'^www\.',
                r'cookie',
                r'sign in',
                r'add to cart',
                r'buy now',
                r'^\d+\s*of\s*\d+',
                r'show more',
                r'load more',
                r'copyright',
                r'all rights reserved'
            ]
            
            if any(re.search(pattern, chunk, re.IGNORECASE) for pattern in skip_patterns):
                continue
            
            # Look for review indicators
            review_indicators = [
                r'\bi\s+',
                r'\bme\b',
                r'\bmy\b',
                r'\bwe\b',
                r'\bour\b',
                r'bought',
                r'purchased',
                r'received',
                r'arrived',
                r'delivery',
                r'product',
                r'quality',
                r'works?\b',
                r'good\b',
                r'bad\b',
                r'great\b',
                r'excellent\b',
                r'terrible\b',
                r'disappointed',
                r'recommend',
                r'satisfied',
                r'happy',
                r'worth',
                r'value'
            ]
            
            has_indicator = any(re.search(pattern, chunk, re.IGNORECASE) for pattern in review_indicators)
            
            # Accumulate chunks that look like reviews
            if has_indicator and 15 <= len(chunk) <= 2000:
                current_chunk.append(chunk)
                
                # If we've accumulated enough text, create a review
                combined_text = ' '.join(current_chunk)
                if len(combined_text) >= 30:
                    reviews.append(ReviewData(
                        reviewer_name=None,
                        review_text=combined_text[:1000],
                        review_rating=None,
                        review_date=None,
                        verified_purchase=None,
                        review_media=[],
                        red_flags=[]
                    ))
                    current_chunk = []
        
        logger.info(f"Fallback extraction found {len(reviews)} reviews")
        return reviews

    def _extract_seller_info(
        self,
        markdown: str,
        html: Optional[str],
        url: str
    ) -> Optional[SellerData]:
        """Extract seller/merchant information"""
        seller_name = None
        contact_info = None
        refund_policy = None
        
        # Look for seller name
        seller_match = SELLER_PATTERN.search(markdown)
        if seller_match:
            for group in seller_match.groups():
                if group:
                    seller_name = group.strip()[:100]
                    break
        
        # Look for contact info
        contact_match = CONTACT_PATTERN.search(markdown)
        if contact_match:
            for group in contact_match.groups():
                if group:
                    contact_info = group.strip()[:200]
                    break
        
        # Look for refund/return policy
        policy_keywords = ['return', 'refund', 'policy', 'guarantee']
        for para in markdown.split('\n\n'):
            if any(keyword in para.lower() for keyword in policy_keywords):
                if 20 < len(para) < 500:
                    refund_policy = para.strip()[:500]
                    break
        
        # Get domain age (async, best effort)
        store_age = None
        # Note: Domain age check can be called separately if needed
        
        # Create seller data
        seller = SellerData(
            seller_name=seller_name,
            seller_contact_info=contact_info,
            refund_policy=refund_policy,
            store_age=store_age,
            red_flags=[]
        )
        
        # Detect seller red flags
        seller.red_flags = red_flag_detector.check_seller_red_flags(
            seller_name=seller_name,
            seller_contact_info=contact_info,
            refund_policy=refund_policy,
            store_age=store_age
        )
        
        return seller if (seller_name or contact_info or refund_policy) else None


# Singleton instance
scraper_service = ScraperService()
