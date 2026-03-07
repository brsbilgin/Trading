from __future__ import annotations

import argparse
import csv
import random
import time
from dataclasses import dataclass
from pathlib import Path
import sys

import pandas as pd
import requests

# Ensure project root is importable when running this file directly.
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.backtest.engine import BacktestResult, run_backtest
from src.config import settings
from src.strategy.mvp_strategy import StrategyParams


def parse_int_list(value: str) -> list[int]:
    out: list[int] = []
    for part in value.split(","):
        part = part.strip()
        if not part:
            continue
        out.append(int(part))
    if not out:
        raise ValueError("List option cannot be empty")
    return out


def normalize_trend_choices(values: list[int]) -> list[int]:
    unique = sorted(set(values))
    valid = [v for v in unique if v == 0 or v >= 30]
    if not valid:
        return [0]
    return valid


def resolve_trend_for_slow(
    requested: int,
    slow: int,
    trend_choices: list[int],
    enforce_trend_only: bool,
) -> int:
    valid = [t for t in trend_choices if t > slow] if enforce_trend_only else [t for t in trend_choices if t == 0 or t > slow]
    if requested in valid:
        return requested
    if valid:
        return min(valid)
    return -1


@dataclass(frozen=True)
class Candidate:
    fast_ema: int
    slow_ema: int
    trend_ema: int = 0

    def to_params(self) -> StrategyParams:
        return StrategyParams(
            fast_ema=self.fast_ema,
            slow_ema=self.slow_ema,
            trend_ema=self.trend_ema,
        )


@dataclass
class EvalRow:
    fast_ema: int
    slow_ema: int
    trend_ema: int
    score: float
    train_return: float
    val_return: float
    test_return: float
    val_dd: float
    val_pf: float
    val_trades: int
    passed_filters: bool


def fetch_ohlcv_1h(symbol: str, days: int) -> pd.DataFrame:
    end_ms = int(time.time() * 1000)
    start_ms = end_ms - days * 24 * 60 * 60 * 1000

    all_rows: list[list[object]] = []
    cursor = start_ms

    while True:
        response = requests.get(
            "https://api.binance.com/api/v3/klines",
            params={
                "symbol": symbol,
                "interval": "1h",
                "startTime": cursor,
                "endTime": end_ms,
                "limit": 1000,
            },
            timeout=20,
        )
        response.raise_for_status()
        batch = response.json()
        if not isinstance(batch, list) or not batch:
            break

        all_rows.extend(batch)
        last_open = int(batch[-1][0])
        next_cursor = last_open + 1
        if next_cursor <= cursor:
            break
        cursor = next_cursor
        if len(batch) < 1000:
            break

    if not all_rows:
        raise RuntimeError("No candle data fetched from Binance public endpoint")

    frame = pd.DataFrame(
        all_rows,
        columns=[
            "open_time",
            "open",
            "high",
            "low",
            "close",
            "volume",
            "close_time",
            "quote_asset_volume",
            "number_of_trades",
            "taker_buy_base_asset_volume",
            "taker_buy_quote_asset_volume",
            "ignore",
        ],
    )

    return pd.DataFrame(
        {
            "timestamp": pd.to_datetime(frame["open_time"], unit="ms", utc=True),
            "open": frame["open"].astype(float),
            "high": frame["high"].astype(float),
            "low": frame["low"].astype(float),
            "close": frame["close"].astype(float),
            "volume": frame["volume"].astype(float),
        }
    )


