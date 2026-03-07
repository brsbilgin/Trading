import os
from dataclasses import dataclass

from dotenv import load_dotenv


load_dotenv()


@dataclass
class Settings:
    symbol: str = os.getenv("SYMBOL", "BTCUSDT")
    timeframe: str = os.getenv("TIMEFRAME", "1h")
    initial_capital: float = float(os.getenv("INITIAL_CAPITAL", "10000"))
    risk_per_trade: float = float(os.getenv("RISK_PER_TRADE", "0.01"))
    commission_bps: float = float(os.getenv("COMMISSION_BPS", "5"))
    slippage_bps: float = float(os.getenv("SLIPPAGE_BPS", "2"))
    paper_loop_seconds: int = int(os.getenv("PAPER_LOOP_SECONDS", "10"))
    backtest_data_source: str = os.getenv("BACKTEST_DATA_SOURCE", "sample")
    backtest_limit: int = int(os.getenv("BACKTEST_LIMIT", "600"))
    binance_api_key: str = os.getenv("BINANCE_API_KEY", "")
    binance_api_secret: str = os.getenv("BINANCE_API_SECRET", "")
    # Binance TR API host. Keep configurable for future endpoint changes.
    binance_base_url: str = os.getenv("BINANCE_BASE_URL", "https://www.binance.tr")
    binance_recv_window: int = int(os.getenv("BINANCE_RECV_WINDOW", "5000"))


settings = Settings()
