"""
AI analysis service using Ollama for fake review detection
OPTIMIZED VERSION: Concurrent batching, better prompts, faster parsing
"""
import asyncio
import json
import hashlib
import logging
from typing import List, Tuple, Optional, Dict, Any
from collections import defaultdict, OrderedDict

import ollama

try:
    import orjson
    HAS_ORJSON = True
except ImportError:
    HAS_ORJSON = False

from app.utils.config import get_settings
from app.utils.logger import logger
from app.utils.ai_validator import validate_raw_ai_response
from app.models.schemas import ReviewAnalysis


settings = get_settings()


class AIAnalyzerService:
    """Service for analyzing reviews using Ollama AI - OPTIMIZED"""

    def __init__(self):
        if not settings.OLLAMA_HOST:
            logger.error("Ollama host not configured")
            raise ValueError("Ollama host is required")

        self.client = ollama.Client(host=settings.OLLAMA_HOST)
        self.model_candidates = []
        for candidate in [settings.OLLAMA_MODEL, settings.OLLAMA_FALLBACK_MODEL]:
            if candidate and candidate not in self.model_candidates:
                self.model_candidates.append(candidate)

        if not self.model_candidates:
            raise ValueError("No Ollama model configured. Set OLLAMA_MODEL or OLLAMA_FALLBACK_MODEL")

        self.model_index = 0
        self.model_name = self.model_candidates[0]
        
        # In-memory cache for review analyses (keyed by review hash) with simple LRU eviction
        self._review_cache: "OrderedDict[str, ReviewAnalysis]" = OrderedDict()
        self._review_cache_max_size: int = 5000
        self._cache_hits = 0
        self._cache_misses = 0
        
        # Adaptive memory management
        self._memory_errors = 0
        self._current_batch_size = None
        self._low_memory_mode = settings.AI_LOW_MEMORY_MODE
        
        if self._low_memory_mode:
            logger.warning("⚠️ Low memory mode ENABLED - using conservative settings")
        
        logger.info("Ollama AI using model: %s at %s", self.model_name, settings.OLLAMA_HOST)
    
    def _hash_review(self, review_text: str) -> str:
        """Generate hash for review caching"""
        return hashlib.md5(review_text.encode('utf-8')).hexdigest()

    def _cache_review(self, review_hash: str, analysis: ReviewAnalysis) -> None:
        """
        Store a review analysis in the local cache with basic LRU eviction.
        """
        if review_hash in self._review_cache:
            # Refresh position
            self._review_cache.move_to_end(review_hash)
        self._review_cache[review_hash] = analysis

        # Enforce max size
        if len(self._review_cache) > self._review_cache_max_size:
            # Pop least recently used item
            self._review_cache.popitem(last=False)

    async def analyze_reviews(
        self,
        reviews: List[str]
    ) -> Tuple[List[ReviewAnalysis], float]:
        """
        Analyze a list of reviews for authenticity - OPTIMIZED VERSION
        
        Optimizations:
        - Check cache first for each review
        - Larger batch sizes (5-8 reviews per call)
        - Concurrent batch processing
        - Faster JSON parsing with orjson
        """
        if not reviews:
            logger.warning("No reviews provided for analysis")
            return [], 0.0
        
        # Validate and clean reviews before processing
        valid_reviews = []
        valid_indices = []
        for idx, review in enumerate(reviews):
            if review and isinstance(review, str) and len(review.strip()) >= 10:
                valid_reviews.append(review.strip())
                valid_indices.append(idx)
            else:
                logger.debug(f"Skipping invalid review at index {idx} (too short or empty)")
        
        if not valid_reviews:
            logger.warning("No valid reviews found after filtering")
            return [], 0.0
        
        import time
        start_time = time.time()
        
        logger.info("Analyzing %d valid reviews (filtered from %d) with Ollama AI (optimized)", 
                   len(valid_reviews), len(reviews))
        
        # Step 1: Check cache for each valid review
        cache_check_start = time.time()
        cached_analyses = []
        reviews_to_analyze = []
        review_indices = []
        
        for idx, review in enumerate(valid_reviews):
            review_hash = self._hash_review(review)
            if review_hash in self._review_cache:
                cached_analyses.append((valid_indices[idx], self._review_cache[review_hash]))
                # Move to end to mark as recently used
                self._review_cache.move_to_end(review_hash)
                self._cache_hits += 1
            else:
                reviews_to_analyze.append(review)
                review_indices.append(valid_indices[idx])
                self._cache_misses += 1
        
        cache_check_time = time.time() - cache_check_start
        logger.info(f"Cache check completed in {cache_check_time:.2f}s")
        
        if self._cache_hits > 0:
            logger.info(f"Cache hits: {self._cache_hits}, misses: {self._cache_misses} "
                       f"({self._cache_hits/(self._cache_hits+self._cache_misses)*100:.1f}% hit rate)")
        
        # Step 2: Analyze remaining reviews with CONCURRENT batching
        batch_processing_start = time.time()
        batch_size = self._get_optimal_batch_size(len(reviews_to_analyze))
        logger.info(f"Using batch size: {batch_size} for {len(reviews_to_analyze)} uncached reviews")
        
        # Determine concurrency limit based on memory mode
        if self._low_memory_mode:
            max_concurrent = 1  # Sequential in low memory
            logger.info("Low memory mode: Processing batches sequentially")
        else:
            # REALISTIC CONCURRENCY - don't overwhelm Ollama
            max_concurrent = min(4, settings.AI_MAX_CONCURRENT_BATCHES, 
                               (len(reviews_to_analyze) // batch_size) + 1)
        
        # Create concurrent tasks for all batches
        tasks = []
        for i in range(0, len(reviews_to_analyze), batch_size):
            batch = reviews_to_analyze[i:i + batch_size]
            batch_idx = review_indices[i:i + batch_size]
            tasks.append(self._analyze_batch_with_cache(batch, batch_idx))
        
        logger.info(f"Created {len(tasks)} batch tasks with max concurrency: {max_concurrent}")
        
        # Run batches with controlled concurrency
        batch_results = []
        if tasks:
            try:
                if max_concurrent == 1:
                    # Sequential processing for low memory
                    for idx, task in enumerate(tasks):
                        logger.info(f"Processing batch {idx+1}/{len(tasks)}...")
                        try:
                            result = await task
                            batch_results.append(result)
                        except Exception as e:
                            logger.error(f"Batch {idx+1} failed: {e}")
                            break
                else:
                    # Concurrent processing with semaphore
                    sem = asyncio.Semaphore(max_concurrent)
                    
                    async def limited_task(task):
                        async with sem:
                            return await task
                    
                    batch_results = await asyncio.gather(*[limited_task(t) for t in tasks], 
                                                        return_exceptions=True)
            except Exception as e:
                logger.error(f"Analysis error: {e}. Returning partial results from cache.")
                # batch_results will contain whatever was completed
            
            # Flatten results and handle exceptions
            new_analyses = []
            failed_batches = 0
            for result in batch_results:
                if isinstance(result, Exception):
                    logger.error(f"Batch failed with exception: {result}")
                    failed_batches += 1
                    continue
                new_analyses.extend(result)
            
            if failed_batches > 0:
                logger.warning(f"{failed_batches}/{len(tasks)} batches failed")
        else:
            new_analyses = []
        
        batch_processing_time = time.time() - batch_processing_start
        logger.info(f"Batch processing completed in {batch_processing_time:.2f}s")
        
        # Step 3: Combine cached and new analyses in correct order
        all_analyses = [None] * len(reviews)
        
        for idx, analysis in cached_analyses:
            all_analyses[idx] = analysis
        
        for idx, analysis in new_analyses:
            all_analyses[idx] = analysis
            # Cache this analysis
            review_hash = self._hash_review(reviews[idx])
            self._cache_review(review_hash, analysis)
        
        # Fill any missing with defaults (for invalid/skipped reviews)
        for i, analysis in enumerate(all_analyses):
            if analysis is None:
                # Get original review text (might be empty/invalid)
                original_text = reviews[i] if i < len(reviews) else ""
                all_analyses[i] = ReviewAnalysis(
                    review_text=original_text[:1000] if original_text else "[Empty review]",
                    trust_score=0.5,
                    is_fake=False,
                    red_flags=["Review too short or empty - not analyzed"],
                    reasoning="Skipped due to insufficient content"
                )
        
        # Step 4: Calculate overall score
        if all_analyses:
            total_weight = sum(len(a.review_text) for a in all_analyses)
            if total_weight > 0:
                weighted_score = sum(
                    a.trust_score * len(a.review_text) for a in all_analyses
                ) / total_weight
                overall_score = weighted_score
            else:
                # Fallback to simple average if all reviews have 0 length
                overall_score = sum(a.trust_score for a in all_analyses) / len(all_analyses)
        else:
            overall_score = 0.0

        total_time = time.time() - start_time
        logger.info(f"Analysis complete in {total_time:.2f}s. Overall trust score: {overall_score:.2f}, "
                   f"Cache size: {len(self._review_cache)} reviews")
        return all_analyses, overall_score
    
    def _get_optimal_batch_size(self, num_reviews: int) -> int:
        """
        Determine optimal batch size - OPTIMIZED for TinyLlama
        """
        # If we hit memory errors, use conservative sizing
        if self._low_memory_mode or self._memory_errors > 2:
            logger.warning("Low memory mode active - using smaller batches")
            return 4  # Still good for low memory
        
        # If we have a previously successful batch size, use it
        if self._current_batch_size:
            return self._current_batch_size
        
        # TinyLlama is smaller and faster - can handle larger batches
        if num_reviews <= 10:
            return 6  # TinyLlama handles this well
        elif num_reviews <= 50:
            return 8  # Good throughput
        else:
            return 10  # Larger batches work well
    
    async def _analyze_batch_with_cache(
        self, 
        reviews: List[str], 
        indices: List[int]
    ) -> List[Tuple[int, ReviewAnalysis]]:
        """Analyze a batch and return with indices for proper ordering"""
        import time
        start_time = time.time()
        
        try:
            # Reasonable 2-minute timeout per batch
            analyses = await asyncio.wait_for(self._analyze_batch(reviews), timeout=120)
            elapsed = time.time() - start_time
            logger.info(f"Batch of {len(reviews)} reviews completed in {elapsed:.2f}s")
            return list(zip(indices, analyses))
        except asyncio.TimeoutError:
            logger.error(f"Batch of {len(reviews)} reviews exceeded 10-minute limit - likely stuck")
            # Return default analyses for this batch to allow continuation
            return [
                (idx, ReviewAnalysis(
                    review_text=review[:1000],
                    trust_score=0.5,
                    is_fake=False,
                    red_flags=["Analysis took too long - using safe default"],
                    reasoning="Batch processing exceeded time limit"
                ))
                for idx, review in zip(indices, reviews)
            ]

    async def _analyze_batch(self, reviews: List[str]) -> List[ReviewAnalysis]:
        """Analyze a batch of reviews with adaptive memory handling"""
        prompt = self._create_analysis_prompt(reviews)

        try:
            response = await self._generate_content(prompt)
            
            # Extract content from Ollama response
            if isinstance(response, dict):
                result_text = response.get('message', {}).get('content', '')
            else:
                result_text = str(response)
            
            # Log what we actually got
            logger.info(f"Raw response length: {len(result_text)} chars")
            logger.debug(f"First 200 chars: {result_text[:200]}")
            
            # Validate raw AI response BEFORE parsing
            # This prevents logs/errors/HTML from reaching users
            validation_result = validate_raw_ai_response(result_text)
            if validation_result["valid"] == "false":
                logger.error(f"Raw AI response validation failed: {validation_result['error']}")
                raise ValueError("AI returned invalid response format")
            
            # Check if response looks valid (secondary heuristic)
            if "analysis failed" in result_text.lower() or "using default" in result_text.lower():
                logger.warning("AI returned fallback/error message instead of proper analysis")
            
            if not result_text or len(result_text) < 10:
                logger.error(f"Empty or too short response! Full response: {response}")
                raise ValueError("Model returned empty response")
            
            analyses = self._parse_analysis_response(reviews, result_text)
            
            # Success! Remember this batch size worked
            if len(reviews) > 0:
                self._current_batch_size = len(reviews)
            
            return analyses

        except Exception as exc:
            message = str(exc).lower()
            logger.error(f"Batch analysis error: {exc}")
            logger.error(f"Error type: {type(exc).__name__}")
            
            # Detect memory errors and enable low-memory mode
            if any(keyword in message for keyword in ["memory", "out of memory", "oom", "ram"]):
                self._memory_errors += 1
                self._low_memory_mode = True
                logger.warning(f"⚠️ Memory error detected ({self._memory_errors} total). "
                             f"Enabling low-memory mode with smaller batches.")
                
                # If batch size > 2, retry with smaller batch
                if len(reviews) > 2:
                    logger.info(f"Retrying batch of {len(reviews)} reviews as smaller batches...")
                    # Split into individual reviews
                    split_analyses = []
                    for review in reviews:
                        try:
                            single_result = await self._analyze_batch([review])
                            split_analyses.extend(single_result)
                        except Exception:
                            # Even single review failed, use fallback
                            split_analyses.append(ReviewAnalysis(
                                review_text=review[:1000],
                                trust_score=0.5,
                                is_fake=False,
                                red_flags=["Memory error - using default"],
                                reasoning="Insufficient memory"
                            ))
                    return split_analyses

            if any(token in message for token in ["404", "not found", "unsupported"]):
                if self._advance_model():
                    logger.warning("Retrying batch with fallback model: %s", self.model_name)
                    return await self._analyze_batch(reviews)

            # Return fallback scores
            return [
                ReviewAnalysis(
                    review_text=review[:1000],
                    trust_score=0.5,
                    is_fake=False,
                    red_flags=["Analysis failed - using default"],
                    reasoning="Could not analyze - API error"
                )
                for review in reviews
            ]

    async def _generate_content(self, prompt: str):
        def _call_model(model_name: str, text: str):
            # Adaptive parameters based on memory mode
            if self._low_memory_mode:
                # Conservative settings for low memory
                options = {
                    'temperature': 0.1,
                    'num_predict': 500,   # Reduced for low memory
                    'num_ctx': 1024,      # Smaller context window
                    'top_p': 0.9,
                    'top_k': 40,
                    'num_thread': 4,      # Fewer threads
                    'num_gpu': 0,         # Disable GPU to save VRAM
                }
                logger.debug("Using low-memory Ollama parameters")
            else:
                # OPTIMIZED FOR TINYLLAMA - lightweight and fast
                options = {
                    'temperature': 0.1,
                    'num_predict': 500,   # TinyLlama is concise
                    'num_ctx': 1024,      # Smaller context is fine
                    'top_p': 0.9,
                    'top_k': 30,
                    'num_thread': 6,      # Good for 4-core CPU
                    'num_gpu': 1,         # Use GPU if available
                }
            
            response = self.client.chat(
                model=model_name,
                messages=[
                    {
                        'role': 'system',
                        'content': '''You are TrustCart's Review Analysis AI.

Your job is to analyze product reviews, detect fake or manipulated reviews, and identify suspicious patterns.

Analyze reviews deeply using:
- Linguistic patterns (generic language, repetition, AI-generated text)
- Timing patterns (review clusters, suspicious dates)
- Reviewer behavior (posting frequency, authenticity signals)
- Content quality (detail level, specificity, genuine experiences)

Be objective, precise, and professional. Output only valid JSON in the requested format.'''
                    },
                    {
                        'role': 'user',
                        'content': text,
                    }
                ],
                options=options
            )
            return response

        return await asyncio.to_thread(_call_model, self.model_name, prompt)

    def _advance_model(self) -> bool:
        if self.model_index + 1 >= len(self.model_candidates):
            logger.error("No additional Ollama fallback models available")
            return False
        self.model_index += 1
        self.model_name = self.model_candidates[self.model_index]
        logger.info("Switched Ollama model to: %s", self.model_name)
        return True

    def _create_analysis_prompt(self, reviews: List[str]) -> str:
        """
        TrustCart-style analysis prompt - professional and thorough
        """
        prompt = """Analyze each review for authenticity. Look for:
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
"""
        for i, review in enumerate(reviews):
            # Keep substantial context for better analysis (800 chars)
            review_text = review[:800] if len(review) > 800 else review
            # Remove extra whitespace for token efficiency
            review_text = ' '.join(review_text.split())
            prompt += f"\n{i}: {review_text}"

        prompt += "\n\nOutput JSON now:"
        return prompt

    def _fast_sanitize_json(self, text: str) -> str:
        """Fast JSON sanitization - optimized for performance"""
        # Quick path: if no backslashes, return as-is
        if '\\' not in text:
            return text
        
        # Replace common invalid escapes with valid ones
        # This is faster than character-by-character scanning
        text = text.replace('\\n', '\\n')  # Already valid
        text = text.replace('\\t', '\\t')  # Already valid
        text = text.replace('\\"', '\\"')  # Already valid
        text = text.replace('\\\\', '\\\\')  # Already valid
        
        # For any remaining backslashes followed by invalid chars, escape them
        import re
        # Match backslash followed by invalid escape char
        text = re.sub(r'\\([^"\\/bfnrtu])', r'\\\\\1', text)
        
        return text
    
    def _parse_analysis_response(
        self,
        reviews: List[str],
        response_text: str
    ) -> List[ReviewAnalysis]:
        """
        Parse AI response - OPTIMIZED VERSION
        - Faster JSON library (orjson)
        - Simplified extraction
        - Handles both compact and verbose formats
        """
        analyses: List[ReviewAnalysis] = []

        try:
            cleaned = response_text.strip()
            
            # Quick removal of markdown blocks
            if "```" in cleaned:
                # Extract content between first ``` pair
                parts = cleaned.split("```")
                if len(parts) >= 3:
                    cleaned = parts[1]
                    if cleaned.startswith("json"):
                        cleaned = cleaned[4:].strip()
            
            # Fast JSON extraction - find first { to last }
            start = cleaned.find('{')
            end = cleaned.rfind('}')
            if start != -1 and end != -1 and end > start:
                cleaned = cleaned[start:end+1]
            else:
                logger.warning("No JSON object found in response")
                raise ValueError("No JSON in response")
            
            # Sanitize
            cleaned = self._fast_sanitize_json(cleaned)
            
            # Parse with faster library if available
            if HAS_ORJSON:
                result = orjson.loads(cleaned)
            else:
                result = json.loads(cleaned)
            
            # Handle both compact format {"r": [...]} and verbose format {"reviews": [...]}
            items = result.get("r", result.get("reviews", []))
            
            for item in items:
                # Handle both compact (i, s, f) and verbose (review_index, trust_score, is_fake) formats
                index = item.get("i", item.get("review_index"))
                
                # Skip items with missing or invalid index
                if index is None:
                    logger.warning(f"Skipping analysis item with missing index: {item}")
                    continue
                    
                if 0 <= index < len(reviews):
                    analyses.append(ReviewAnalysis(
                        review_text=reviews[index][:1000],
                        trust_score=float(item.get("s", item.get("trust_score", 0.5))),
                        is_fake=bool(item.get("f", item.get("is_fake", 0))),
                        red_flags=item.get("flags", item.get("red_flags", [])),
                        reasoning=item.get("reasoning", "AI analysis")[:200]  # Shorter reasoning
                    ))
                else:
                    logger.warning(f"Index {index} out of range for {len(reviews)} reviews")

            # Fill missing analyses with defaults
            while len(analyses) < len(reviews):
                index = len(analyses)
                analyses.append(ReviewAnalysis(
                    review_text=reviews[index][:1000],
                    trust_score=0.5,
                    is_fake=False,
                    red_flags=[],
                    reasoning="Not analyzed"
                ))

        except Exception as exc:
            logger.error(f"Failed to parse AI response: {exc}")
            logger.debug(f"Response text: {response_text[:500]}")
            # Return defaults for all reviews
            analyses = [
                ReviewAnalysis(
                    review_text=review[:1000],
                    trust_score=0.5,
                    is_fake=False,
                    red_flags=[],
                    reasoning="Parsing error"
                )
                for review in reviews
            ]

        return analyses

    def summarize_findings(
        self,
        analyses: List[ReviewAnalysis],
        overall_score: float
    ) -> Dict[str, Any]:
        """Generate sophisticated, narrative-style analysis summary"""
        fake_count = sum(1 for a in analyses if a.is_fake)
        fake_percentage = (fake_count / len(analyses) * 100) if analyses else 0
        genuine_count = len(analyses) - fake_count

        # Overall Verdict (narrative style) - check if AI actually analyzed
        # Detect if we got real AI analysis (not just 0.5 defaults)
        got_real_analysis = any(a.trust_score != 0.5 for a in analyses)

        # Determine analysis mode for API consumers
        if not got_real_analysis and overall_score == 0.5:
            analysis_mode = "fallback"
            overall_verdict = "AI analysis unavailable - using basic pattern detection. Results may be less accurate than full analysis."
        elif overall_score >= 0.8:
            analysis_mode = "full"
            overall_verdict = "The vast majority of reviews appear genuine, with strong indicators of authentic customer experiences."
        elif overall_score >= 0.7:
            analysis_mode = "full"
            overall_verdict = "Most reviews appear genuine, with only minor inconsistencies detected."
        elif overall_score >= 0.6:
            analysis_mode = "full"
            overall_verdict = "The majority of reviews appear genuine, with a moderate amount showing suspicious patterns."
        elif overall_score >= 0.5:
            analysis_mode = "partial"
            overall_verdict = "Reviews show mixed signals - roughly half appear genuine while others raise concerns."
        elif overall_score >= 0.4:
            analysis_mode = "partial"
            overall_verdict = "Significant concerns detected - many reviews display characteristics typical of fake or manipulated content."
        else:
            analysis_mode = "partial"
            overall_verdict = "High likelihood of review manipulation - the majority of reviews show strong indicators of being fake or incentivized."

        # Collect red flags by category
        all_red_flags = []
        for analysis in analyses:
            all_red_flags.extend(analysis.red_flags)

        from collections import Counter
        flag_counts = Counter(all_red_flags)
        
        # Determine what appears legitimate (positive signals)
        legitimate_signals = []
        
        # Only mention review count if there are actually reviews analyzed
        if genuine_count > len(analyses) * 0.5 and len(analyses) > 0:
            # Use actual analysis count, not just genuine_count
            if len(analyses) >= 10:  # Only show this for substantial analysis
                legitimate_signals.append(f"Reviews include detailed product usage experiences ({genuine_count} genuine reviews).")
        
        # Check for specific positive patterns
        has_verified = any('verified' in a.review_text.lower() for a in analyses)
        has_details = any(len(a.review_text) > 100 for a in analyses)
        # Check for varied content (not all identical trust scores)
        trust_scores = [a.trust_score for a in analyses]
        has_variation = len(set(trust_scores)) > 2 and max(trust_scores) - min(trust_scores) > 0.3
        
        if has_verified:
            legitimate_signals.append("Multiple verified purchase reviews with consistent experiences.")
        if has_details:
            legitimate_signals.append("Detailed descriptions with specific product features mentioned.")
        if has_variation and overall_score >= 0.6:
            legitimate_signals.append("Varied review perspectives suggest authentic customer feedback.")
        
        if not legitimate_signals:
            legitimate_signals.append("Limited authentic signals detected in review patterns.")

        # Determine what appears suspicious (negative signals) - ONLY meaningful AI findings
        suspicious_signals = []
        
        # Filter out technical/fallback messages from red flags
        filtered_flags = []
        for flag in all_red_flags:
            flag_lower = flag.lower()
            # Skip technical error messages and fallback indicators
            if any(skip in flag_lower for skip in [
                'analysis failed', 'parsing error', 'not analyzed',
                'using default', 'could not analyze', 'memory error',
                'error'
            ]):
                continue
            filtered_flags.append(flag)
        
        # Re-count after filtering
        if filtered_flags:
            from collections import Counter
            flag_counts = Counter(filtered_flags)
            top_flags = flag_counts.most_common(5)
            
            for flag, count in top_flags[:3]:
                percentage = (count / len(analyses) * 100)
                if percentage >= 20:
                    # Make it more descriptive
                    if 'generic' in flag.lower() or 'similar' in flag.lower():
                        suspicious_signals.append(f"Repeated phrases and generic language across {count} reviews.")
                    elif 'short' in flag.lower():
                        suspicious_signals.append(f"Unusually brief reviews lacking specific details ({count} instances).")
                    elif 'pattern' in flag.lower() or 'suspicious' in flag.lower():
                        suspicious_signals.append(f"Reviewers showing abnormal posting patterns ({count} reviews).")
                    else:
                        suspicious_signals.append(f"{flag} ({count} reviews, {percentage:.0f}%).")
        
        # Only show fake percentage if it's from real AI analysis (not all defaults)
        if fake_percentage > 30 and len(filtered_flags) > 0:
            suspicious_signals.append(f"High concentration of potentially fake reviews ({fake_percentage:.0f}% flagged).")
        
        # If no AI findings at all, don't claim "no suspicious patterns"
        if not suspicious_signals and len(filtered_flags) == 0:
            # Check if we got any real AI analysis or just defaults
            real_analysis = any(a.trust_score != 0.5 or len(a.red_flags) > 0 for a in analyses)
            if real_analysis:
                suspicious_signals.append("No significant suspicious patterns detected.")
            else:
                suspicious_signals.append("Unable to perform detailed AI analysis - relying on basic pattern detection.")

        # Final recommendation (narrative) - consider if AI analysis was successful
        real_analysis = any(a.trust_score != 0.5 or len(filtered_flags) > 0 for a in analyses)
        
        if not real_analysis:
            # AI analysis failed, be more cautious
            final_verdict = "AI analysis was limited. Recommend checking review content manually and verifying through multiple sources."
        elif overall_score >= 0.75:
            final_verdict = "The product appears generally trustworthy with predominantly authentic customer reviews."
        elif overall_score >= 0.6:
            final_verdict = "The product appears moderately trustworthy, though some reviews show signs of manipulation. Exercise normal caution."
        elif overall_score >= 0.4:
            final_verdict = "Exercise caution - while some reviews appear genuine, there are significant indicators of review manipulation."
        else:
            final_verdict = "High risk of review manipulation detected. Recommend verifying product quality through alternative sources before purchase."

        return {
            "overall_verdict": overall_verdict,
            "suspicious_percentage": fake_percentage,
            "legitimate_signals": legitimate_signals,
            "suspicious_signals": suspicious_signals,
            "final_verdict": final_verdict,
            "analysis_mode": analysis_mode,
        }


_ai_analyzer_service: Optional[AIAnalyzerService] = None


def get_ai_analyzer_service() -> AIAnalyzerService:
    global _ai_analyzer_service
    if _ai_analyzer_service is None:
        _ai_analyzer_service = AIAnalyzerService()
    return _ai_analyzer_service

