# Migration Log (Windows -> Linux)

## Scope
This document summarizes what was built and verified in the current workspace so work can continue on Linux without chat history.

## Implemented Features
- MVP strategy scaffold with EMA20/EMA50 crossover signal.
- Backtest engine with costs (commission/slippage) and core metrics.
- Paper trading runner (simulation loop).
- Binance public OHLCV integration for backtest data source.
- Binance signed read-only account snapshot script.

## Key Files
- `src/strategy/mvp_strategy.py`
- `src/backtest/engine.py`
- `scripts/run_backtest.py`
- `src/data/feed.py`
- `src/exchange/binance_client.py`
- `scripts/check_binance_account.py`
- `.vscode/tasks.json`
- `.env.example`
- `README.md`

## Backtest Metrics Added
- Net return (%)
- Max drawdown (%)
- Win rate (%)
- Profit factor
- Number of trades

## Config Variables
- `SYMBOL`
- `TIMEFRAME`
- `INITIAL_CAPITAL`
- `RISK_PER_TRADE`
- `COMMISSION_BPS`
- `SLIPPAGE_BPS`
- `PAPER_LOOP_SECONDS`
- `BACKTEST_DATA_SOURCE` (`sample` or `binance`)
- `BACKTEST_LIMIT`
- `BINANCE_API_KEY`
- `BINANCE_API_SECRET`
- `BINANCE_BASE_URL`
- `BINANCE_RECV_WINDOW`

## Security Notes
- `.env` is ignored by git.
- `.env.example` must not contain real secrets.
- API keys were rotated after accidental exposure in template content.

## Known Runtime Status
- Binance public data backtest works.
- Signed account endpoint returns Binance auth error when API key/IP/permissions are not valid (`-2015`).
- Error handling now reports Binance code/message for easier debugging.

## VS Code Tasks
- `Python: Install Requirements`
- `Backtest: Sample Data`
- `Backtest: Binance Data`
- `Paper Trading: Run`
- `Binance: Account Snapshot`

## Linux Bring-up Steps
1. Clone repo on Linux.
2. `python3 -m venv .venv`
3. `source .venv/bin/activate`
4. `python -m pip install --upgrade pip`
5. `python -m pip install -r requirements.txt`
6. `cp .env.example .env`
7. Fill real Binance credentials in `.env`.
8. Run:
   - `python scripts/run_backtest.py`
   - `python scripts/check_binance_account.py`

## Next Suggested Work
- Add futures account snapshot support (separate endpoint/client path).
- Add richer analytics (equity curve export, Sharpe, rolling DD).
- Add tests for backtest metrics and Binance response parsing.
