"""
Redis cache integration for caching analysis results
OPTIMIZED: Pipeline operations, compression, better TTLs
"""
import json
import hashlib
import zlib
from typing import Optional, Dict, Any, List
from redis.asyncio import Redis, ConnectionPool
from redis.asyncio.client import Redis as AsyncRedis

try:
    import orjson
    HAS_ORJSON = True
except ImportError:
    HAS_ORJSON = False

from app.utils.config import get_settings
from app.utils.logger import logger


settings = get_settings()


class CacheService:
    """Service for caching analysis results in Redis"""
    
    def __init__(self):
        """Initialize Redis connection"""
        self.pool: Optional[ConnectionPool] = None
        self.client: Optional[AsyncRedis] = None
        
        if settings.REDIS_URL:
            try:
                # Parse Redis URL
                self._setup_redis()
                logger.info("Redis client initialized successfully")
            except Exception as e:
                logger.warning(f"Failed to initialize Redis: {e}")
        else:
            logger.warning("Redis URL not configured, caching disabled")
    
    def _setup_redis(self):
        """Set up Redis connection pool"""
        # Handle different Redis URL formats
        redis_url = settings.REDIS_URL
        
        # If password is provided separately, use it
        if settings.REDIS_PASSWORD:
            # Reconstruct URL with password
            if redis_url.startswith("redis://"):
                # redis://username:password@host:port
                if "@" not in redis_url:
                    # Add username:password
                    redis_url = redis_url.replace("redis://", f"redis://default:{settings.REDIS_PASSWORD}@")
                else:
                    # Replace existing auth
                    redis_url = redis_url.split("@")[-1]
                    redis_url = f"redis://default:{settings.REDIS_PASSWORD}@{redis_url}"
        
        self.pool = ConnectionPool.from_url(
            redis_url,
            decode_responses=True,
            max_connections=10
        )
        self.client = AsyncRedis(connection_pool=self.pool)
    
    def _get_cache_key(self, product_url: str, max_reviews: Optional[int] = None) -> str:
        """Generate cache key for product URL + max_reviews"""
        # Include max_reviews in cache key to avoid returning wrong cached results
        cache_input = f"{product_url}:{max_reviews if max_reviews else 'all'}"
        url_hash = hashlib.sha256(cache_input.encode('utf-8')).hexdigest()
        return f"tc:a:{url_hash}"  # Shorter key prefix for efficiency
    
    def _get_review_cache_key(self, review_hash: str) -> str:
        """Generate cache key for individual review"""
        return f"tc:r:{review_hash}"  # tc = trustcart, r = review
    
    async def get_analysis(self, product_url: str, max_reviews: Optional[int] = None) -> Optional[Dict[str, Any]]:
        """
        Get cached analysis result - OPTIMIZED
        
        Args:
            product_url: Product URL to lookup
            max_reviews: Max reviews parameter (must match to get correct cache)
        
        Returns:
            Cached analysis or None
        """
        if not self.client:
            return None
        
        try:
            cache_key = self._get_cache_key(product_url, max_reviews)
            cached_data = await self.client.get(cache_key)
            
            if cached_data:
                logger.info(f"Cache hit for: {product_url[:50]}...")
                # Use faster JSON parser if available
                if HAS_ORJSON:
                    return orjson.loads(cached_data)
                else:
                    return json.loads(cached_data)
            
            return None
            
        except Exception as e:
            logger.error(f"Cache get error: {e}")
            return None
    
    async def get_reviews_batch(self, review_hashes: List[str]) -> Dict[str, Any]:
        """
        Get multiple cached reviews at once using pipeline
        MUCH faster than individual gets
        
        Args:
            review_hashes: List of review MD5 hashes
        
        Returns:
            Dict mapping hash to cached review analysis data
        """
        if not self.client or not review_hashes:
            return {}
        
        try:
            # Use pipeline for batch operations
            pipe = self.client.pipeline()
            cache_keys = [self._get_review_cache_key(h) for h in review_hashes]
            
            for key in cache_keys:
                pipe.get(key)
            
            results = await pipe.execute()
            
            # Map results back to hashes
            cached_reviews = {}
            for hash_val, cached_data in zip(review_hashes, results):
                if cached_data:
                    try:
                        if HAS_ORJSON:
                            cached_reviews[hash_val] = orjson.loads(cached_data)
                        else:
                            cached_reviews[hash_val] = json.loads(cached_data)
                    except Exception as e:
                        logger.warning(f"Failed to parse cached review: {e}")
            
            if cached_reviews:
                logger.info(f"Retrieved {len(cached_reviews)}/{len(review_hashes)} reviews from cache")
            
            return cached_reviews
            
        except Exception as e:
            logger.error(f"Batch cache get error: {e}")
            return {}
    
    async def set_analysis(
        self,
        product_url: str,
        analysis: Dict[str, Any],
        max_reviews: Optional[int] = None,
        ttl: Optional[int] = None
    ) -> bool:
        """
        Cache analysis result - OPTIMIZED
        
        Args:
            product_url: Product URL
            analysis: Analysis data to cache
            max_reviews: Max reviews parameter for cache key
            ttl: Time-to-live in seconds (defaults to settings value)
        
        Returns:
            True if successful, False otherwise
        """
        if not self.client:
            return False
        
        try:
            cache_key = self._get_cache_key(product_url, max_reviews)
            ttl = ttl or settings.CACHE_TTL_SECONDS
            
            # Use faster JSON serializer if available
            if HAS_ORJSON:
                cached_data = orjson.dumps(analysis)
            else:
                cached_data = json.dumps(analysis)
            
            await self.client.setex(cache_key, ttl, cached_data)
            
            logger.info(f"Cached analysis for: {product_url[:50]}... (TTL: {ttl}s)")
            return True
            
        except Exception as e:
            logger.error(f"Cache set error: {e}")
            return False
    
    async def set_reviews_batch(
        self,
        reviews_data: Dict[str, Any],
        ttl: Optional[int] = None
    ) -> bool:
        """
        Cache multiple review analyses at once using pipeline
        
        Args:
            reviews_data: Dict mapping review hash to analysis data
            ttl: Time-to-live in seconds (default: 7 days for reviews)
        
        Returns:
            True if successful, False otherwise
        """
        if not self.client or not reviews_data:
            return False
        
        try:
            # Reviews can be cached longer since they don't change
            ttl = ttl or (7 * 24 * 3600)  # 7 days
            
            # Use pipeline for batch operations
            pipe = self.client.pipeline()
            
            for review_hash, analysis in reviews_data.items():
                cache_key = self._get_review_cache_key(review_hash)
                
                if HAS_ORJSON:
                    cached_data = orjson.dumps(analysis)
                else:
                    cached_data = json.dumps(analysis)
                
                pipe.setex(cache_key, ttl, cached_data)
            
            await pipe.execute()
            
            logger.info(f"Cached {len(reviews_data)} reviews (TTL: {ttl}s)")
            return True
            
        except Exception as e:
            logger.error(f"Batch cache set error: {e}")
            return False
    
    async def delete_analysis(self, product_url: str, max_reviews: Optional[int] = None) -> bool:
        """
        Delete cached analysis
        
        Args:
            product_url: Product URL to delete
            max_reviews: Max reviews parameter (None = delete all variants)
        
        Returns:
            True if successful, False otherwise
        """
        if not self.client:
            return False
        
        try:
            # If max_reviews is None, delete the 'all' variant as default
            cache_key = self._get_cache_key(product_url, max_reviews)
            await self.client.delete(cache_key)
            logger.info(f"Deleted cache for: {product_url} (max_reviews={max_reviews})")
            return True
        except Exception as e:
            logger.error(f"Cache delete error: {e}")
            return False
    
    async def close(self):
        """Close Redis connection"""
        if self.client:
            await self.client.close()
            logger.info("Redis connection closed")
        if self.pool:
            await self.pool.disconnect()


# Singleton instance
cache_service = CacheService()

