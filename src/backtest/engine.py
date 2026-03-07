from dataclasses import dataclass

import pandas as pd

from src.config import settings
from src.strategy.mvp_strategy import StrategyParams, generate_signal


@dataclass
class BacktestResult:
    initial_capital: float
    final_equity: float
    net_return_pct: float
    trades: int
    max_drawdown_pct: float
    win_rate_pct: float
    profit_factor: float


def run_backtest(df: pd.DataFrame, strategy_params: StrategyParams | None = None) -> BacktestResult:
    params = strategy_params or StrategyParams()
    params.validate()

    cash = settings.initial_capital
    position_qty = 0.0
    entry_notional = 0.0
    trades = 0
    closed_trade_pnls: list[float] = []
    equity_curve: list[float] = [settings.initial_capital]

    start_index = params.slow_ema + 10
    for i in range(start_index, len(df)):
        window = df.iloc[: i + 1]
        signal = generate_signal(window, params=params)
        price = float(window.iloc[-1]["close"])

        # Track equity every step for drawdown calculation.
        equity_curve.append(cash + position_qty * price)

        if signal is None:
            continue

        if signal.side == "buy" and position_qty == 0:
            budget = cash * settings.risk_per_trade * 10  # small leverage-like multiplier for MVP
            notional = min(budget, cash)
            if notional <= 0:
                continue
            fee = notional * settings.commission_bps / 10000
            fill = price * (1 + settings.slippage_bps / 10000)
            qty = max((notional - fee) / fill, 0)
            cash -= notional
            position_qty = qty
            entry_notional = notional
            trades += 1

        elif signal.side == "sell" and position_qty > 0:
            gross = position_qty * price
            fee = gross * settings.commission_bps / 10000
            slip = gross * settings.slippage_bps / 10000
            net_proceeds = gross - fee - slip
            cash += net_proceeds
            closed_trade_pnls.append(net_proceeds - entry_notional)
            position_qty = 0.0
            entry_notional = 0.0
            trades += 1

    final_price = float(df.iloc[-1]["close"])
    final_equity = cash + position_qty * final_price
    net_return_pct = ((final_equity / settings.initial_capital) - 1) * 100

    # If there is an open trade at the end, include unrealized PnL as one observation.
    if position_qty > 0 and entry_notional > 0:
        closed_trade_pnls.append(position_qty * final_price - entry_notional)

    wins = [p for p in closed_trade_pnls if p > 0]
    losses = [p for p in closed_trade_pnls if p < 0]
    win_rate_pct = (len(wins) / len(closed_trade_pnls) * 100) if closed_trade_pnls else 0.0
    gross_profit = sum(wins)
    gross_loss = abs(sum(losses))
    profit_factor = (gross_profit / gross_loss) if gross_loss > 0 else (float("inf") if gross_profit > 0 else 0.0)

    eq = pd.Series(equity_curve)
    running_peak = eq.cummax()
    drawdown = (eq / running_peak) - 1
    max_drawdown_pct = abs(float(drawdown.min())) * 100

    return BacktestResult(
        initial_capital=settings.initial_capital,
        final_equity=final_equity,
        net_return_pct=net_return_pct,
        trades=trades,
        max_drawdown_pct=max_drawdown_pct,
        win_rate_pct=win_rate_pct,
        profit_factor=profit_factor,
    )
