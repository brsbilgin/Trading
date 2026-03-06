from dataclasses import dataclass

import pandas as pd


@dataclass
class Signal:
    side: str  # "buy" or "sell"
    reason: str


def generate_signal(df: pd.DataFrame) -> Signal | None:
    """Generate EMA crossover signals from OHLCV close prices."""
    if len(df) < 60:
        return None

    work = df.copy()
    work["ema_fast"] = work["close"].ewm(span=20, adjust=False).mean()
    work["ema_slow"] = work["close"].ewm(span=50, adjust=False).mean()

    prev = work.iloc[-2]
    curr = work.iloc[-1]

    crossed_up = prev["ema_fast"] <= prev["ema_slow"] and curr["ema_fast"] > curr["ema_slow"]
    crossed_down = prev["ema_fast"] >= prev["ema_slow"] and curr["ema_fast"] < curr["ema_slow"]

    if crossed_up:
        return Signal(side="buy", reason="ema20_crossed_above_ema50")
    if crossed_down:
        return Signal(side="sell", reason="ema20_crossed_below_ema50")
    return None
