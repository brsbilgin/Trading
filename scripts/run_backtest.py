from pathlib import Path
import sys

# Ensure project root is importable when running this file directly.
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.config import settings
from src.backtest.engine import run_backtest
from src.data.feed import load_backtest_ohlcv


def main() -> None:
    df = load_backtest_ohlcv()
    result = run_backtest(df)

    print("Backtest Result")
    print(f"Data source     : {settings.backtest_data_source}")
    print(f"Symbol/timeframe: {settings.symbol} / {settings.timeframe}")
    print(f"Bars            : {len(df)}")
    print(f"Initial capital : {result.initial_capital:.2f}")
    print(f"Final equity    : {result.final_equity:.2f}")
    print(f"Net return (%)  : {result.net_return_pct:.2f}")
    print(f"Max DD (%)      : {result.max_drawdown_pct:.2f}")
    print(f"Win rate (%)    : {result.win_rate_pct:.2f}")
    pf = "inf" if result.profit_factor == float("inf") else f"{result.profit_factor:.2f}"
    print(f"Profit factor   : {pf}")
    print(f"Trades          : {result.trades}")


if __name__ == "__main__":
    main()
