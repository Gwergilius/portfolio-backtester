"""Tests for the transient-error retry helper."""
import pytest
import requests

from backtester.cache import DataCache
from backtester.data.edgar import EdgarClient
from backtester.retry import is_transient, with_retries


class HttpError(requests.HTTPError):
    def __init__(self, status):
        super().__init__(f"HTTP {status}")
        self.response = type("R", (), {"status_code": status})()


class SdkError(Exception):
    def __init__(self, status):
        super().__init__(f"HTTP {status}")
        self.status_code = status


@pytest.mark.parametrize("error, transient", [
    (SdkError(429), True),
    (SdkError(404), False),
    (requests.ConnectionError("reset"), True),
    (requests.Timeout("slow"), True),
    (ConnectionResetError(), True),
    (HttpError(429), True),
    (HttpError(503), True),
    (HttpError(404), False),
    (HttpError(403), False),
    (ValueError("bug"), False),
])
def test_is_transient(error, transient):
    assert is_transient(error) is transient


def test_retries_then_succeeds():
    calls = []

    def flaky():
        calls.append(1)
        if len(calls) < 3:
            raise requests.ConnectionError("reset")
        return "ok"

    assert with_retries(flaky, attempts=5, base_delay=0, sleep=lambda s: None)() == "ok"
    assert len(calls) == 3


def test_gives_up_and_propagates():
    def down():
        raise requests.ConnectionError("down")

    with pytest.raises(requests.ConnectionError):
        with_retries(down, attempts=3, base_delay=0, sleep=lambda s: None)()


def test_permanent_errors_are_not_retried():
    calls = []

    def missing():
        calls.append(1)
        raise HttpError(404)

    with pytest.raises(requests.HTTPError):
        with_retries(missing, attempts=5, base_delay=0, sleep=lambda s: None)()
    assert len(calls) == 1


def test_edgar_client_retries_a_connection_reset(tmp_path):
    class Flaky:
        def __init__(self):
            self.calls = 0

        def get(self, url, headers, timeout):
            self.calls += 1
            if self.calls == 1:
                raise requests.ConnectionError("reset")
            return type("Resp", (), {"raise_for_status": lambda s: None, "json": lambda s: {"facts": {"x": 1}}})()

    session = Flaky()
    client = EdgarClient(DataCache(tmp_path), "ua", session=session, min_interval=0, retry_delay=0)
    assert client.company_facts(1) == {"facts": {"x": 1}}
    assert session.calls == 2
