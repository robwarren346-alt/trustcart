# Bug Fixes - Scraper → AI Pipeline

## Date: November 22, 2025

### Bugs Found and Fixed:

#### 1. **Division by Zero in AI Analyzer** ❌ → ✅
**Location:** `app/services/ai_analyzer.py` (Line ~174)

**Problem:** When calculating weighted trust score, if all reviews had 0 length text, `total_weight` would be 0, causing a division by zero error.

**Fix:** Added check for `total_weight > 0` and fallback to simple average if all reviews are empty.

```python
if total_weight > 0:
    weighted_score = sum(...) / total_weight
else:
    overall_score = sum(a.trust_score for a in all_analyses) / len(all_analyses)
```

---

#### 2. **Empty/Invalid Reviews Not Filtered** ❌ → ✅
**Location:** `app/services/ai_analyzer.py` (Line ~67)

**Problem:** Reviews with empty or very short text (< 10 chars) were being sent to AI analyzer, wasting tokens and API calls.

**Fix:** Added validation at start of `analyze_reviews()` to filter out invalid reviews:
- Check if review is non-empty string
- Minimum length of 10 characters
- Strip whitespace
- Log skipped reviews

---

#### 3. **Cache Key Doesn't Include max_reviews Parameter** ❌ → ✅
**Location:** `app/services/cache.py` (Line ~68)

**Problem:** Cache key only used product URL, not `max_reviews`. This meant:
- Request for 10 reviews → cached
- Request for 50 reviews → returns cached result with only 10 reviews ❌

**Fix:** Updated cache key generation to include `max_reviews`:
```python
cache_input = f"{product_url}:{max_reviews if max_reviews else 'all'}"
```

Updated all cache methods (`get_analysis`, `set_analysis`, `delete_analysis`) to accept and pass `max_reviews` parameter.

---

#### 4. **Fallback Scraper Logic Error** ❌ → ✅
**Location:** `app/services/scraper.py` (Line ~477)

**Problem:** Code checked `'\n' in chunk` after already splitting by newlines, which would never be true.

```python
if len(combined_text) >= 30 or '\n' in chunk:  # ❌ Always false!
```

**Fix:** Removed the useless newline check:
```python
if len(combined_text) >= 30:  # ✅ Only check length
```

---

#### 5. **Review Truncation Too Aggressive** ❌ → ✅
**Location:** `app/services/ai_analyzer.py` (Line ~363)

**Problem:** Reviews were truncated to 500 characters before AI analysis, potentially losing important context for fake review detection.

**Fix:** Increased truncation limit to 800 characters for better analysis quality.

---

#### 6. **Unsafe Default Index in Parsing** ❌ → ✅
**Location:** `app/services/ai_analyzer.py` (Line ~439)

**Problem:** When parsing AI response, missing index would default to 0, potentially causing wrong review mapping.

```python
index = item.get("i", item.get("review_index", 0))  # ❌ Defaults to 0!
```

**Fix:** Check for None explicitly and skip invalid items:
```python
index = item.get("i", item.get("review_index"))
if index is None:
    logger.warning(f"Skipping analysis item with missing index")
    continue
```

---

#### 7. **No Validation in Analyze Route** ❌ → ✅
**Location:** `app/routes/analyze.py` (Line ~139)

**Problem:** Reviews were passed directly to AI analyzer without checking if they contained valid text.

**Fix:** Added validation to filter reviews before AI analysis:
```python
review_texts = []
for r in product_data.reviews:
    if r.review_text and len(r.review_text.strip()) >= 10:
        review_texts.append(r.review_text.strip())

if not review_texts:
    raise ValueError("No valid reviews found (all reviews too short or empty)")
```

---

## Testing Recommendations:

1. **Test empty reviews:** Try analyzing a product with very short/empty review texts
2. **Test cache with different limits:** Request same URL with different `max_reviews` values
3. **Test edge cases:** Products with 0 reviews, all 1-char reviews, etc.
4. **Load test:** Ensure no memory errors with concurrent requests

## Impact:

- ✅ **Better error handling** - No more crashes from division by zero
- ✅ **Token efficiency** - Skip invalid reviews, save API costs
- ✅ **Correct caching** - Cache respects max_reviews parameter
- ✅ **Better AI analysis** - More context (800 chars vs 500)
- ✅ **Safer parsing** - No wrong review mappings
- ✅ **Cleaner code** - Removed dead logic

All fixes maintain backward compatibility and improve system robustness! 🚀

