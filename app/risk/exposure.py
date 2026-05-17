from __future__ import annotations

import numpy as np
import pandas as pd


def build_exposure_frame(positions: pd.DataFrame, capital_base: float) -> pd.DataFrame:
    if positions.empty:
        return pd.DataFrame(
            columns=[
                "symbol",
                "isin",
                "counterparty_code",
                "net_quantity",
                "market_price",
                "exposure_amount",
                "capital_base",
                "exposure_pct",
            ]
        )

    frame = positions.copy()
    frame["quantity_float"] = frame["quantity"].astype(float)
    frame["market_price_float"] = frame["market_price"].astype(float)
    frame["signed_quantity"] = np.where(
        frame["side"].eq("BUY"),
        frame["quantity_float"],
        -frame["quantity_float"],
    )
    grouped = (
        frame.groupby(["symbol", "isin", "counterparty_code"], as_index=False)
        .agg(net_quantity=("signed_quantity", "sum"), market_price=("market_price_float", "last"))
    )
    grouped["exposure_amount"] = grouped["net_quantity"] * grouped["market_price"]
    grouped["capital_base"] = capital_base
    grouped["exposure_pct"] = grouped["exposure_amount"].abs() / capital_base
    return grouped
