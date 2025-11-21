"""
Simple rule-based red-flag detection utilities
No AI - just basic pattern matching and heuristics
"""
import re
from collections import Counter
from datetime import datetime
from typing import List, Optional
from urllib.parse import urlparse

from app.utils.logger import logger


# Precompile regex patterns for performance
REVIEWER_NAME_PATTERNS = [
    re.compile(r'user[\d_]+', re.IGNORECASE),
    re.compile(r'customer[\d_]+', re.IGNORECASE),
    re.compile(r'^user$', re.IGNORECASE),
    re.compile(r'^customer$', re.IGNORECASE),
    re.compile(r'^\w{1,3}\d+$', re.IGNORECASE),
]

PRICE_PATTERNS = [
    re.compile(r'\$\s*[\d,]+\.?\d*'),
    re.compile(r'USD\s*[\d,]+\.?\d*', re.IGNORECASE),
    re.compile(r'Price:\s*\$?[\d,]+\.?\d*', re.IGNORECASE),
    re.compile(r'€\s*[\d,]+\.?\d*'),
    re.compile(r'£\s*[\d,]+\.?\d*'),
]

RATING_PATTERNS = [
    re.compile(r'(\d\.?\d?)\s*(?:out of|/)\s*5', re.IGNORECASE),
    re.compile(r'Rating:\s*(\d\.?\d?)', re.IGNORECASE),
    re.compile(r'★+\s*(\d\.?\d?)'),
    re.compile(r'⭐+\s*(\d\.?\d?)'),
]

REVIEW_COUNT_PATTERNS = [
    re.compile(r'([\d,]+)\s*(?:customer\s*)?reviews?', re.IGNORECASE),
    re.compile(r'([\d,]+)\s*ratings?', re.IGNORECASE),
    re.compile(r'Total:\s*([\d,]+)', re.IGNORECASE),
]

DATE_PATTERN = re.compile(
    r'(?:on|date:|posted:|reviewed:)?\s*(\w+\s+\d{1,2},?\s+\d{4}|\d{1,2}[/-]\d{1,2}[/-]\d{2,4})',
    re.IGNORECASE
)

STAR_RATING_PATTERN = re.compile(r'([★⭐]{1,5})|(\d\.?\d?)\s*(?:out of|/)\s*5|(\d)\s*star', re.IGNORECASE)

ALPHA_CHARS_PATTERN = re.compile(r'[a-zA-Z]')


