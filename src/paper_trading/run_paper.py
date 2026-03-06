import time

from src.config import settings
from src.data.feed import load_sample_ohlcv
from src.paper_trading.executor import PaperAccount, execute_paper_signal
from src.strategy.mvp_strategy import generate_signal


def main() -> None:
    account = PaperAccount(cash=settings.initial_capital)
    print(f"Starting paper loop for {settings.symbol} ({settings.timeframe})")

    for _ in range(3):
        df = load_sample_ohlcv(rows=300)
        signal = generate_signal(df)
        last_price = float(df.iloc[-1]["close"])

        if signal:
            result = execute_paper_signal(account, signal.side, last_price)
            print(f"Signal={signal.side} reason={signal.reason} -> {result}")
        else:
            print("No signal")

        time.sleep(settings.paper_loop_seconds)

    equity = account.cash + account.qty * last_price
    print(f"Final paper equity: {equity:.2f}")


if __name__ == "__main__":
    main()
