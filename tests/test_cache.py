"""Tests for the file cache."""
import pandas as pd
import pytest

from backtester.cache import DataCache, EmptyDataError


def test_frame_is_loaded_once(tmp_path):
    calls = []

    def loader():
        calls.append(1)
        return pd.DataFrame({"a": [1]})

    cache = DataCache(tmp_path)
    cache.frame("prices/X", loader)
    cache.frame("prices/X", loader)
    assert len(calls) == 1


def test_empty_result_is_not_cached(tmp_path):
    cache = DataCache(tmp_path)
    with pytest.raises(EmptyDataError):
        cache.frame("prices/X", pd.DataFrame)
    assert cache.frame("prices/X", lambda: pd.DataFrame({"a": [1]})).shape == (1, 1)


def test_loader_error_leaves_no_file(tmp_path):
    def boom():
        raise ConnectionError()

    with pytest.raises(ConnectionError):
        DataCache(tmp_path).json("edgar/1", boom)
    assert not any(p.is_file() for p in tmp_path.rglob("*"))


def test_json_round_trip_and_refresh(tmp_path):
    cache = DataCache(tmp_path)
    assert cache.json("edgar/1", lambda: {"a": 1}) == {"a": 1}
    assert cache.json("edgar/1", lambda: {"a": 2}) == {"a": 1}
    assert cache.json("edgar/1", lambda: {"a": 2}, refresh=True) == {"a": 2}


@pytest.mark.parametrize("empty", [None, {}, []])
def test_empty_json_is_not_cached(tmp_path, empty):
    with pytest.raises(EmptyDataError):
        DataCache(tmp_path).json("edgar/1", lambda: empty)
    assert not any(p.is_file() for p in tmp_path.rglob("*"))
