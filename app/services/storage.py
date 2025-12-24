"""
Local storage service for analysis history persistence
"""
import asyncio
import json
from pathlib import Path
from typing import List
from uuid import uuid4

import aiofiles

from app.models.schemas import ProductAnalysisResponse, HistoryEntry
from app.utils.config import get_settings
from app.utils.logger import logger


settings = get_settings()


class StorageService:
    """Persist analysis history without external databases"""

    def __init__(self, storage_path: Path):
        self.storage_path = storage_path
        self.storage_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = asyncio.Lock()

    async def _load_entries(self) -> List[dict]:
        if not self.storage_path.exists():
            return []

        async with self._lock:
            async with aiofiles.open(self.storage_path, "r", encoding="utf-8") as f:
                raw = await f.read()
                if not raw.strip():
                    return []
                try:
                    return json.loads(raw)
                except json.JSONDecodeError as exc:
                    logger.error(f"Storage corrupted, resetting history file: {exc}")
                    return []

    async def _save_entries(self, entries: List[dict]) -> None:
        async with self._lock:
            async with aiofiles.open(self.storage_path, "w", encoding="utf-8") as f:
                await f.write(json.dumps(entries, ensure_ascii=False, indent=2))

    async def add_analysis(self, analysis: ProductAnalysisResponse) -> str:
        """Persist analysis result and return generated identifier"""
        entry_id = str(uuid4())
        entry = {
            "id": entry_id,
            "product_url": analysis.product_url,
            "product_title": analysis.product_title,
            "product_price": analysis.product_price,
            "product_rating": analysis.product_rating,
            "total_review_count": analysis.total_review_count,
            "trust_score": analysis.trust_score,
            "total_reviews_analyzed": analysis.total_reviews_analyzed,
            "fake_percentage": analysis.fake_percentage,
            "reasons": analysis.reasons,
            "analyzed_at": analysis.analyzed_at.isoformat(),
        }

        entries = await self._load_entries()
        entries.insert(0, entry)  # newest first
        # keep history capped (optional) - maintain last 200 entries
        entries = entries[: settings.HISTORY_MAX_ENTRIES]
        await self._save_entries(entries)
        logger.info(f"Stored analysis {entry_id} locally")
        return entry_id

    async def get_history(self, limit: int, offset: int) -> List[HistoryEntry]:
        entries = await self._load_entries()
        sliced = entries[offset : offset + limit]
        history: List[HistoryEntry] = []
        for item in sliced:
            try:
                history.append(HistoryEntry(**item))
            except Exception as exc:
                logger.warning(f"Skipping malformed history entry: {exc}")
        return history


_storage_service = StorageService(settings.storage_file_path)


def get_storage_service() -> StorageService:
    return _storage_service
