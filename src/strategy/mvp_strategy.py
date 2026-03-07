from dataclasses import dataclass

import pandas as pd


@dataclass
class Signal:
    side: str  # "buy" or "sell"
    reason: str


@dataclass(frozen=True)
class StrategyParams:
    fast_ema: int = 20
    slow_ema: int = 50
    trend_ema: int = 0

    def validate(self) -> None:
        if self.fast_ema < 2 or self.slow_ema < 3:
            raise ValueError("EMA lengths must be >= 2/3")
        if self.fast_ema >= self.slow_ema:
            raise ValueError("fast_ema must be smaller than slow_ema")
        if self.trend_ema < 0:
            raise ValueError("trend_ema must be 0 (disabled) or a positive integer")
        if self.trend_ema > 0 and self.trend_ema <= self.slow_ema:
            raise ValueError("trend_ema must be larger than slow_ema when enabled")


def generate_signal(df: pd.DataFrame, params: StrategyParams | None = None) -> Signal | None:
    """Generate EMA crossover signals from OHLCV close prices."""
    strategy_params = params or StrategyParams()
    strategy_params.validate()

    min_required = max(strategy_params.slow_ema + 10, strategy_params.trend_ema + 5)
    if len(df) < min_required:
        return None

    work = df.copy()
    work["ema_fast"] = work["close"].ewm(span=strategy_params.fast_ema, adjust=False).mean()
    work["ema_slow"] = work["close"].ewm(span=strategy_params.slow_ema, adjust=False).mean()
    if strategy_params.trend_ema > 0:
        work["ema_trend"] = work["close"].ewm(span=strategy_params.trend_ema, adjust=False).mean()

    prev = work.iloc[-2]
    curr = work.iloc[-1]

    crossed_up = prev["ema_fast"] <= prev["ema_slow"] and curr["ema_fast"] > curr["ema_slow"]
    crossed_down = prev["ema_fast"] >= prev["ema_slow"] and curr["ema_fast"] < curr["ema_slow"]

    trend_ok = True
    if strategy_params.trend_ema > 0:
        trend_ok = curr["close"] > curr["ema_trend"]

    if crossed_up and trend_ok:
        reason = f"ema{strategy_params.fast_ema}_crossed_above_ema{strategy_params.slow_ema}"
        if strategy_params.trend_ema > 0:
            reason += f"_with_trend_ema{strategy_params.trend_ema}"
        return Signal(side="buy", reason=reason)
    if crossed_down:
        return Signal(
            side="sell",
            reason=f"ema{strategy_params.fast_ema}_crossed_below_ema{strategy_params.slow_ema}",
        )
    return None