def split_three_way(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    n = len(df)
    train_end = int(n * 0.6)
    val_end = int(n * 0.8)
    train = df.iloc[:train_end].copy()
    val = df.iloc[train_end:val_end].copy()
    test = df.iloc[val_end:].copy()

    if len(train) < 300 or len(val) < 200 or len(test) < 200:
        raise ValueError("Dataset too small for train/validation/test split")

    return train, val, test


def safe_pf(value: float) -> float:
    if value == float("inf"):
        return 3.0
    return min(value, 3.0)


def score(train: BacktestResult, val: BacktestResult, test: BacktestResult, min_trades: int, max_dd: float) -> float:
    if val.trades < min_trades:
        return -1e9
    if val.max_drawdown_pct > max_dd:
        return -1e9

    overfit_penalty = abs(train.net_return_pct - val.net_return_pct) * 0.4
    return (
        val.net_return_pct * 0.55
        + test.net_return_pct * 0.35
        + train.net_return_pct * 0.10
        + safe_pf(val.profit_factor) * 4.0
        - val.max_drawdown_pct * 0.7
        - overfit_penalty
    )


def score_with_filters(
    train: BacktestResult,
    val: BacktestResult,
    test: BacktestResult,
    min_trades: int,
    max_dd: float,
    min_test_return: float | None,
    min_val_pf: float | None,
) -> float:
    if val.trades < min_trades:
        return -1e9
    if val.max_drawdown_pct > max_dd:
        return -1e9
    if min_test_return is not None and test.net_return_pct < min_test_return:
        return -1e9
    if min_val_pf is not None and safe_pf(val.profit_factor) < min_val_pf:
        return -1e9

    overfit_penalty = abs(train.net_return_pct - val.net_return_pct) * 0.4
    return (
        val.net_return_pct * 0.55
        + test.net_return_pct * 0.35
        + train.net_return_pct * 0.10
        + safe_pf(val.profit_factor) * 4.0
        - val.max_drawdown_pct * 0.7
        - overfit_penalty
    )


def evaluate_candidate(
    candidate: Candidate,
    train_df: pd.DataFrame,
    val_df: pd.DataFrame,
    test_df: pd.DataFrame,
    min_trades: int,
    max_dd: float,
    min_test_return: float | None,
    min_val_pf: float | None,
) -> EvalRow:
    params = candidate.to_params()
    params.validate()

    train_res = run_backtest(train_df, strategy_params=params)
    val_res = run_backtest(val_df, strategy_params=params)
    test_res = run_backtest(test_df, strategy_params=params)

    computed_score = score_with_filters(
        train_res,
        val_res,
        test_res,
        min_trades=min_trades,
        max_dd=max_dd,
        min_test_return=min_test_return,
        min_val_pf=min_val_pf,
    )

    return EvalRow(
        fast_ema=candidate.fast_ema,
        slow_ema=candidate.slow_ema,
        trend_ema=candidate.trend_ema,
        score=round(computed_score, 6),
        train_return=round(train_res.net_return_pct, 4),
        val_return=round(val_res.net_return_pct, 4),
        test_return=round(test_res.net_return_pct, 4),
        val_dd=round(val_res.max_drawdown_pct, 4),
        val_pf=round(safe_pf(val_res.profit_factor), 4),
        val_trades=val_res.trades,
        passed_filters=computed_score > -1e8,
    )


def mutate(
    parent: Candidate,
    rng: random.Random,
    fast_min: int,
    fast_max: int,
    slow_min: int,
    slow_max: int,
    trend_choices: list[int],
    enforce_trend_only: bool,
) -> Candidate:
    fast = parent.fast_ema + rng.randint(-6, 6)
    slow = parent.slow_ema + rng.randint(-12, 12)

    fast = max(fast_min, min(fast_max, fast))
    slow = max(slow_min, min(slow_max, slow))

    if fast >= slow:
        slow = min(slow_max, fast + rng.randint(5, 25))
        if fast >= slow:
            fast = max(fast_min, slow - 5)

    trend = parent.trend_ema
    if rng.random() < 0.35:
        trend = rng.choice(trend_choices)

    resolved = resolve_trend_for_slow(trend, slow, trend_choices, enforce_trend_only)
    if resolved < 0:
        valid_slow = [s for s in range(max(slow_min, fast + 2), slow_max + 1) if resolve_trend_for_slow(trend, s, trend_choices, enforce_trend_only) >= 0]
        if not valid_slow:
            slow = max(slow_min, fast + 2)
            resolved = 0 if not enforce_trend_only else min(trend_choices)
        else:
            slow = rng.choice(valid_slow)
            resolved = resolve_trend_for_slow(trend, slow, trend_choices, enforce_trend_only)

    trend = resolved

    return Candidate(fast_ema=fast, slow_ema=slow, trend_ema=trend)


def seed_population(
    rng: random.Random,
    population_size: int,
    fast_min: int,
    fast_max: int,
    slow_min: int,
    slow_max: int,
    trend_choices: list[int],
    enforce_trend_only: bool,
) -> list[Candidate]:
    out: list[Candidate] = []
    seen: set[tuple[int, int, int]] = set()

    known_path = ROOT / "reports" / "optimization_results.csv"
    if known_path.exists():
        with known_path.open(encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                fast = int(row["fast_ema"])
                slow = int(row["slow_ema"])
                trend = 0
                if enforce_trend_only:
                    trend = resolve_trend_for_slow(min(trend_choices), slow, trend_choices, True)
                    if trend < 0:
                        continue
                key = (fast, slow, trend)
                if fast < slow and key not in seen:
                    seen.add(key)
                    out.append(Candidate(fast_ema=fast, slow_ema=slow, trend_ema=trend))
                if len(out) >= population_size:
                    return out

    while len(out) < population_size:
        fast = rng.randint(fast_min, fast_max)
        slow = rng.randint(max(slow_min, fast + 2), slow_max)
        trend = rng.choice(trend_choices)
        resolved = resolve_trend_for_slow(trend, slow, trend_choices, enforce_trend_only)
        if resolved < 0:
            continue
        trend = resolved
        key = (fast, slow, trend)
        if key in seen:
            continue
        seen.add(key)
        out.append(Candidate(fast_ema=fast, slow_ema=slow, trend_ema=trend))

    return out


def optimize_once(
    symbol: str,
    days: int,
    population: int,
    elite: int,
    generations: int,
    min_trades: int,
    max_dd: float,
    min_test_return: float | None,
    min_val_pf: float | None,
    trend_choices: list[int],
    enforce_trend_only: bool,
    seed: int,
) -> list[EvalRow]:
    rng = random.Random(seed)
    df = fetch_ohlcv_1h(symbol=symbol, days=days)
    train_df, val_df, test_df = split_three_way(df)

    fast_min, fast_max = 5, 80
    slow_min, slow_max = 20, 240

    pool = seed_population(
        rng=rng,
        population_size=population,
        fast_min=fast_min,
        fast_max=fast_max,
        slow_min=slow_min,
        slow_max=slow_max,
        trend_choices=trend_choices,
        enforce_trend_only=enforce_trend_only,
    )

    best_rows: list[EvalRow] = []

    for gen in range(1, generations + 1):
        evaluated = [
            evaluate_candidate(
                candidate=item,
                train_df=train_df,
                val_df=val_df,
                test_df=test_df,
                min_trades=min_trades,
                max_dd=max_dd,
                min_test_return=min_test_return,
                min_val_pf=min_val_pf,
            )
            for item in pool
        ]

        evaluated.sort(key=lambda x: x.score, reverse=True)
        best_rows = evaluated
        best = evaluated[0]
        if best.score <= -1e8:
            print(
                "warning: no candidate passed hard filters in this generation; "
                "relax constraints (min_test_return/min_val_pf/min_trades/max_dd)."
            )
        print(
            f"gen={gen:02d} best=EMA({best.fast_ema},{best.slow_ema}) trend={best.trend_ema} "
            f"score={best.score:.3f} val={best.val_return:.2f}% test={best.test_return:.2f}% "
            f"val_dd={best.val_dd:.2f}% trades={best.val_trades}"
        )

        elite_rows = evaluated[: max(1, min(elite, len(evaluated)))]
        next_pool: list[Candidate] = [
            Candidate(fast_ema=e.fast_ema, slow_ema=e.slow_ema, trend_ema=e.trend_ema)
            for e in elite_rows
        ]
        seen = {(c.fast_ema, c.slow_ema, c.trend_ema) for c in next_pool}

        while len(next_pool) < population:
            parent = rng.choice(next_pool)
            child = mutate(
                parent=parent,
                rng=rng,
                fast_min=fast_min,
                fast_max=fast_max,
                slow_min=slow_min,
                slow_max=slow_max,
                trend_choices=trend_choices,
                enforce_trend_only=enforce_trend_only,
            )
            key = (child.fast_ema, child.slow_ema, child.trend_ema)
            if key in seen:
                continue
            seen.add(key)
            next_pool.append(child)

        pool = next_pool

    return best_rows


def all_filtered(rows: list[EvalRow]) -> bool:
    return all(row.score <= -1e8 for row in rows)


def write_outputs(
    rows: list[EvalRow],
    output: Path,
    history: Path,
    cycle: int,
    fallback_used: bool,
    fallback_reason: str,
) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    history.parent.mkdir(parents=True, exist_ok=True)

    fields = [
        "rank",
        "fast_ema",
        "slow_ema",
        "trend_ema",
        "score",
        "train_return",
        "val_return",
        "test_return",
        "val_dd",
        "val_pf",
        "val_trades",
        "passed_filters",
        "fallback_used",
        "fallback_reason",
    ]

    with output.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for idx, row in enumerate(rows, start=1):
            writer.writerow(
                {
                    "rank": idx,
                    "fast_ema": row.fast_ema,
                    "slow_ema": row.slow_ema,
                    "trend_ema": row.trend_ema,
                    "score": row.score,
                    "train_return": row.train_return,
                    "val_return": row.val_return,
                    "test_return": row.test_return,
                    "val_dd": row.val_dd,
                    "val_pf": row.val_pf,
                    "val_trades": row.val_trades,
                    "passed_filters": row.passed_filters,
                    "fallback_used": fallback_used,
                    "fallback_reason": fallback_reason,
                }
            )

    history_exists = history.exists()
    fields_history = [
        "timestamp",
        "cycle",
        "rank",
        "fast_ema",
        "slow_ema",
        "trend_ema",
        "score",
        "train_return",
        "val_return",
        "test_return",
        "val_dd",
        "val_pf",
        "val_trades",
        "passed_filters",
        "fallback_used",
        "fallback_reason",
    ]

    if history_exists:
        try:
            with history.open("r", encoding="utf-8") as f:
                header = f.readline().strip()
            expected_header = ",".join(fields_history)
            if header != expected_header:
                rotated = history.with_suffix(f".schema_backup_{int(time.time())}.csv")
                history.rename(rotated)
                history_exists = False
                print(f"history schema changed; rotated old file to: {rotated}")
        except Exception:
            history_exists = False

    with history.open("a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields_history)
        if not history_exists:
            writer.writeheader()

        now = int(time.time())
        for idx, row in enumerate(rows[:10], start=1):
            writer.writerow(
                {
                    "timestamp": now,
                    "cycle": cycle,
                    "rank": idx,
                    "fast_ema": row.fast_ema,
                    "slow_ema": row.slow_ema,
                    "trend_ema": row.trend_ema,
                    "score": row.score,
                    "train_return": row.train_return,
                    "val_return": row.val_return,
                    "test_return": row.test_return,
                    "val_dd": row.val_dd,
                    "val_pf": row.val_pf,
                    "val_trades": row.val_trades,
                    "passed_filters": row.passed_filters,
                    "fallback_used": fallback_used,
                    "fallback_reason": fallback_reason,
                }
            )


def write_summary(
    rows: list[EvalRow],
    summary_path: Path,
    history_path: Path,
    cycle: int,
    symbol: str,
    days: int,
    attempts: int,
    min_trades: int,
    max_dd: float,
    min_test_return: float | None,
    min_val_pf: float | None,
    fallback_used: bool,
    fallback_reason: str,
) -> None:
    summary_path.parent.mkdir(parents=True, exist_ok=True)

    passed = [r for r in rows if r.passed_filters]
    best = rows[0]

    prev_best_line = "No previous cycle found."
    if history_path.exists():
        with history_path.open(encoding="utf-8") as f:
            entries = list(csv.DictReader(f))
        rank1 = [e for e in entries if e.get("rank") == "1"]
        if len(rank1) >= 2:
            prev = rank1[-2]
            delta_val = best.val_return - float(prev["val_return"])
            delta_test = best.test_return - float(prev["test_return"])
            prev_best_line = (
                f"Prev best EMA({prev['fast_ema']},{prev['slow_ema']}) | "
                f"delta val={delta_val:+.4f}% | delta test={delta_test:+.4f}%"
            )

    lines: list[str] = []
    lines.append("# Auto Improve Summary")
    lines.append("")
    lines.append(f"- cycle: {cycle}")
    lines.append(f"- symbol: {symbol}")
    lines.append(f"- lookback_days: {days}")
    lines.append(f"- attempts: {attempts}")
    lines.append(f"- filters: min_trades={min_trades}, max_dd={max_dd}, min_test_return={min_test_return}, min_val_pf={min_val_pf}")
    lines.append(f"- passed_filters_count: {len(passed)}/{len(rows)}")
    lines.append(f"- fallback_used: {fallback_used}")
    if fallback_used:
        lines.append(f"- fallback_reason: {fallback_reason}")
    lines.append("")
    lines.append("## Best Candidate")
    lines.append("")
    lines.append(
        f"EMA({best.fast_ema},{best.slow_ema}) | trend={best.trend_ema} | score={best.score:.4f} | "
        f"train={best.train_return:.4f}% | val={best.val_return:.4f}% | test={best.test_return:.4f}% | "
        f"val_dd={best.val_dd:.4f}% | val_pf={best.val_pf:.4f} | val_trades={best.val_trades}"
    )
    lines.append("")
    lines.append("## Change vs Previous Cycle")
    lines.append("")
    lines.append(prev_best_line)
    lines.append("")
    lines.append("## Top 10 Candidates")
    lines.append("")
    lines.append("| rank | ema | trend | score | train% | val% | test% | val_dd% | val_pf | trades | passed |")
    lines.append("|---:|:---:|:---:|---:|---:|---:|---:|---:|---:|---:|:---:|")
    for idx, row in enumerate(rows[:10], start=1):
        lines.append(
            f"| {idx} | {row.fast_ema}/{row.slow_ema} | {row.trend_ema} | {row.score:.4f} | {row.train_return:.4f} | "
            f"{row.val_return:.4f} | {row.test_return:.4f} | {row.val_dd:.4f} | {row.val_pf:.4f} | "
            f"{row.val_trades} | {row.passed_filters} |"
        )

    summary_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Auto-improve EMA strategy and keep retesting continuously")
    parser.add_argument("--symbol", type=str, default=settings.symbol)
    parser.add_argument("--days", type=int, default=365)
    parser.add_argument("--population", type=int, default=40)
    parser.add_argument("--elite", type=int, default=10)
    parser.add_argument("--generations", type=int, default=20)
    parser.add_argument("--min-trades", type=int, default=20)
    parser.add_argument("--max-dd", type=float, default=20.0)
    parser.add_argument(
        "--trend-choices",
        type=str,
        default="0,150,200",
        help="Comma-separated trend EMA choices (0 disables filter)",
    )
    parser.add_argument(
        "--enforce-trend-only",
        action="store_true",
        help="Disallow trend_ema=0 candidates; require trend EMA filter on all candidates",
    )
    parser.add_argument("--min-test-return", type=float, default=None)
    parser.add_argument("--min-val-pf", type=float, default=None)
    parser.add_argument("--auto-relax", action="store_true")
    parser.add_argument("--relax-attempts", type=int, default=4)
    parser.add_argument("--relax-test-step", type=float, default=0.25)
    parser.add_argument("--relax-pf-step", type=float, default=0.05)
    parser.add_argument("--relax-maxdd-step", type=float, default=1.0)
    parser.add_argument("--relax-min-trades-step", type=int, default=2)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--continuous", action="store_true")
    parser.add_argument("--sleep-seconds", type=int, default=1800)
    parser.add_argument("--output", type=str, default="reports/auto_improve_best.csv")
    parser.add_argument("--history", type=str, default="reports/auto_improve_history.csv")
    parser.add_argument("--summary", type=str, default="reports/auto_improve_summary.md")
    parser.add_argument(
        "--fallback-exit-code",
        type=int,
        default=2,
        help="Process exit code when fallback is used in non-continuous mode (default: 2)",
    )
    args = parser.parse_args()
    trend_choices = normalize_trend_choices(parse_int_list(args.trend_choices))

    cycle = 0
    output_path = ROOT / args.output
    history_path = ROOT / args.history
    summary_path = ROOT / args.summary

    while True:
        cycle += 1
        run_min_trades = args.min_trades
        run_max_dd = args.max_dd
        run_min_test_return = args.min_test_return
        run_min_val_pf = args.min_val_pf

        attempts = 0
        fallback_used = False
        fallback_reason = ""
        while True:
            attempts += 1
            print(
                f"\n[cycle {cycle}] attempt={attempts} symbol={args.symbol} days={args.days} "
                f"pop={args.population} gen={args.generations} min_trades={run_min_trades} "
                f"max_dd={run_max_dd} min_test_return={run_min_test_return} min_val_pf={run_min_val_pf} "
                f"trend_choices={trend_choices} enforce_trend_only={args.enforce_trend_only}"
            )

            rows = optimize_once(
                symbol=args.symbol,
                days=args.days,
                population=args.population,
                elite=args.elite,
                generations=args.generations,
                min_trades=run_min_trades,
                max_dd=run_max_dd,
                min_test_return=run_min_test_return,
                min_val_pf=run_min_val_pf,
                trend_choices=trend_choices,
                enforce_trend_only=args.enforce_trend_only,
                seed=args.seed + cycle + attempts,
            )

            if not (args.auto_relax and all_filtered(rows) and attempts < max(1, args.relax_attempts)):
                break

            # If all candidates were filtered out, progressively relax constraints.
            run_min_trades = max(0, run_min_trades - max(1, args.relax_min_trades_step))
            run_max_dd = run_max_dd + max(0.1, args.relax_maxdd_step)
            if run_min_test_return is not None:
                run_min_test_return = run_min_test_return - max(0.01, args.relax_test_step)
            if run_min_val_pf is not None:
                run_min_val_pf = max(0.0, run_min_val_pf - max(0.01, args.relax_pf_step))

            print(
                "auto-relax applied: "
                f"min_trades={run_min_trades}, max_dd={run_max_dd}, "
                f"min_test_return={run_min_test_return}, min_val_pf={run_min_val_pf}"
            )

        if all_filtered(rows):
            fallback_used = True
            fallback_reason = (
                "all candidates failed hard filters; exporting best-ranked fallback from final attempt"
            )
            print(f"fallback enabled: {fallback_reason}")

        write_outputs(
            rows=rows,
            output=output_path,
            history=history_path,
            cycle=cycle,
            fallback_used=fallback_used,
            fallback_reason=fallback_reason,
        )
        write_summary(
            rows=rows,
            summary_path=summary_path,
            history_path=history_path,
            cycle=cycle,
            symbol=args.symbol,
            days=args.days,
            attempts=attempts,
            min_trades=run_min_trades,
            max_dd=run_max_dd,
            min_test_return=run_min_test_return,
            min_val_pf=run_min_val_pf,
            fallback_used=fallback_used,
            fallback_reason=fallback_reason,
        )
        best = rows[0]
        print(
            f"cycle={cycle} best=EMA({best.fast_ema},{best.slow_ema}) trend={best.trend_ema} "
            f"score={best.score:.3f} val={best.val_return:.2f}% test={best.test_return:.2f}%"
        )
        print(f"saved: {output_path}")
        print(f"history: {history_path}")
        print(f"summary: {summary_path}")

        if fallback_used and not args.continuous and args.fallback_exit_code != 0:
            print(
                f"exiting with code {args.fallback_exit_code} because fallback mode was used "
                "(no candidate passed hard filters)."
            )
            sys.exit(args.fallback_exit_code)

        if not args.continuous:
            break

        print(f"sleeping {args.sleep_seconds}s before next cycle...")
        time.sleep(args.sleep_seconds)


if __name__ == "__main__":
    main()
