from __future__ import annotations

from datetime import datetime, timedelta

import numpy as np
import pandas as pd
import requests

from src.config import settings


def load_sample_ohlcv(rows: int = 500, seed: int = 42) -> pd.DataFrame:
    """Create a deterministic sample OHLCV series for local testing."""
    rng = np.random.default_rng(seed)
    dt_index = [datetime.utcnow() - timedelta(hours=rows - i) for i in range(rows)]

    returns = rng.normal(0, 0.005, size=rows)
    close = 100 * (1 + returns).cumprod()
    open_ = np.roll(close, 1)
    open_[0] = close[0]

    spread = rng.uniform(0.0005, 0.003, size=rows)
    high = np.maximum(open_, close) * (1 + spread)
    low = np.minimum(open_, close) * (1 - spread)
    volume = rng.integers(100, 1000, size=rows)

    return pd.DataFrame(
        {
            "timestamp": dt_index,
            "open": open_,
            "high": high,
            "low": low,
            "close": close,
            "volume": volume,
        }
    )


def load_binance_ohlcv(symbol: str, timeframe: str, limit: int = 600) -> pd.DataFrame:
    """Load OHLCV candles from configured Binance-compatible REST API."""
    interval_map = {
        "1m": "1m",
        "5m": "5m",
        "15m": "15m",
        "1h": "1h",
        "4h": "4h",
        "1d": "1d",
    }
    interval = interval_map.get(timeframe)
    if interval is None:
        raise ValueError(f"Unsupported timeframe for Binance: {timeframe}")

    headers = {}
    if settings.binance_api_key:
        headers["X-MBX-APIKEY"] = settings.binance_api_key

    base_url = settings.binance_base_url.rstrip("/")
    response = requests.get(
        f"{base_url}/api/v3/klines",
        params={"symbol": symbol, "interval": interval, "limit": limit},
        headers=headers,
        timeout=20,
    )
    if response.status_code >= 400:
        try:
            payload = response.json()
            code = payload.get("code")
            msg = payload.get("msg")
            raise RuntimeError(f"Binance market data error {code}: {msg}")
        except ValueError:
            response.raise_for_status()
    rows = response.json()
    if isinstance(rows, dict) and rows.get("code") not in (None, 0, "0"):
        raise RuntimeError(f"Binance market data error {rows.get('code')}: {rows.get('msg')}")
    if not isinstance(rows, list):
        raise ValueError("Unexpected kline response format")
    if not rows:
        raise ValueError("Binance returned empty kline dataset")

    frame = pd.DataFrame(
        rows,
        columns=[
            "open_time",
            "open",
            "high",
            "low",
            "close",
            "volume",
            "close_time",
            "quote_asset_volume",
            "number_of_trades",
            "taker_buy_base_asset_volume",
            "taker_buy_quote_asset_volume",
            "ignore",
        ],
    )

    return pd.DataFrame(
        {
            "timestamp": pd.to_datetime(frame["open_time"], unit="ms", utc=True),
            "open": frame["open"].astype(float),
            "high": frame["high"].astype(float),
            "low": frame["low"].astype(float),
            "close": frame["close"].astype(float),
            "volume": frame["volume"].astype(float),
        }
    )


def load_backtest_ohlcv() -> pd.DataFrame:
    """Resolve backtest data source from config, with safe fallback to sample data."""
    if settings.backtest_data_source.lower() == "binance":
        return load_binance_ohlcv(
            symbol=settings.symbol,
            timeframe=settings.timeframe,
            limit=settings.backtest_limit,
        )
    return load_sample_ohlcv(rows=settings.backtest_limit)
