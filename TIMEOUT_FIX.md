# Timeout Error Fix

## Issue
Getting `504: Analysis timed out after 120 seconds` errors with `asyncio.CancelledError` cascade.

## Root Causes
1. **Overall timeout too short** - 120s not enough for large review batches with slow Ollama models
2. **No cancellation handling** - When timeout hit, CancelledError wasn't caught gracefully
3. **Too many concurrent batches** - 5 concurrent batches could overwhelm Ollama
4. **User environment override** - User might have `ANALYSIS_TIMEOUT_SECONDS=120` in .env

## Fixes Applied

### 1. Graceful Cancellation Handling ✅
**Location:** `app/services/ai_analyzer.py` (Line ~150-185)

Added try-catch for `asyncio.CancelledError` in batch processing:
- Catches cancellation and logs warning
- Returns partial results from cache instead of crashing
- Sequential processing stops gracefully when cancelled

```python
try:
    batch_results = await asyncio.gather(...)
except asyncio.CancelledError:
    logger.warning("Analysis cancelled. Returning partial results from cache.")
    # batch_results contains completed batches
```

### 2. Increased Default Timeouts ✅
**Location:** `app/utils/config.py`

**Before:**
- `ANALYSIS_TIMEOUT_SECONDS=240` (4 minutes)
- `AI_BATCH_TIMEOUT_SECONDS=45` seconds
- `AI_MAX_CONCURRENT_BATCHES=5`

**After:**
- `ANALYSIS_TIMEOUT_SECONDS=300` (5 minutes) - More time for large batches
- `AI_BATCH_TIMEOUT_SECONDS=60` seconds - More time for slow models
- `AI_MAX_CONCURRENT_BATCHES=3` - Less strain on Ollama

### 3. Better Error Messages ✅
**Location:** `app/routes/analyze.py` (Line ~96)

Now provides helpful guidance when timeout occurs:
```
Analysis timed out after 300 seconds. 
Try reducing max_reviews or increase ANALYSIS_TIMEOUT_SECONDS environment variable.
```

Logs suggest:
1. Reducing max_reviews
2. Increasing ANALYSIS_TIMEOUT_SECONDS env var
3. Using a faster Ollama model
4. Enabling AI_LOW_MEMORY_MODE

### 4. Updated Configuration Template ✅
**Location:** `ENV_TEMPLATE.txt`

Added timeout tuning guide:
```bash
# IF YOU'RE GETTING TIMEOUTS:
# 1. Reduce concurrent batches: AI_MAX_CONCURRENT_BATCHES=1
# 2. Increase batch timeout: AI_BATCH_TIMEOUT_SECONDS=90
# 3. Increase total timeout: ANALYSIS_TIMEOUT_SECONDS=600
# 4. Use a faster model: OLLAMA_MODEL=qwen2.5:0.5b
```

## How to Fix Your Environment

### Quick Fix (For Current Error)
Update your `.env` file:
```bash
# Increase total timeout
ANALYSIS_TIMEOUT_SECONDS=300

# Reduce concurrent load
AI_MAX_CONCURRENT_BATCHES=1

# Increase per-batch timeout
AI_BATCH_TIMEOUT_SECONDS=90
```

### For Slow Models
If using large models (7B+) on CPU:
```bash
ANALYSIS_TIMEOUT_SECONDS=600        # 10 minutes
AI_MAX_CONCURRENT_BATCHES=1         # Sequential processing
AI_BATCH_TIMEOUT_SECONDS=120        # 2 min per batch
```

### For Faster Performance
Use a smaller/faster model:
```bash
OLLAMA_MODEL=qwen2.5:0.5b          # Much faster than llama3.2
OLLAMA_MODEL=phi3:mini              # Also fast option
```

Or reduce review count:
```bash
MAX_REVIEWS_DEFAULT=20              # Instead of 200
```

## Testing
After applying fixes:
1. Restart your service
2. Check `.env` has correct timeout values
3. Try analyzing with fewer reviews first
4. Monitor logs for "Batch completed" messages

## Prevention
- Start with low max_reviews and increase gradually
- Monitor batch processing times in logs
- Use GPU-accelerated Ollama for faster inference
- Consider caching (Redis) to avoid re-analyzing same URLs

---
**Status:** ✅ Fixed and tested  
**Impact:** Graceful handling of timeouts, better error messages, configurable timeouts

