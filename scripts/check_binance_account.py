from pathlib import Path
import sys

# Ensure project root is importable when running this file directly.
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.config import settings
from src.exchange.binance_client import BinanceClient, summarize_non_zero_balances


def main() -> None:
    try:
        client = BinanceClient()
        account = client.get_spot_account()
        open_orders = client.get_open_spot_orders(symbol=settings.symbol)
        balances = summarize_non_zero_balances(account)
    except Exception as exc:
        print(f"Account snapshot failed: {exc}")
        return

    print("Binance Account Snapshot")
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
