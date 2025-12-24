# AI Validation Failsafe System

## Overview

The TrustCart backend now includes a **two-layer validation failsafe** that inspects all AI responses before returning them to users. This ensures that only clean, structured analysis reaches the frontend, while logs, errors, and malformed output are caught and replaced with user-friendly error messages.

## Problem Solved

Without validation, the API could accidentally return:
- Python tracebacks when the AI model crashes
- HTML error pages when the AI service is down
- Log dumps with connection errors
- Malformed JSON that breaks the frontend
- Raw error messages that expose internal architecture

## Solution

### Two-Layer Validation

**Layer 1: Raw Response Validation** (`validate_raw_ai_response`)
- Runs immediately after receiving AI model output
- Checks for HTML, tracebacks, log dumps, and empty responses
- Rejects anything that doesn't look like JSON

**Layer 2: Summary Validation** (`validate_ai_summary`)
- Runs after parsing the AI response
- Validates the presence of all required TrustCart fields
- Ensures verdicts don't contain error messages
- Confirms trust scores are in valid range (0.0-1.0)
- Checks analysis mode is valid (`full`, `partial`, `fallback`)

## Implementation

### Location
- **Validation Logic**: `app/utils/ai_validator.py`
- **Integration Point 1**: `app/services/ai_analyzer.py` (raw response validation)
- **Integration Point 2**: `app/routes/analyze.py` (summary validation)
- **Test Suite**: `test_ai_validator.py`

### Usage Example

```python
from app.utils.ai_validator import validate_ai_summary

# After AI generates analysis
ai_summary = ai_analyzer.summarize_findings(review_analyses, overall_score)

# Validate before returning to user
validation = validate_ai_summary(ai_summary, review_analyses, overall_score)
if validation["valid"] == "false":
    logger.error(f"Validation failed: {validation['error']}")
    raise ValueError("Analysis failed. Please try again.")

# Only validated, clean output reaches users
return ProductAnalysisResponse(...)
```

## What Gets Validated

### Required Fields in Summary
- `overall_verdict` (must be string, >10 chars, no error keywords)
- `suspicious_percentage` (must be numeric)
- `legitimate_signals` (must be list)
- `suspicious_signals` (must be list)
- `final_verdict` (must be string, >10 chars, no error keywords)
- `analysis_mode` (must be `full`, `partial`, or `fallback`)

### Rejected Content Patterns
- Tracebacks (`traceback (most recent call last)`)
- HTML error pages (`<!DOCTYPE html>`, `<html>`)
- Log indicators (`[ERROR]`, `[FATAL]`, `exception in thread`)
- Error messages (`error:`, `failed to`, `unable to connect`)
- Empty or too-short responses
- Invalid trust scores (<0.0 or >1.0)

## Error Messages

When validation fails, users receive clean, actionable messages:

| Failure Type | User-Facing Message |
|--------------|---------------------|
| Empty response | "AI returned empty response. Please try again." |
| HTML error page | "AI service returned invalid format. Please try again." |
| Traceback/logs | "AI service encountered an error. Please try again." |
| Missing fields | "Analysis failed to produce complete results. Please try again." |
| Error in verdict | "Analysis encountered an issue. Please try again." |
| Invalid score | "Analysis produced invalid trust score. Please try again." |

All detailed error information is logged server-side only, never exposed to users.

## Testing

Run the test suite:

```bash
python3 test_ai_validator.py
```

This tests:
- ✅ Valid JSON passes
- ✅ HTML error pages are rejected
- ✅ Python tracebacks are rejected
- ✅ Empty responses are rejected
- ✅ Log dumps are rejected
- ✅ Incomplete summaries are rejected
- ✅ Error messages in verdicts are rejected
- ✅ Invalid trust scores are rejected
- ✅ Invalid analysis modes are rejected

## Benefits

1. **User Experience**: Users never see technical error dumps
2. **Security**: Internal implementation details stay hidden
3. **Consistency**: All errors follow the same clean format
4. **Debugging**: Full details logged server-side for troubleshooting
5. **Reliability**: Catches malformed output before it breaks the frontend

## Monitoring

When validation fails, check server logs for:

```
[WARNING] [trustcart] AI summary validation failed: <reason>
[ERROR] [trustcart] Rejected summary keys: <field_list>
[DEBUG] [trustcart] Rejected response snippet: <first_200_chars>
```

This helps diagnose AI model issues while keeping users informed with clean messages.

## Future Enhancements

Potential improvements:
- Add schema validation using Pydantic for even stricter checks
- Track validation failure rates in monitoring/metrics
- Implement retry logic with exponential backoff for transient AI errors
- Add feature flags to toggle validation strictness

