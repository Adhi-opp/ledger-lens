from __future__ import annotations

import pandas as pd


def concentration_breaches(
    exposures: pd.DataFrame,
    limit_pct: float,
) -> list[dict]:
    if exposures.empty:
        return []

    alerts: list[dict] = []
    symbol_exposure = exposures.groupby("symbol", as_index=False)["exposure_amount"].sum()
    symbol_exposure["exposure_pct"] = symbol_exposure["exposure_amount"].abs() / exposures[
        "capital_base"
    ].iloc[0]

    counterparty_exposure = exposures.groupby("counterparty_code", as_index=False)[
        "exposure_amount"
    ].sum()
    counterparty_exposure["exposure_pct"] = counterparty_exposure["exposure_amount"].abs() / exposures[
        "capital_base"
    ].iloc[0]

    for row in symbol_exposure[symbol_exposure["exposure_pct"] > limit_pct].to_dict(
        orient="records"
    ):
        alerts.append(
            {
                "dimension": "SYMBOL",
                "dimension_value": row["symbol"],
                "exposure_pct": row["exposure_pct"],
                "limit_pct": limit_pct,
            }
        )

    for row in counterparty_exposure[
        counterparty_exposure["exposure_pct"] > limit_pct
    ].to_dict(orient="records"):
        alerts.append(
            {
                "dimension": "COUNTERPARTY",
                "dimension_value": row["counterparty_code"],
                "exposure_pct": row["exposure_pct"],
                "limit_pct": limit_pct,
            }
        )

    return alerts
