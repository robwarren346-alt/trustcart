# TrustCart AI Prompt System

## Overview
The TrustCart AI system uses a sophisticated two-stage approach to analyze product reviews and detect fake/manipulated content.

## System Architecture

### Stage 1: Individual Review Analysis (Ollama AI)
**Purpose:** Analyze each review for authenticity patterns  
**Method:** Batch processing with JSON output  
**Location:** `app/services/ai_analyzer.py`

### Stage 2: Narrative Summary Generation (Python Logic)
**Purpose:** Generate professional narrative summaries  
**Method:** Intelligent aggregation and formatting  
**Location:** `app/services/ai_analyzer.py` → `summarize_findings()`

## Stage 1: AI Analysis Prompt

### System Message (Ollama)
```
You are TrustCart's Review Analysis AI.

Your job is to analyze product reviews, detect fake or manipulated reviews, and identify suspicious patterns.

Analyze reviews deeply using:
- Linguistic patterns (generic language, repetition, AI-generated text)
- Timing patterns (review clusters, suspicious dates)
- Reviewer behavior (posting frequency, authenticity signals)
- Content quality (detail level, specificity, genuine experiences)

Be objective, precise, and professional. Output only valid JSON in the requested format.
```

### User Prompt Template
```
Analyze each review for authenticity. Look for:
- Generic/repetitive language
- AI-generated patterns
- Suspicious timing
- Lack of specific details
- Fake review indicators

Output ONLY valid JSON:
{"r":[{"i":0,"s":0.8,"f":0,"flags":["issue1","issue2"]}]}

Keys:
- i: review index (0-based)
- s: trust score 0.0-1.0 (1.0=genuine, 0.0=fake)
- f: is_fake (1=fake, 0=genuine)
- flags: array of specific issues found (or empty if clean)

Reviews to analyze:

0: [review text 1]
1: [review text 2]
2: [review text 3]
...

Output JSON now:
```

### AI Response Format
```json
{
  "r": [
    {
      "i": 0,
      "s": 0.85,
      "f": 0,
      "flags": []
    },
    {
      "i": 1,
      "s": 0.45,
      "f": 1,
      "flags": ["Generic language", "Suspiciously short"]
    },
    {
      "i": 2,
      "s": 0.90,
      "f": 0,
      "flags": []
    }
  ]
}
```

## Stage 2: Narrative Generation

### Process
1. Aggregate AI results (count fake reviews, calculate percentages)
2. Detect positive signals (verified purchases, detailed reviews, etc.)
3. Convert technical flags to readable descriptions
4. Generate trust-level narrative
5. Create final verdict recommendation

### Output Structure
```
Product: [Product Name]

Trust Score: [X]/100

Fake Review Detection Summary

📊 Overall Verdict
[Narrative assessment based on trust score]

⚠️ Suspicious Review Ratio: [X]%

✅ What Appears Legitimate
  • [Positive signal 1]
  • [Positive signal 2]
  • [Positive signal 3]

🚨 What Appears Suspicious
  • [Concern 1]
  • [Concern 2]
  • [Concern 3]

🎯 Final Verdict
[Clear recommendation with context]
```

## Trust Score Calculation

### Formula
```python
# Weighted average based on review length
total_weight = sum(len(review.text) for review in reviews)
weighted_score = sum(
    review.trust_score * len(review.text) 
    for review in reviews
) / total_weight

trust_score = weighted_score * 100  # Convert to 0-100 scale
```

### Trust Level Narratives

| Score Range | Overall Verdict |
|------------|----------------|
| **80-100** | "The vast majority of reviews appear genuine, with strong indicators of authentic customer experiences." |
| **70-79** | "Most reviews appear genuine, with only minor inconsistencies detected." |
| **60-69** | "The majority of reviews appear genuine, with a moderate amount showing suspicious patterns." |
| **50-59** | "Reviews show mixed signals - roughly half appear genuine while others raise concerns." |
| **40-49** | "Significant concerns detected - many reviews display characteristics typical of fake or manipulated content." |
| **0-39** | "High likelihood of review manipulation - the majority of reviews show strong indicators of being fake or incentivized." |

### Final Verdict Recommendations

| Score Range | Final Verdict |
|------------|---------------|
| **75-100** | "The product appears generally trustworthy with predominantly authentic customer reviews." |
| **60-74** | "The product appears moderately trustworthy, though some reviews show signs of manipulation. Exercise normal caution." |
| **40-59** | "Exercise caution - while some reviews appear genuine, there are significant indicators of review manipulation." |
| **0-39** | "High risk of review manipulation detected. Recommend verifying product quality through alternative sources before purchase." |

