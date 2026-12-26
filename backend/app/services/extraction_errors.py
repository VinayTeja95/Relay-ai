"""Safe, user-facing text for each analysis failure code."""

ERROR_MESSAGES = {
    "rate_limited": "Claude's rate limit was reached. Wait a minute, then try again.",
    "overloaded": "Claude is busy or unavailable right now. Try again shortly.",
    "auth_failed": "Claude rejected the API key. Check ANTHROPIC_API_KEY in .env.",
    "budget_exceeded": "This request reached its cost limit and was stopped.",
    "turn_limit": "Claude took too many steps and was stopped.",
    "refused": "Claude declined to process this text.",
    "daily_limit": "Today's limit on Claude calls is used up. Nothing was sent.",
    "demo_no_match": "Mock mode only recognises the built-in sample messages. It is not an AI "
    "model, so it cannot read this text. Your message is saved.",
    "malformed_output": "The analysis returned something Relay could not trust, so nothing was "
    "added. You can try again.",
    "ungrounded_evidence": "Every suggestion quoted text that is not in your message, so all of "
    "them were rejected.",
    "timeout": "The analysis took too long and was stopped. Nothing was added.",
    "provider_error": "The analysis failed unexpectedly. Nothing was added. You can try again.",
    "interrupted": "Relay stopped while this was being analyzed. You can try again.",
}