class RedFlagDetector:
    """Detects simple red flags in product and review data"""

    # ============= PRODUCT-LEVEL RED FLAGS =============
    
    @staticmethod
    def check_product_red_flags(
        title: Optional[str],
        description: Optional[str],
        price: Optional[str],
        images: List[str]
    ) -> List[str]:
        """Detect product-level red flags"""
        flags = []
        
        # Missing or extremely short title
        if not title or len(title.strip()) < 10:
            flags.append("Missing or extremely short title")
        
        # Missing or extremely short description
        if not description or len(description.strip()) < 20:
            flags.append("Missing or extremely short description")
        
        # Missing price
        if not price or len(price.strip()) < 1:
            flags.append("Missing price")
        
        # Low-quality or missing product images
        if not images or len(images) == 0:
            flags.append("No product images")
        elif len(images) < 2:
            flags.append("Very few product images")
        
        # Check for repeated/placeholder images
        if images:
            unique_images = set(images)
            if len(unique_images) < len(images) * 0.8:  # More than 20% duplicates
                flags.append("Repeated product images")
        
        return flags

    # ============= REVIEW-LEVEL RED FLAGS =============
    
    @staticmethod
    def check_review_red_flags(
        reviewer_name: Optional[str],
        review_text: str,
        review_rating: Optional[float],
        review_date: Optional[str],
        all_review_texts: Optional[List[str]] = None
    ) -> List[str]:
        """Detect review-level red flags"""
        flags = []
        
        # Generic or suspicious reviewer names
        if reviewer_name:
            for pattern in REVIEWER_NAME_PATTERNS:
                if pattern.match(reviewer_name):
                    flags.append("Generic reviewer name pattern")
                    break
        else:
            flags.append("Missing reviewer name")
        
        # Missing review date
        if not review_date:
            flags.append("Missing review date")
        
        # Extremely short review
        if len(review_text.strip()) < 10:
            flags.append("Extremely short review")
        
        # Meaningless text (mostly punctuation/numbers)
        alpha_chars = len(ALPHA_CHARS_PATTERN.findall(review_text))
        if alpha_chars < len(review_text) * 0.3:  # Less than 30% letters
            flags.append("Meaningless or garbled text")
        
        # Check for identical reviews (if all_review_texts provided)
        if all_review_texts:
            normalized = review_text.lower().strip()
            matches = sum(1 for r in all_review_texts if r.lower().strip() == normalized)
            if matches > 1:
                flags.append(f"Identical review appears {matches} times")
        
        return flags

    # ============= BATCH REVIEW RED FLAGS =============
    
    @staticmethod
    def check_batch_review_red_flags(
        reviews: List[dict]
    ) -> List[str]:
        """Detect red flags across all reviews"""
        flags = []
        
        if not reviews or len(reviews) == 0:
            return []
        
        # Extract review texts for duplicate checking
        review_texts = [r.get('review_text', '') for r in reviews if r.get('review_text')]
        
        # Check for duplicate reviews
        text_counts = Counter([t.lower().strip() for t in review_texts if t])
        duplicates = [(text, count) for text, count in text_counts.items() if count > 1]
        if duplicates:
            flags.append(f"{len(duplicates)} duplicate review(s) found")
        
        # Check for rating clustering (all same rating)
        ratings = [r.get('review_rating') for r in reviews if r.get('review_rating') is not None]
        if ratings:
            unique_ratings = set(ratings)
            if len(unique_ratings) == 1:
                flags.append(f"All {len(ratings)} reviews have same {ratings[0]}-star rating")
            elif len(unique_ratings) <= 2 and len(ratings) > 10:
                flags.append("Very low rating diversity")
        
        # Check for date clustering (many reviews in short time)
        dates = [r.get('review_date') for r in reviews if r.get('review_date')]
        if len(dates) > 5:
            # Simple heuristic: if more than 50% have identical dates
            date_counts = Counter(dates)
            max_count = max(date_counts.values())
            if max_count > len(dates) * 0.5:
                flags.append(f"{max_count} reviews posted on same date")
        
        # Check for very short reviews
        short_count = sum(1 for r in reviews if len(r.get('review_text', '')) < 20)
        if short_count > len(reviews) * 0.3:  # More than 30% are short
            flags.append(f"{short_count}/{len(reviews)} reviews are extremely short")
        
        return flags

    # ============= SELLER RED FLAGS =============
    
    @staticmethod
    def check_seller_red_flags(
        seller_name: Optional[str],
        seller_contact_info: Optional[str],
        refund_policy: Optional[str],
        store_age: Optional[str]
    ) -> List[str]:
        """Detect seller-level red flags"""
        flags = []
        
        # Missing seller name
        if not seller_name or len(seller_name.strip()) < 2:
            flags.append("Missing seller name")
        
        # Missing contact information
        if not seller_contact_info or len(seller_contact_info.strip()) < 5:
            flags.append("Missing seller contact information")
        
        # Missing refund policy
        if not refund_policy or len(refund_policy.strip()) < 10:
            flags.append("Missing or unclear refund policy")
        
        # Very recent domain (if store_age provided)
        if store_age:
            # Look for indicators of new domains
            age_lower = store_age.lower()
            if any(indicator in age_lower for indicator in ['days', 'week', 'recent', 'new']):
                flags.append(f"Very recent domain ({store_age})")
        
        return flags

    # ============= DOMAIN AGE CHECKING =============
    
    @staticmethod
    async def get_domain_age(url: str) -> Optional[str]:
        """
        Get approximate domain age using WHOIS
        Returns human-readable age string or None
        """
        try:
            import whois
            from datetime import datetime
            
            parsed = urlparse(url)
            domain = parsed.netloc
            
            # Remove www. prefix
            if domain.startswith('www.'):
                domain = domain[4:]
            
            w = whois.whois(domain)
            
            if w.creation_date:
                # Handle list of dates
                creation = w.creation_date[0] if isinstance(w.creation_date, list) else w.creation_date
                
                if isinstance(creation, datetime):
                    age_days = (datetime.now() - creation).days
                    
                    if age_days < 30:
                        return f"{age_days} days old"
                    elif age_days < 365:
                        return f"{age_days // 30} months old"
                    else:
                        return f"{age_days // 365} years old"
            
            return None
            
        except ImportError:
            logger.debug("python-whois not installed, skipping domain age check")
            return None
        except Exception as e:
            logger.debug(f"Could not determine domain age: {e}")
            return None


# Singleton instance
red_flag_detector = RedFlagDetector()

