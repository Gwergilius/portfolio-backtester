"""Trading rules: for each day, whether the position is wanted after that close."""

import pandas as pd


def buy_and_hold(close: pd.Series) -> pd.Series:
    """Always want the position."""
    return pd.Series(True, index=close.index)


def ema_cross(close: pd.Series, fast: int = 12, slow: int = 26) -> pd.Series:
    """Want the position while the fast EMA is above the slow EMA."""
    return close.ewm(span=fast, adjust=False).mean() > close.ewm(span=slow, adjust=False).mean()


def sma_cross(close: pd.Series, fast: int = 50, slow: int = 200) -> pd.Series:
    """Want the position while the fast SMA is above the slow SMA (False during warm-up)."""
    return close.rolling(fast).mean() > close.rolling(slow).mean()


def rsi(close: pd.Series, length: int = 14) -> pd.Series:
    """Relative strength index with Wilder smoothing."""
    change = close.diff()
    gain = change.clip(lower=0).ewm(alpha=1 / length, adjust=False, min_periods=length).mean()
    loss = (-change.clip(upper=0)).ewm(alpha=1 / length, adjust=False, min_periods=length).mean()
    return 100 - 100 / (1 + gain / loss)


def rsi_reversion(close: pd.Series, length: int = 14, low: float = 30, high: float = 70) -> pd.Series:
    """Enter when RSI falls below ``low``, leave when it rises above ``high``."""
    held = False
    states = []
    for value in rsi(close, length):
        if value < low:
            held = True
        elif value > high:
            held = False
        states.append(held)
    return pd.Series(states, index=close.index)
