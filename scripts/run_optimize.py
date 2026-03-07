from __future__ import annotations

import argparse
import csv
from datetime import UTC, datetime
from itertools import product
from pathlib import Path
import sys

import pandas as pd

# Ensure project root is importable when running this file directly.
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.backtest.engine import BacktestResult, run_backtest
from src.data.feed import load_backtest_ohlcv
from src.strategy.mvp_strategy import StrategyParams


def parse_int_list(value: str) -> list[int]:
    out = []
    for part in value.split(","):
        part = part.strip()
        if not part:
            continue
        out.append(int(part))
    if not out:
        raise argparse.ArgumentTypeError("List cannot be empty")
    return out


def split_train_validation(df: pd.DataFrame, train_ratio: float) -> tuple[pd.DataFrame, pd.DataFrame]:
    if not 0.5 <= train_ratio <= 0.9:
        raise ValueError("train_ratio must be between 0.5 and 0.9")
    cut = int(len(df) * train_ratio)
    train = df.iloc[:cut].copy()
    validation = df.iloc[cut:].copy()
    if len(train) < 100 or len(validation) < 80:
        raise ValueError("Dataset too small for optimization split")
    return train, validation


def score_result(result: BacktestResult) -> float:
    # Penalize fragile curves while rewarding return and trade quality.
    dd_penalty = 0.8 * result.max_drawdown_pct
    trade_bonus = min(result.trades, 40) * 0.05
    pf_component = min(result.profit_factor, 3.0) * 8 if result.profit_factor != float("inf") else 24
    return result.net_return_pct + pf_component + trade_bonus - dd_penalty


def evaluate_params(
    params: StrategyParams,
    train_df: pd.DataFrame,
    validation_df: pd.DataFrame,
) -> dict[str, float | int]:
    train = run_backtest(train_df, strategy_params=params)
    validation = run_backtest(validation_df, strategy_params=params)

    return {
        "fast_ema": params.fast_ema,
        "slow_ema": params.slow_ema,
        "train_score": round(score_result(train), 4),
        "val_score": round(score_result(validation), 4),
        "train_return": round(train.net_return_pct, 4),
        "val_return": round(validation.net_return_pct, 4),
        "train_max_dd": round(train.max_drawdown_pct, 4),
        "val_max_dd": round(validation.max_drawdown_pct, 4),
        "train_pf": round(train.profit_factor, 4) if train.profit_factor != float("inf") else 999.0,
        "val_pf": round(validation.profit_factor, 4) if validation.profit_factor != float("inf") else 999.0,
        "train_trades": train.trades,
        "val_trades": validation.trades,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Grid-search EMA parameters for MVP strategy")
    parser.add_argument("--fast", type=parse_int_list, default=[8, 12, 20, 30], help="Comma-separated fast EMA list")
    parser.add_argument("--slow", type=parse_int_list, default=[34, 50, 80, 120], help="Comma-separated slow EMA list")
    parser.add_argument("--train-ratio", type=float, default=0.7, help="Train split ratio (0.5-0.9)")
    parser.add_argument("--top", type=int, default=10, help="Top N rows to print")
    parser.add_argument(
        "--min-trades",
        type=int,
        default=0,
        help="Minimum validation trade count required to keep a row",
    )
    parser.add_argument(
        "--max-dd",
        type=float,
        default=None,
        help="Maximum allowed validation max drawdown percentage",
    )
    parser.add_argument(
        "--output",
        type=str,
        default="reports/optimization_results.csv",
        help="CSV output path",
    )
    args = parser.parse_args()

    df = load_backtest_ohlcv()
    train_df, validation_df = split_train_validation(df, args.train_ratio)

    rows: list[dict[str, float | int]] = []
    for fast, slow in product(args.fast, args.slow):
        if fast >= slow:
            continue
        params = StrategyParams(fast_ema=fast, slow_ema=slow)
        rows.append(evaluate_params(params, train_df=train_df, validation_df=validation_df))

    if not rows:
        raise ValueError("No valid parameter combinations to evaluate")

    if args.min_trades > 0:
        rows = [r for r in rows if int(r["val_trades"]) >= args.min_trades]

    if args.max_dd is not None:
        rows = [r for r in rows if float(r["val_max_dd"]) <= args.max_dd]

    if not rows:
        raise ValueError("No parameter combinations left after filtering")

    rows.sort(key=lambda x: (float(x["val_score"]), float(x["val_return"])), reverse=True)

    output_path = ROOT / args.output
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    top = max(1, args.top)
    now = datetime.now(UTC).isoformat(timespec="seconds")
    print(f"Optimization finished at {now} UTC")
    print(f"Data rows: {len(df)} | train={len(train_df)} validation={len(validation_df)}")
    print(f"Combinations evaluated: {len(rows)}")
    print(f"Filter min trades: {args.min_trades}")
    print(f"Filter max DD    : {args.max_dd if args.max_dd is not None else 'none'}")
    print(f"Saved CSV: {output_path}")
    print()
    print("Top candidates")
    for idx, row in enumerate(rows[:top], start=1):
        print(
            f"{idx:02d}. EMA({row['fast_ema']},{row['slow_ema']}) "
            f"val_score={row['val_score']:.2f} "
            f"val_return={row['val_return']:.2f}% "
            f"val_dd={row['val_max_dd']:.2f}% "
            f"val_pf={row['val_pf']:.2f} "
            f"val_trades={row['val_trades']}"
        )


if __name__ == "__main__":
    main()
