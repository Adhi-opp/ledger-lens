from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Optional

from app.domain.enums import InstrumentType, Segment


# Lot sizes for the underlyings present in the user's tradebooks. Values reflect
# 2026 NSE/MCX contract specifications. Unknown underlyings default to 1 share,
# which is safe for equity cash and forces explicit configuration for new F&O.
_LOT_SIZE_OVERRIDES: dict[str, int] = {
    # NSE F&O indices
    "NIFTY": 75,
    "BANKNIFTY": 15,
    "FINNIFTY": 25,
    "MIDCPNIFTY": 50,
    "NIFTYNXT50": 25,
    "SENSEX": 10,
    "BANKEX": 15,
    # NSE F&O stocks observed in the FO tradebook
    "HINDPETRO": 2700,
    # MCX commodities
    "CRUDEOIL": 100,
    "CRUDEOILM": 10,
    "NATURALGAS": 1250,
    "NATGASMINI": 250,
    "GOLD": 100,
    "GOLDM": 10,
    "GOLDGUINEA": 8,
    "SILVER": 30,
    "SILVERM": 5,
    "SILVERMIC": 1,
    "COPPER": 2500,
    "ZINC": 5000,
    "LEAD": 5000,
    "ALUMINIUM": 5000,
    "NICKEL": 1500,
    "COTTON": 25,
    "MENTHAOIL": 360,
}


@dataclass(frozen=True)
class Instrument:
    """Structured view of a tradingsymbol.

    For equity cash, only ``underlying`` and ``instrument_type`` are populated;
    ``strike``, ``expiry``, and ``option_right`` are None. For futures, ``expiry``
    is populated. For options, all of ``strike``, ``expiry``, and the CE/PE
    encoding (via ``instrument_type``) are populated.
    """

    underlying: str
    instrument_type: InstrumentType
    segment: Segment
    lot_size: int
    expiry: Optional[date] = None
    strike: Optional[Decimal] = None
    raw_symbol: str = ""

    @property
    def is_option(self) -> bool:
        return self.instrument_type in {InstrumentType.OPT_CE, InstrumentType.OPT_PE}

    @property
    def is_derivative(self) -> bool:
        return self.instrument_type != InstrumentType.EQ_CASH


_UNDERLYING_CLEAN_RE = re.compile(r"[^A-Z0-9]")


def lot_size_for(underlying: str) -> int:
    """Look up the contract lot size for an underlying. Defaults to 1.

    Callers should treat the default of 1 as "unknown — treat quantity as
    already expressed in shares" rather than as a true lot of one. F&O notional
    math is unaffected (qty * price is correct either way) but anything that
    needs lot count (e.g. SPAN-style scenario margin) must verify the override
    exists.
    """
    return _LOT_SIZE_OVERRIDES.get(underlying.upper(), 1)


def has_known_lot_size(underlying: str) -> bool:
    return underlying.upper() in _LOT_SIZE_OVERRIDES
