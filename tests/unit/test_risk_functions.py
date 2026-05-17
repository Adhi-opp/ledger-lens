from pathlib import Path

import pandas as pd

from app.ingestion.market_prices import normalize_market_prices_csv
from app.ingestion.subledger_json import normalize_subledger_json
from app.risk.concentration import concentration_breaches
from app.risk.exposure import build_exposure_frame
from app.risk.var import historical_var


FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"


def test_risk_functions_compute_positive_tail_loss_from_fixture() -> None:
    ledgers = normalize_subledger_json((FIXTURES / "internal_subledger_snapshot.json").read_bytes())
    prices = normalize_market_prices_csv((FIXTURES / "market_prices_nse.csv").read_bytes())
    price_frame = pd.DataFrame(prices)
    latest = price_frame.sort_values("price_ts").groupby(["symbol", "isin"], as_index=False).last()

    positions = pd.DataFrame(
        [row for row in ledgers if row["internal_tx_id"] in {"TX202605150001", "TX202605150002"}]
    )
    positions = positions.merge(
        latest[["symbol", "isin", "close_price"]],
        on=["symbol", "isin"],
    ).rename(columns={"close_price": "market_price"})

    exposures = build_exposure_frame(positions, capital_base=10_000_000.0)
    symbol_exposures = exposures.groupby("symbol", as_index=False)["exposure_amount"].sum()
    var_value = historical_var(price_frame, symbol_exposures, confidence_level=0.99)
    alerts = concentration_breaches(exposures, limit_pct=0.15)

    assert len(exposures) == 2
    assert var_value > 0
    assert alerts == []
