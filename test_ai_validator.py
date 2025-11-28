#!/usr/bin/env python3
"""
Test script demonstrating AI validation failsafe
Shows how the system rejects malformed AI output while accepting valid analysis
"""
from app.utils.ai_validator import validate_raw_ai_response, validate_ai_summary


def test_raw_response_validation():
    """Test raw AI response validation (before parsing)"""
    print("\n=== Testing Raw AI Response Validation ===\n")
    
    # Test 1: Valid JSON response
    valid_json = '{"r":[{"i":0,"s":0.8,"f":0,"flags":["generic language"]}]}'
    result = validate_raw_ai_response(valid_json)
    print(f"✓ Valid JSON: {result}")
    assert result["valid"] == "true"
    
    # Test 2: HTML error page (should be rejected)
    html_error = """<!DOCTYPE html>
<html>
<head><title>500 Internal Server Error</title></head>
<body>Error occurred</body>
</html>"""
    result = validate_raw_ai_response(html_error)
    print(f"✗ HTML Error: {result}")
    assert result["valid"] == "false"
    assert "invalid format" in result["error"].lower()
    
    # Test 3: Python traceback (should be rejected)
    traceback_output = """Traceback (most recent call last):
  File "model.py", line 42, in process
    return analyze(text)
ValueError: Invalid input"""
    result = validate_raw_ai_response(traceback_output)
    print(f"✗ Traceback: {result}")
    assert result["valid"] == "false"
    
    # Test 4: Empty response (should be rejected)
    result = validate_raw_ai_response("")
    print(f"✗ Empty: {result}")
    assert result["valid"] == "false"
    
    # Test 5: Log dump (should be rejected)
    log_dump = "[ERROR] Connection failed: timeout after 30s"
    result = validate_raw_ai_response(log_dump)
    print(f"✗ Log Dump: {result}")
    assert result["valid"] == "false"
    
    print("\n✅ All raw response validation tests passed!")


def test_summary_validation():
    """Test AI summary validation (after parsing)"""
    print("\n=== Testing AI Summary Validation ===\n")
    
    # Mock ReviewAnalysis objects
    class MockAnalysis:
        def __init__(self):
            self.trust_score = 0.7
            self.review_text = "Great product!"
    
    mock_analyses = [MockAnalysis() for _ in range(5)]
    
    # Test 1: Valid summary
    valid_summary = {
        "overall_verdict": "The vast majority of reviews appear genuine with authentic experiences.",
        "suspicious_percentage": 15.0,
        "legitimate_signals": ["Detailed product descriptions", "Varied perspectives"],
        "suspicious_signals": ["Some generic language patterns"],
        "final_verdict": "The product appears generally trustworthy with authentic reviews.",
        "analysis_mode": "full"
    }
    result = validate_ai_summary(valid_summary, mock_analyses, 0.85)
    print(f"✓ Valid Summary: {result}")
    assert result["valid"] == "true"
    
    # Test 2: Missing required field (should be rejected)
    incomplete_summary = {
        "overall_verdict": "Reviews look good",
        "suspicious_percentage": 10.0,
        # Missing legitimate_signals, suspicious_signals, final_verdict
    }
    result = validate_ai_summary(incomplete_summary, mock_analyses, 0.8)
    print(f"✗ Incomplete Summary: {result}")
    assert result["valid"] == "false"
    assert "complete results" in result["error"].lower()
    
    # Test 3: Verdict contains error message (should be rejected)
    error_summary = {
        "overall_verdict": "Error: Connection refused to AI backend",
        "suspicious_percentage": 0.0,
        "legitimate_signals": [],
        "suspicious_signals": [],
        "final_verdict": "Analysis failed due to timeout",
        "analysis_mode": "fallback"
    }
    result = validate_ai_summary(error_summary, mock_analyses, 0.5)
    print(f"✗ Error in Verdict: {result}")
    assert result["valid"] == "false"
    
    # Test 4: Invalid trust score (should be rejected)
    invalid_score_summary = valid_summary.copy()
    result = validate_ai_summary(invalid_score_summary, mock_analyses, 1.5)
    print(f"✗ Invalid Score: {result}")
    assert result["valid"] == "false"
    
    # Test 5: No analyses (should be rejected)
    result = validate_ai_summary(valid_summary, [], 0.8)
    print(f"✗ No Analyses: {result}")
    assert result["valid"] == "false"
    
    # Test 6: Invalid analysis mode (should be rejected)
    bad_mode_summary = valid_summary.copy()
    bad_mode_summary["analysis_mode"] = "broken"
    result = validate_ai_summary(bad_mode_summary, mock_analyses, 0.8)
    print(f"✗ Invalid Mode: {result}")
    assert result["valid"] == "false"
    
    print("\n✅ All summary validation tests passed!")


def test_integration_example():
    """Show how validation is used in the actual endpoint"""
    print("\n=== Integration Example ===\n")
    
    print("""
Usage in /api/analyze endpoint:

    # After AI generates summary
    ai_summary = ai_analyzer.summarize_findings(review_analyses, overall_score)
    
    # Validate before returning to user
    validation = validate_ai_summary(ai_summary, review_analyses, overall_score)
    if validation["valid"] == "false":
        logger.error(f"Validation failed: {validation['error']}")
        raise ValueError("Analysis failed. Please try again.")
    
    # Only clean, validated output reaches the user
    return ProductAnalysisResponse(...)

Benefits:
- Users never see logs, tracebacks, or error dumps
- Malformed AI output is caught early and replaced with clean error message
- All internal details stay in server logs only
- Consistent, professional error handling
    """)


if __name__ == "__main__":
    try:
        test_raw_response_validation()
        test_summary_validation()
        test_integration_example()
        print("\n" + "="*60)
        print("🎉 ALL VALIDATION TESTS PASSED")
        print("="*60)
    except AssertionError as e:
        print(f"\n❌ TEST FAILED: {e}")
        exit(1)
    except Exception as e:
        print(f"\n❌ UNEXPECTED ERROR: {e}")
        import traceback
        traceback.print_exc()
        exit(1)

