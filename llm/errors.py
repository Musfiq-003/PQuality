"""LLM gateway exception hierarchy."""
from __future__ import annotations


class LLMError(Exception):
    """Base LLM error."""

    def __init__(
        self,
        message: str,
        *,
        provider: str | None = None,
        status_code: int | None = None,
        retriable: bool = False,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.provider = provider
        self.status_code = status_code
        self.retriable = retriable


class ProviderNotFoundError(LLMError):
    pass


class ProviderUnavailableError(LLMError):
    def __init__(self, message: str, **kwargs) -> None:
        super().__init__(message, retriable=True, **kwargs)


class RateLimitError(LLMError):
    def __init__(self, message: str, **kwargs) -> None:
        super().__init__(message, retriable=True, **kwargs)


class AuthenticationError(LLMError):
    pass


class BadRequestError(LLMError):
    pass


class TimeoutError_(LLMError):
    def __init__(self, message: str, **kwargs) -> None:
        super().__init__(message, retriable=True, **kwargs)


class ContentFilterError(LLMError):
    pass


class UnknownError(LLMError):
    def __init__(self, message: str, **kwargs) -> None:
        super().__init__(message, retriable=True, **kwargs)
