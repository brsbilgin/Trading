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

## Binance Backtest

1. Fill `.env`:

```bash
BACKTEST_DATA_SOURCE=binance
BINANCE_API_KEY=your_key
BINANCE_API_SECRET=your_secret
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

## Binance Account Snapshot (Read-only)

Uses signed private endpoint (`GET /api/v3/account`) to print:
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

## VS Code Tasks

Use `Terminal -> Run Task`:
- `Python: Install Requirements`
- `Backtest: Sample Data`
- `Backtest: Binance Data`
- `Paper Trading: Run`
- `Binance: Account Snapshot`

## Project Layout

- `docs/mvp_strategy_rules.md`: strategy rules and risk constraints
- `src/backtest/engine.py`: simple backtest engine
- `src/paper_trading/executor.py`: paper order execution logic
- `experiments/template_experiment.md`: experiment log template
- `reports/template_report.md`: report template
