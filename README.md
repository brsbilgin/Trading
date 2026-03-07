# Trading Bot MVP

This workspace contains a minimal trading bot scaffold with:
- MVP strategy rules documentation
- Backtest engine skeleton
- Paper trading runner skeleton
- Experiment and report templates for continuous improvement

## Quick Start

1. Create a virtual environment.

Windows:

```bash
python -m venv .venv
.venv\\Scripts\\activate
```

Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

2. Install dependencies:

```bash
python -m pip install -r requirements.txt
```

3. Configure environment variables:

Windows: `copy .env.example .env`
Linux: `cp .env.example .env`

4. Run backtest example:

```bash
python scripts/run_backtest.py
```

5. Run paper trading loop:

```bash
python -m src.paper_trading.run_paper
```

6. Run EMA parameter optimization:

```bash
python scripts/run_optimize.py
```

Filter examples:

```bash
# Keep only candidates with at least 2 validation trades and max 1% validation DD
python scripts/run_optimize.py --min-trades 2 --max-dd 1.0
```

Continuous auto-improvement loop:

```bash
# One optimization cycle on last 1y data
python scripts/auto_improve.py --days 365 --population 40 --generations 20

# Continuous mode (re-optimize every 30 minutes)
python scripts/auto_improve.py --continuous --sleep-seconds 1800

# Hard filters: keep only candidates with test return >= 0 and validation PF >= 1.05
python scripts/auto_improve.py --min-test-return 0 --min-val-pf 1.05

# If no candidate passes, auto-relax thresholds progressively
python scripts/auto_improve.py --min-test-return 0 --min-val-pf 1.2 --auto-relax --relax-attempts 4

# Optimize with trend filter choices (0 disables filter)
python scripts/auto_improve.py --trend-choices 0,150,200

# Strict trend-only search (never allow trend_ema=0)
python scripts/auto_improve.py --trend-choices 150,200 --enforce-trend-only
```

Outputs:
- `reports/auto_improve_best.csv`: ranked best parameters from latest cycle
- `reports/auto_improve_history.csv`: top candidates over time (cycle history)
- `reports/auto_improve_summary.md`: human-readable cycle summary and top-candidate table

Output columns include `trend_ema`:
- `0` means trend filter disabled
- `>0` means buy signals require `close > EMA(trend_ema)`

Note:
- This automates search and retesting, but cannot guarantee future profit.
- In one-cycle mode, if fallback is used (no candidate passes filters), script exits with code `2` by default.
	- Override with `--fallback-exit-code 0` if you do not want non-zero exit on fallback.

## Binance TR Backtest

1. Fill `.env`:

```bash
BACKTEST_DATA_SOURCE=binance
BINANCE_API_KEY=your_key
BINANCE_API_SECRET=your_secret
BINANCE_BASE_URL=https://www.binance.tr
```

2. Run:

```bash
python scripts/run_backtest.py
```

Backtest output includes:
- Net return
- Max drawdown
- Win rate
- Profit factor

## Binance TR Account Snapshot (Read-only)

Uses signed private endpoint (`GET /api/v3/account`) on configured `BINANCE_BASE_URL` to print:
- Account-level commission and permissions
- Non-zero balances
- Open spot orders count

Run:

```bash
python scripts/check_binance_account.py
```

## Move To Linux

1. Push your latest code to git from Windows.
2. On Linux clone/pull the repo.
3. Create and activate venv:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
cp .env.example .env
```

4. Add your real Binance keys to `.env`.
5. Validate:

```bash
python scripts/run_backtest.py
python scripts/check_binance_account.py
```

### One-Command Linux Bootstrap

You can automate Linux setup + validation with:

```bash
scripts/bootstrap_linux.sh
```

Useful options:

```bash
# Use Binance candles for backtest
scripts/bootstrap_linux.sh --source binance

# Also run signed account snapshot (requires valid API key/secret permissions)
scripts/bootstrap_linux.sh --source binance --with-snapshot

# Skip dependency install when venv is already prepared
scripts/bootstrap_linux.sh --skip-install
```

## VS Code Tasks

Use `Terminal -> Run Task`:
- `Python: Install Requirements`
- `Backtest: Sample Data`
- `Backtest: Binance Data`
- `Paper Trading: Run`
- `Binance: Account Snapshot`
- `Linux: Bootstrap + Validate`
- `Optimize: EMA Grid Search`

## Project Layout

- `docs/mvp_strategy_rules.md`: strategy rules and risk constraints
- `src/backtest/engine.py`: simple backtest engine
- `src/paper_trading/executor.py`: paper order execution logic
- `experiments/template_experiment.md`: experiment log template
- `reports/template_report.md`: report template
