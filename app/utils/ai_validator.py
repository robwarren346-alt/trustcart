"""
AI Output Validation
Ensures only clean, structured analysis reaches users; silently handles malformed responses
"""
from typing import Dict, Any, Optional, List
from app.utils.logger import logger


def validate_ai_summary(
    summary: Dict[str, Any],
    analyses: List[Any],
    overall_score: float
) -> Dict[str, str]:
    """
    Validate AI analysis summary before returning to user.
    
    Ensures the summary contains expected TrustCart fields and no raw logs/errors.
    If validation fails, returns a clean error structure instead of exposing internals.
    
    Args:
        summary: Dictionary from AI analyzer's summarize_findings()
        analyses: List of ReviewAnalysis objects
        overall_score: Overall trust score (0.0-1.0)
    
    Returns:
        Dict with {"valid": "true"/"false", "error": "..."} 
        If invalid, error contains user-facing message; raw output is logged internally only.
    """
    
    # Check 1: Summary must be a dict with expected keys
    if not isinstance(summary, dict):
        logger.warning(f"AI summary validation failed: not a dict, got {type(summary)}")
        return {"valid": "false", "error": "Analysis failed to produce structured output. Please try again."}
    
    required_fields = [
        "overall_verdict",
        "suspicious_percentage", 
        "legitimate_signals",
        "suspicious_signals",
        "final_verdict"
    ]
    
    missing_fields = [field for field in required_fields if field not in summary]
    if missing_fields:
        logger.warning(f"AI summary validation failed: missing fields {missing_fields}")
        return {"valid": "false", "error": "Analysis failed to produce complete results. Please try again."}
    
    # Check 2: Verdicts must be non-empty strings (not error messages or logs)
    overall_verdict = summary.get("overall_verdict", "")
    final_verdict = summary.get("final_verdict", "")
    
    if not isinstance(overall_verdict, str) or len(overall_verdict.strip()) < 10:
        logger.warning("AI summary validation failed: overall_verdict too short or invalid")
        return {"valid": "false", "error": "Analysis produced incomplete verdict. Please try again."}
    
    if not isinstance(final_verdict, str) or len(final_verdict.strip()) < 10:
        logger.warning("AI summary validation failed: final_verdict too short or invalid")
        return {"valid": "false", "error": "Analysis produced incomplete recommendation. Please try again."}
    
    # Check 3: Verdicts must not contain error indicators, logs, or tracebacks
    error_patterns = [
        "traceback",
        "exception",
        "error:",
        "failed to",
        "could not",
        "unable to connect",
        "connection refused",
        "null pointer",
        "segmentation fault",
        "stack trace",
        "[error]",
        "[warn]",
        "<!doctype",  # HTML error pages
        "<html>",
        "500 internal server error",
        "502 bad gateway",
        "404 not found",
    ]
    
    combined_text = f"{overall_verdict} {final_verdict}".lower()
    for pattern in error_patterns:
        if pattern in combined_text:
            logger.warning(f"AI summary validation failed: found error pattern '{pattern}' in verdicts")
            logger.debug(f"Rejected verdict text: {combined_text[:200]}")
            return {"valid": "false", "error": "Analysis encountered an issue. Please try again."}
    
    # Check 4: Signals must be lists with at least some content
    legitimate_signals = summary.get("legitimate_signals", [])
    suspicious_signals = summary.get("suspicious_signals", [])
    
    if not isinstance(legitimate_signals, list) or not isinstance(suspicious_signals, list):
        logger.warning("AI summary validation failed: signals are not lists")
        return {"valid": "false", "error": "Analysis produced malformed signal data. Please try again."}
    
    # Check 5: Overall score must be reasonable (0.0 - 1.0)
    if not (0.0 <= overall_score <= 1.0):
        logger.warning(f"AI summary validation failed: overall_score {overall_score} out of range")
        return {"valid": "false", "error": "Analysis produced invalid trust score. Please try again."}
    
    # Check 6: At least some analyses should exist
    if not analyses or len(analyses) == 0:
        logger.warning("AI summary validation failed: no review analyses returned")
        return {"valid": "false", "error": "Analysis failed to process reviews. Please try again."}
    
    # Check 7: Analysis mode should be present and valid
    analysis_mode = summary.get("analysis_mode", "")
    valid_modes = ["full", "partial", "fallback"]
    if analysis_mode not in valid_modes:
        logger.warning(f"AI summary validation failed: invalid analysis_mode '{analysis_mode}'")
        return {"valid": "false", "error": "Analysis produced invalid mode. Please try again."}
    
    # All checks passed
    logger.debug("AI summary validation: PASSED")
    return {"valid": "true"}


def validate_raw_ai_response(response_text: str) -> Dict[str, str]:
    """
    Validate raw AI model output before parsing.
    
    Ensures the response looks like valid JSON, not logs/errors/HTML.
    Used as an early filter before attempting to parse AI responses.
    
    Args:
        response_text: Raw text from AI model
    
    Returns:
        Dict with {"valid": "true"/"false", "error": "..."}
    """
    
    if not response_text or len(response_text.strip()) < 10:
        logger.warning("Raw AI response validation failed: empty or too short")
        return {"valid": "false", "error": "AI returned empty response. Please try again."}
    
    # Check for obvious non-JSON content
    response_lower = response_text.strip().lower()
    
    # HTML error pages
    if response_lower.startswith("<!doctype") or response_lower.startswith("<html"):
        logger.warning("Raw AI response validation failed: HTML detected")
        return {"valid": "false", "error": "AI service returned invalid format. Please try again."}
    
    # Log dumps or stack traces
    log_indicators = [
        "traceback (most recent call last)",
        "exception in thread",
        "error: ",
        "fatal:",
        "panic:",
        "segfault",
        "[error]",
        "[fatal]",
    ]
    
    for indicator in log_indicators:
        if indicator in response_lower:
            logger.warning(f"Raw AI response validation failed: found log indicator '{indicator}'")
            logger.debug(f"Rejected response snippet: {response_text[:200]}")
            return {"valid": "false", "error": "AI service encountered an error. Please try again."}
    
    # Should contain some JSON-like structure
    has_json_markers = "{" in response_text and "}" in response_text
    if not has_json_markers:
        logger.warning("Raw AI response validation failed: no JSON markers found")
        return {"valid": "false", "error": "AI returned invalid format. Please try again."}
    
    logger.debug("Raw AI response validation: PASSED")
    return {"valid": "true"}

