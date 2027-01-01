"""Error types. Every AIError carries a short message that is safe to show on screen."""

from __future__ import annotations


class AIError(Exception):
    user_message = "AI is unavailable, try again"


class AINotConfigured(AIError):
    user_message = "AI is not set up"


class AIDisabled(AIError):
    user_message = "AI is turned off"


class AIPermissionDenied(AIError):
    user_message = "Your role cannot run AI features"


class AIRateLimited(AIError):
    def __init__(self, retry_after: float | None = None, message: str = "rate limited"):
        super().__init__(message)
        self.retry_after = retry_after


class AIQuotaExhausted(AIRateLimited):
    """The wait asked for is so long that only a daily limit explains it."""


class AITimeout(AIError):
    pass


class AIUnavailable(AIError):
    pass


class AIInputTooLarge(AIError):
    user_message = "The input is too large for AI to check"


class AIRejectedJSON(AIError):
    """Groq refused the model's own output because it did not fit the strict schema."""


class AIInvalidReply(AIError):
    """The model replied, but not with something that passed the schema or the checks."""

    def __init__(self, detail: str):
        super().__init__(detail)
        self.detail = detail


class ReplyRejected(ValueError):
    """Raised by a feature validator when a reply parses but fails a code check.

    The client treats it like an invalid reply: one retry with the reason, then an error.
    """
