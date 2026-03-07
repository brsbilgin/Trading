from pathlib import Path
import sys
import re
import time

import requests

# Ensure project root is importable when running this file directly.
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.config import settings
from src.exchange.binance_client import BinanceTRClient, summarize_non_zero_balances


def _mask_secret(value: str) -> str:
    if not value:
        return "<empty>"
    if len(value) <= 8:
        return "*" * len(value)
    return f"{value[:4]}...{value[-4:]} (len={len(value)})"


def _extract_error_code(message: str) -> str | None:
    match = re.search(r"error\s+(-?\d+)", message, flags=re.IGNORECASE)
    if match:
        return match.group(1)
    return None


def print_self_check(error_message: str) -> None:
    print("\nSelf-check diagnostics")
    print(f"Base URL         : {settings.binance_base_url}")
    print(f"Symbol           : {settings.symbol}")
    print(f"API key present  : {bool(settings.binance_api_key)}")
    print(f"API secret present: {bool(settings.binance_api_secret)}")
    print(f"API key preview  : {_mask_secret(settings.binance_api_key)}")

    base_url = settings.binance_base_url.rstrip("/")
    try:
        response = requests.get(f"{base_url}/api/v3/time", timeout=10)
        payload = response.json()
        print(f"/api/v3/time HTTP: {response.status_code}")
        if isinstance(payload, dict) and "serverTime" in payload:
            drift_ms = int(time.time() * 1000) - int(payload["serverTime"])
            print(f"Clock drift (ms) : {drift_ms}")
        else:
            code = payload.get("code") if isinstance(payload, dict) else "n/a"
            msg = payload.get("msg") if isinstance(payload, dict) else str(payload)
            print(f"Time payload code: {code}")
            print(f"Time payload msg : {msg}")
    except Exception as exc:
        print(f"/api/v3/time check failed: {exc}")

    try:
        public_ip = requests.get("https://api.ipify.org", timeout=8).text.strip()
        print(f"Public IP        : {public_ip}")
    except Exception as exc:
        print(f"Public IP check failed: {exc}")

    code = _extract_error_code(error_message)
    if code in {"-2015", "3701"}:
        print("Likely cause      : key/IP/permission issue on Binance TR")
        print("Action 1          : Verify API key belongs to Binance TR account")
        print("Action 2          : Enable read permission for this key")
        print("Action 3          : If IP whitelist is on, add the Public IP above")
        print("Action 4          : Re-create/rotate key and retry")


def main() -> None:
    try:
        client = BinanceTRClient()
        account = client.get_spot_account()
        open_orders = client.get_open_spot_orders(symbol=settings.symbol)
        balances = summarize_non_zero_balances(account)
    except Exception as exc:
        message = str(exc)
        print(f"Account snapshot failed: {message}")
        print_self_check(message)
        return

    print("Binance TR Account Snapshot")
    print(f"Can trade        : {account.get('canTrade')}")
    print(f"Can withdraw     : {account.get('canWithdraw')}")
    print(f"Can deposit      : {account.get('canDeposit')}")
    print(f"Maker commission : {account.get('makerCommission')}")
    print(f"Taker commission : {account.get('takerCommission')}")
    print(f"Open orders ({settings.symbol}): {len(open_orders)}")
    print(f"Non-zero balances: {len(balances)}")

    if not balances:
        print("No non-zero balances found.")
        return

    print("Top balances:")
    for item in balances[:15]:
        print(
            f"- {item['asset']}: total={item['total']:.8f}, "
            f"free={item['free']:.8f}, locked={item['locked']:.8f}"
        )


if __name__ == "__main__":
    main()
