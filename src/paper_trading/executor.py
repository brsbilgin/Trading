from dataclasses import dataclass


@dataclass
class PaperAccount:
    cash: float
    qty: float = 0.0


def execute_paper_signal(account: PaperAccount, signal_side: str, price: float) -> str:
    if signal_side == "buy" and account.qty == 0 and account.cash > 0:
        account.qty = account.cash / price
        account.cash = 0.0
        return f"BUY filled at {price:.2f}, qty={account.qty:.6f}"

    if signal_side == "sell" and account.qty > 0:
        account.cash = account.qty * price
        account.qty = 0.0
        return f"SELL filled at {price:.2f}, cash={account.cash:.2f}"

    return "No action"
