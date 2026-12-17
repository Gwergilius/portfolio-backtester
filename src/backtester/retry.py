"""Retry of transient network errors with exponential backoff."""
from __future__ import annotations

import time
from collections.abc import Callable
from typing import Any, TypeVar

import requests

T = TypeVar("T")
_TRANSIENT_STATUS = {408, 425, 429, 500, 502, 503, 504}


def is_transient(error: BaseException) -> bool:
    """True for connection resets, timeouts and HTTP 429/5xx; false for 404, other 4xx and bugs."""
    status = getattr(error, "status_code", None) or getattr(getattr(error, "response", None), "status_code", None)
    if status is not None:
        return status in _TRANSIENT_STATUS
    return isinstance(error, (requests.ConnectionError, requests.Timeout, ConnectionError, TimeoutError))


def with_retries(
    func: Callable[..., T], attempts: int = 5, base_delay: float = 2.0, sleep: Callable[[float], Any] = time.sleep
) -> Callable[..., T]:
    """Wrap `func` so transient errors are retried up to `attempts` times (delay doubles); the last error propagates."""
    def wrapper(*args: Any, **kwargs: Any) -> T:
        for attempt in range(attempts):
            try:
                return func(*args, **kwargs)
            except Exception as error:
                if attempt == attempts - 1 or not is_transient(error):
                    raise
                sleep(base_delay * 2**attempt)
        raise AssertionError("unreachable")

    return wrapper
