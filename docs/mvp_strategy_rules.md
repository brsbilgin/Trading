# MVP Strategy Rules

## Objective
Build a simple, testable baseline strategy that can be improved iteratively.

## Universe
- Instrument: single symbol (default `BTCUSDT`)
- Timeframe: `1h`

## Signal Logic
- Fast EMA length: 20
- Slow EMA length: 50
- Long entry: fast EMA crosses above slow EMA
- Exit: fast EMA crosses below slow EMA

## Position Sizing
- Risk per trade: 1% of current equity
- Position value is capped at available cash

## Risk Rules
- One open position at a time
- No averaging down
- Include commission and slippage on each fill

## Evaluation Metrics
- Net return
- Max drawdown
- Win rate
- Number of trades
- Profit factor

## Improvement Loop
1. Define a single hypothesis.
2. Run backtest with unchanged baseline except hypothesis variable.
3. Log experiment using `experiments/template_experiment.md`.
4. Publish result using `reports/template_report.md`.
5. Keep changes only if metrics improve without unacceptable drawdown increase.
