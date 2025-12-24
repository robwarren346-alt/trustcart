"""
Configuration management using environment variables
"""
import os
from functools import lru_cache
from pathlib import Path
from typing import Optional, Tuple

from dotenv import load_dotenv

DEFAULT_BASE_DIR = Path(__file__).resolve().parents[2]

# Load .env from the service root if present
load_dotenv(DEFAULT_BASE_DIR / ".env")


class Settings:
    """Application settings"""

    # App config
    APP_NAME: str = "TrustCart AI Service"
    APP_VERSION: str = "0.3.0"
    DEBUG: bool = os.getenv("DEBUG", "false").lower() == "true"

    # Paths
    BASE_DIR: Path = Path(os.getenv("BASE_DIR", str(DEFAULT_BASE_DIR)))
    DATA_DIR: Path = Path(os.getenv("DATA_DIR", str(BASE_DIR / "data")))
    STATIC_DIR: Path = Path(os.getenv("STATIC_DIR", str(BASE_DIR / "static")))
    INDEX_FILENAME: str = os.getenv("INDEX_FILENAME", "index.html")

    # Ollama AI config
    OLLAMA_HOST: str = os.getenv("OLLAMA_HOST", "http://localhost:11434")
    OLLAMA_MODEL: str = os.getenv("OLLAMA_MODEL", "tinyllama")
    OLLAMA_FALLBACK_MODEL: str = os.getenv("OLLAMA_FALLBACK_MODEL", "tinyllama")

    # Redis/Upstash config
    REDIS_URL: Optional[str] = os.getenv("REDIS_URL")
    REDIS_PASSWORD: Optional[str] = os.getenv("REDIS_PASSWORD")

    # Local storage config
    HISTORY_FILENAME: str = os.getenv("HISTORY_FILENAME", "history.json")
    HISTORY_MAX_ENTRIES: int = int(os.getenv("HISTORY_MAX_ENTRIES", "200"))

    # Analysis config
    MAX_REVIEWS_DEFAULT: int = int(os.getenv("MAX_REVIEWS_DEFAULT", "50"))  # Faster default
    MAX_REVIEWS_HARD_LIMIT: int = int(os.getenv("MAX_REVIEWS_HARD_LIMIT", "500"))
    CACHE_TTL_SECONDS: int = int(os.getenv("CACHE_TTL_SECONDS", "3600"))  # 1 hour
    # Timeout settings removed - analysis runs without time limits
    
    # AI Optimization config
    AI_BATCH_SIZE_SMALL: int = int(os.getenv("AI_BATCH_SIZE_SMALL", "5"))
    AI_BATCH_SIZE_MEDIUM: int = int(os.getenv("AI_BATCH_SIZE_MEDIUM", "8"))
    AI_BATCH_SIZE_LARGE: int = int(os.getenv("AI_BATCH_SIZE_LARGE", "10"))
    AI_MAX_CONCURRENT_BATCHES: int = int(os.getenv("AI_MAX_CONCURRENT_BATCHES", "5"))  # TinyLlama can handle more
    # Batch timeout removed - batches process without time limits
    AI_ENABLE_REVIEW_CACHE: bool = os.getenv("AI_ENABLE_REVIEW_CACHE", "true").lower() == "true"
    AI_LOW_MEMORY_MODE: bool = os.getenv("AI_LOW_MEMORY_MODE", "false").lower() == "true"  # Force low memory mode
    
    # Rate limiting
    MAX_REQUEST_SIZE_MB: int = int(os.getenv("MAX_REQUEST_SIZE_MB", "10"))
    MAX_RESPONSE_SIZE_MB: int = int(os.getenv("MAX_RESPONSE_SIZE_MB", "50"))

    # Per-IP rate limiting for expensive endpoints
    RATE_LIMIT_ANALYZE_WINDOW_SECONDS: int = int(
        os.getenv("RATE_LIMIT_ANALYZE_WINDOW_SECONDS", "300")
    )  # 5 minutes
    RATE_LIMIT_ANALYZE_MAX_REQUESTS: int = int(
        os.getenv("RATE_LIMIT_ANALYZE_MAX_REQUESTS", "30")
    )  # 30 analyzes per window per IP

    # URL safety config
    ALLOWED_URL_SCHEMES: Tuple[str, ...] = tuple(
        os.getenv("ALLOWED_URL_SCHEMES", "https,http").split(",")
    )
    BLOCK_PRIVATE_NETWORKS: bool = os.getenv("BLOCK_PRIVATE_NETWORKS", "true").lower() == "true"

    @property
    def storage_file_path(self) -> Path:
        return self.DATA_DIR / self.HISTORY_FILENAME

    @property
    def static_index_path(self) -> Path:
        return self.STATIC_DIR / self.INDEX_FILENAME

    @property
    def is_configured(self) -> bool:
        """Check if critical settings are configured"""
        return bool(self.OLLAMA_HOST and self.OLLAMA_MODEL)


@lru_cache()
def get_settings() -> Settings:
    """Get cached settings instance"""
    return Settings()

