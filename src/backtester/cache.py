"""File cache for downloaded data: Parquet frames and JSON documents."""
from __future__ import annotations

import json
import os
import tempfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pandas as pd


class EmptyDataError(Exception):
    """A loader returned nothing; empty data is never cached."""


class DataCache:
    """Cache rooted at a folder; keys are relative paths such as `prices/AAPL`."""

    def __init__(self, root: Path) -> None:
        """Create a cache below `root` (created on first write)."""
        self.root = Path(root)

    def frame(self, key: str, loader: Callable[[], pd.DataFrame], refresh: bool = False) -> pd.DataFrame:
        """Return the cached frame for `key`, calling `loader` on a miss or `refresh`."""
        path = self.root / f"{key}.parquet"
        if path.is_file() and not refresh:
            return pd.read_parquet(path)
        frame = loader()
        if frame is None or len(frame) == 0:
            raise EmptyDataError(f"empty frame for {key}")
        self._write(path, lambda tmp: frame.to_parquet(tmp))
        return frame

    def json(self, key: str, loader: Callable[[], Any], refresh: bool = False) -> Any:
        """Return the cached JSON document for `key`, calling `loader` on a miss or `refresh`."""
        path = self.root / f"{key}.json"
        if path.is_file() and not refresh:
            return json.loads(path.read_text(encoding="utf-8"))
        data = loader()
        if data is None or (hasattr(data, "__len__") and len(data) == 0):
            raise EmptyDataError(f"empty document for {key}")
        text = json.dumps(data, sort_keys=True)
        self._write(path, lambda tmp: Path(tmp).write_text(text, encoding="utf-8"))
        return data

    @staticmethod
    def _write(path: Path, writer: Callable[[str], None]) -> None:
        """Write through a temporary file and `replace()`, so no partial file remains."""
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
        os.close(fd)
        try:
            writer(tmp)
            os.replace(tmp, path)
        finally:
            if os.path.exists(tmp):
                os.unlink(tmp)
