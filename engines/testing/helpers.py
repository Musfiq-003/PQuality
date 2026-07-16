"""Reusable helpers exposed to test suites built on the Testing Engine.

Every import is optional; if the underlying package is missing we expose a
stub that raises a clear `RuntimeError` when used.
"""
from __future__ import annotations

import importlib.util
from contextlib import contextmanager
from typing import Any, Callable, Iterator


def _missing(pkg: str) -> Callable[..., Any]:
    def _raise(*_a: Any, **_kw: Any) -> Any:
        raise RuntimeError(f"{pkg} is not installed; add it to your test extras")
    return _raise


# ---------------------------------------------------------- faker + factories
if importlib.util.find_spec("faker"):
    from faker import Faker

    fake: Any = Faker()
else:  # pragma: no cover
    fake = _missing("faker")


if importlib.util.find_spec("factory"):
    import factory as _factory

    class BaseFactory(_factory.Factory):
        """Project-wide base factory. Set `class Meta: model = ...` in subclasses."""

        class Meta:
            abstract = True
else:  # pragma: no cover
    class BaseFactory:  # type: ignore[no-redef]
        def __init_subclass__(cls, **_kw: Any) -> None:
            raise RuntimeError("factory-boy is not installed")


# ------------------------------------------------------------------- responses
@contextmanager
def mocked_responses() -> Iterator[Any]:
    """Yield an active `responses.RequestsMock` context.

    Usage::

        with mocked_responses() as rsps:
            rsps.add(rsps.GET, "https://api/x", json={"ok": True})
            ...
    """
    if not importlib.util.find_spec("responses"):
        raise RuntimeError("responses is not installed")
    import responses as _responses

    with _responses.RequestsMock() as rsps:
        yield rsps


# ------------------------------------------------------------------ hypothesis
def hypothesis_settings(**overrides: Any) -> Any:
    """Return a `hypothesis.settings` with sensible engine defaults."""
    if not importlib.util.find_spec("hypothesis"):
        raise RuntimeError("hypothesis is not installed")
    from hypothesis import HealthCheck, settings

    defaults: dict[str, Any] = {
        "deadline": None,
        "max_examples": 100,
        "suppress_health_check": [HealthCheck.too_slow],
    }
    defaults.update(overrides)
    return settings(**defaults)


# ------------------------------------------------------------- pytest-asyncio
def async_test(func: Callable[..., Any]) -> Callable[..., Any]:
    """Mark a coroutine function as an async pytest test.

    Prefers `pytest.mark.asyncio` when `pytest-asyncio` is available; falls
    back to a synchronous wrapper that runs the coroutine on a fresh loop.
    """
    if importlib.util.find_spec("pytest_asyncio") and importlib.util.find_spec("pytest"):
        import pytest

        return pytest.mark.asyncio(func)

    import asyncio

    def _wrapper(*args: Any, **kwargs: Any) -> Any:
        return asyncio.run(func(*args, **kwargs))

    _wrapper.__name__ = func.__name__
    _wrapper.__doc__ = func.__doc__
    return _wrapper
