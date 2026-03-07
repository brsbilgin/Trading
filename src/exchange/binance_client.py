from __future__ import annotations

import hashlib
import hmac
import time
from typing import Any
from urllib.parse import urlencode

import requests

from src.config import settings


class BinanceTRClient:
    def __init__(self) -> None:
        if (
            not settings.binance_api_key
            or not settings.binance_api_secret
            or settings.binance_api_key == "your_key"
            or settings.binance_api_secret == "your_secret"
        ):
            raise ValueError(
                "BINANCE_API_KEY and BINANCE_API_SECRET must be set in .env with real values"
            )

        self.base_url = settings.binance_base_url.rstrip("/")
        self.api_key = settings.binance_api_key
        self.api_secret = settings.binance_api_secret.encode("utf-8")
        self.recv_window = settings.binance_recv_window

    def _signed_get(self, path: str, params: dict[str, Any] | None = None) -> dict[str, Any] | list[Any]:
        query = dict(params or {})
        query["timestamp"] = int(time.time() * 1000)
        query["recvWindow"] = self.recv_window

        encoded = urlencode(query)
        signature = hmac.new(self.api_secret, encoded.encode("utf-8"), hashlib.sha256).hexdigest()
        query["signature"] = signature

        response = requests.get(
            f"{self.base_url}{path}",
            params=query,
            headers={"X-MBX-APIKEY": self.api_key},
            timeout=20,
        )
        if response.status_code >= 400:
            try:
                payload = response.json()
                code = payload.get("code")
                msg = payload.get("msg")
                raise RuntimeError(f"Binance TR API error {code}: {msg}")
            except ValueError:
                response.raise_for_status()

        payload = response.json()
        # Binance TR may return HTTP 200 with an error payload shape.
        if isinstance(payload, dict) and payload.get("code") not in (None, 0, "0"):
            raise RuntimeError(f"Binance TR API error {payload.get('code')}: {payload.get('msg')}")
        return payload

    def get_spot_account(self) -> dict[str, Any]:
        raw = self._signed_get("/api/v3/account")
        if not isinstance(raw, dict):
            raise ValueError("Unexpected account response format")
        return raw

    def get_open_spot_orders(self, symbol: str | None = None) -> list[dict[str, Any]]:
        params = {"symbol": symbol} if symbol else None
        raw = self._signed_get("/api/v3/openOrders", params=params)
        if not isinstance(raw, list):
            raise ValueError("Unexpected open orders response format")
        return raw


def summarize_non_zero_balances(account_payload: dict[str, Any]) -> list[dict[str, float | str]]:
    balances = account_payload.get("balances", [])
    if not isinstance(balances, list):
        return []

    out: list[dict[str, float | str]] = []
    for item in balances:
        asset = item.get("asset")
        free = float(item.get("free", 0.0))
        locked = float(item.get("locked", 0.0))
        total = free + locked
        if total > 0:
            out.append({"asset": asset, "free": free, "locked": locked, "total": total})

    out.sort(key=lambda x: float(x["total"]), reverse=True)
    return out


# Backward-compatible alias used by existing scripts/imports.
BinanceClient = BinanceTRClient