## Signal Detection

### Legitimate Signals (Positive)
✅ Reviews include detailed product usage experiences (X genuine reviews)  
✅ Multiple verified purchase reviews with consistent experiences  
✅ Detailed descriptions with specific product features mentioned  
✅ Balanced rating distribution suggests authentic customer feedback  

### Suspicious Signals (Negative)
🚨 Repeated phrases and generic language across X reviews  
🚨 Unusually brief reviews lacking specific details (X instances)  
🚨 Reviewers showing abnormal posting patterns (X reviews)  
🚨 High concentration of potentially fake reviews (X% flagged)  

### Technical Flag Translations

| AI Flag | Readable Description |
|---------|---------------------|
| "generic language" | "Repeated phrases and generic language across X reviews." |
| "short review" | "Unusually brief reviews lacking specific details (X instances)." |
| "suspicious pattern" | "Reviewers showing abnormal posting patterns (X reviews)." |
| "AI-generated" | "Content showing AI-generated text patterns (X reviews)." |
| "duplicate" | "Duplicate or near-duplicate review content detected (X reviews)." |

## Integration with Scraper Data

The AI analysis is combined with scraper-detected issues:

### Product-Level Flags
- Duplicate reviews found
- Review clustering (timing)
- Rating distribution anomalies
- Image inconsistencies

### Seller-Level Flags
- New seller concerns
- Missing refund policy
- Contact information issues
- Store age warnings

These are intelligently merged into the "What Appears Suspicious" section.

## Configuration

### Environment Variables
```bash
# AI Model Selection
OLLAMA_HOST=http://localhost:11434
OLLAMA_MODEL=llama3.2
OLLAMA_FALLBACK_MODEL=llama3.2

# Batch Processing
AI_BATCH_SIZE_SMALL=5
AI_BATCH_SIZE_MEDIUM=8
AI_BATCH_SIZE_LARGE=10
AI_MAX_CONCURRENT_BATCHES=3
AI_BATCH_TIMEOUT_SECONDS=60

# Memory Management
AI_LOW_MEMORY_MODE=false
AI_ENABLE_REVIEW_CACHE=true
```

### Performance Tuning
- **Batch Size:** Smaller batches = slower but more stable
- **Concurrent Batches:** More concurrency = faster but higher resource usage
- **Low Memory Mode:** Enable for systems with <2GB RAM
- **Cache:** Reuses analysis for identical reviews

## Testing

### Manual Test
```bash
# Test the AI analyzer directly
python3 -c "
import asyncio
from app.services.ai_analyzer import get_ai_analyzer_service

async def test():
    ai = get_ai_analyzer_service()
    reviews = [
        'Amazing product! Best purchase ever!',
        'This product exceeded my expectations. The build quality is excellent and it performs exactly as advertised.',
        'good product'
    ]
    results, score = await ai.analyze_reviews(reviews)
    summary = ai.summarize_findings(results, score)
    print(f'Trust Score: {score*100:.0f}/100')
    print(f'Overall: {summary[\"overall_verdict\"]}')
    print(f'Suspicious: {summary[\"suspicious_percentage\"]:.0f}%')

asyncio.run(test())
"
```

### Expected Behavior
- **High-quality, detailed reviews** → High trust scores (0.8-1.0)
- **Generic, short reviews** → Low trust scores (0.3-0.6)
- **AI-generated patterns** → Flagged as fake
- **Mixed reviews** → Balanced narrative output

## Troubleshooting

### AI Returns Empty/Invalid JSON
- **Cause:** Model timeout or parsing error
- **Solution:** Check Ollama logs, reduce batch size, increase timeout

### All Reviews Flagged as Fake
- **Cause:** Overly aggressive detection
- **Solution:** Review scraper output quality, check review text content

### Inconsistent Results
- **Cause:** Model variation or caching
- **Solution:** Use temperature=0.1 for consistency, check cache hit rate

### Slow Performance
- **Cause:** Large batches, slow model, CPU-only
- **Solution:** Reduce batch size, use faster model (qwen2.5:0.5b), enable GPU

## Best Practices

1. **Always validate scraper output** - Garbage in = garbage out
2. **Monitor AI response times** - Adjust batch sizes if timing out
3. **Review cache hit rates** - High cache = faster, cheaper
4. **Test with real products** - Verify output quality regularly
5. **Update prompts carefully** - Test thoroughly before deploying

---

**Status:** ✅ Production-ready  
**Last Updated:** November 22, 2025  
**Version:** 2.0 (Narrative Output)

