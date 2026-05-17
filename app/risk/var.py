from __future__ import annotations

import numpy as np
import pandas as pd


def historical_var(
    price_history: pd.DataFrame,
    current_symbol_exposures: pd.DataFrame,
    confidence_level: float,
) -> float:
    if price_history.empty:
        raise ValueError("market price history is required for historical VaR")
    if current_symbol_exposures.empty:
        raise ValueError("current reconciled exposure is required for historical VaR")

    history = price_history.copy()
    history["trade_date"] = pd.to_datetime(history["trade_date"])
    history["close_price"] = history["close_price"].astype(float)
    pivot = (
        history.groupby(["trade_date", "symbol"])["close_price"]
        .last()
        .unstack("symbol")
        .sort_index()
    )
    pivot = pivot.dropna(axis=1, how="any")
    returns = pivot.pct_change(fill_method=None).dropna(how="any")
    if returns.empty:
        raise ValueError("at least two complete price observations are required for VaR")

    exposures = current_symbol_exposures.set_index("symbol")["exposure_amount"].astype(float)
    common_symbols = [symbol for symbol in returns.columns if symbol in exposures.index]
    if not common_symbols:
        raise ValueError("price history and current exposure symbols do not overlap")

    aligned_returns = returns[common_symbols].to_numpy(dtype=np.float64)
    aligned_exposures = exposures.loc[common_symbols].to_numpy(dtype=np.float64)
    portfolio_pnl = aligned_returns @ aligned_exposures
    percentile = (1 - confidence_level) * 100
    return max(float(-np.percentile(portfolio_pnl, percentile)), 0.0)
