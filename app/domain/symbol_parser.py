from __future__ import annotations

import re
from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from app.domain.enums import InstrumentType, Segment
from app.domain.instrument import Instrument, lot_size_for


_MONTHS = {
    "JAN": 1, "FEB": 2, "MAR": 3, "APR": 4, "MAY": 5, "JUN": 6,
    "JUL": 7, "AUG": 8, "SEP": 9, "OCT": 10, "NOV": 11, "DEC": 12,
}

# Zerodha encodes weekly-expiry month as a single character:
# digits 1-9 for Jan-Sep, letters O/N/D for Oct/Nov/Dec.
_WEEKLY_MONTH = {
    "1": 1, "2": 2, "3": 3, "4": 4, "5": 5, "6": 6,
    "7": 7, "8": 8, "9": 9, "O": 10, "N": 11, "D": 12,
}

# Monthly Zerodha derivative format:
#   <UNDERLYING><YY><MMM><STRIKE><CE|PE>  for options  e.g. NIFTY26MAR23200PE
#   <UNDERLYING><YY><MMM>FUT              for futures  e.g. CRUDEOILM26APRFUT
_OPTION_MONTHLY_RE = re.compile(
    r"^(?P<underlying>[A-Z][A-Z0-9]*?)"
    r"(?P<yy>\d{2})"
    r"(?P<mmm>JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|OCT|NOV|DEC)"
    r"(?P<strike>\d+(?:\.\d+)?)"
    r"(?P<right>CE|PE)$"
)
# Weekly format:
#   <UNDERLYING><YY><M><DD><STRIKE><CE|PE>  e.g. NIFTY2640722600PE  (Apr 07 2026)
_OPTION_WEEKLY_RE = re.compile(
    r"^(?P<underlying>[A-Z][A-Z0-9]*?)"
    r"(?P<yy>\d{2})"
    r"(?P<m>[1-9OND])"
    r"(?P<dd>\d{2})"
    r"(?P<strike>\d+(?:\.\d+)?)"
    r"(?P<right>CE|PE)$"
)
_FUTURE_RE = re.compile(
    r"^(?P<underlying>[A-Z][A-Z0-9]*?)"
    r"(?P<yy>\d{2})"
    r"(?P<mmm>JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|OCT|NOV|DEC)"
    r"FUT$"
)


class SymbolParseError(ValueError):
    pass


def _segment_from_zerodha(exchange: str, segment: str) -> Segment:
    key = (exchange.upper().strip(), segment.upper().strip())
    mapping = {
        ("NSE", "EQ"): Segment.NSE_CM,
        ("BSE", "EQ"): Segment.BSE_CM,
        ("NSE", "FO"): Segment.NSE_FO,
        ("BSE", "FO"): Segment.BSE_FO,
        ("MCX", "COM"): Segment.MCX_COM,
    }
    if key not in mapping:
        raise SymbolParseError(f"unsupported exchange/segment combination: {key}")
    return mapping[key]


def parse_zerodha_symbol(
    symbol: str,
    exchange: str,
    segment: str,
    expiry_date_str: Optional[str] = None,
) -> Instrument:
    """Parse a Zerodha tradingsymbol into a structured Instrument.

    The ``expiry_date`` column from the tradebook is authoritative when present
    (Zerodha encodes weeklies inconsistently across years; the column is not
    ambiguous). The symbol is still parsed to recover strike and CE/PE.
    """
    raw = symbol.strip().upper()
    seg = _segment_from_zerodha(exchange, segment)

    expiry: Optional[date] = None
    if expiry_date_str:
        try:
            expiry = datetime.strptime(expiry_date_str.strip(), "%Y-%m-%d").date()
        except ValueError as exc:
            raise SymbolParseError(
                f"invalid expiry_date '{expiry_date_str}' for symbol {raw}"
            ) from exc

    # Equity cash path
    if seg in {Segment.NSE_CM, Segment.BSE_CM}:
        return Instrument(
            underlying=raw,
            instrument_type=InstrumentType.EQ_CASH,
            segment=seg,
            lot_size=1,
            expiry=None,
            strike=None,
            raw_symbol=raw,
        )

    # Option path — try monthly format first (3-letter month is unambiguous),
    # then weekly (1-char month).
    m = _OPTION_MONTHLY_RE.match(raw)
    if m:
        underlying = m.group("underlying")
        right = m.group("right")
        strike = Decimal(m.group("strike"))
        if expiry is None:
            expiry = _fallback_expiry_from_symbol_monthly(m.group("yy"), m.group("mmm"))
        return Instrument(
            underlying=underlying,
            instrument_type=InstrumentType.OPT_CE if right == "CE" else InstrumentType.OPT_PE,
            segment=seg,
            lot_size=lot_size_for(underlying),
            expiry=expiry,
            strike=strike,
            raw_symbol=raw,
        )
    m = _OPTION_WEEKLY_RE.match(raw)
    if m:
        underlying = m.group("underlying")
        right = m.group("right")
        strike = Decimal(m.group("strike"))
        if expiry is None:
            expiry = _fallback_expiry_from_symbol_weekly(
                m.group("yy"), m.group("m"), m.group("dd")
            )
        return Instrument(
            underlying=underlying,
            instrument_type=InstrumentType.OPT_CE if right == "CE" else InstrumentType.OPT_PE,
            segment=seg,
            lot_size=lot_size_for(underlying),
            expiry=expiry,
            strike=strike,
            raw_symbol=raw,
        )

    # Futures path
    if m := _FUTURE_RE.match(raw):
        underlying = m.group("underlying")
        if expiry is None:
            expiry = _fallback_expiry_from_symbol_monthly(m.group("yy"), m.group("mmm"))
        return Instrument(
            underlying=underlying,
            instrument_type=InstrumentType.FUT,
            segment=seg,
            lot_size=lot_size_for(underlying),
            expiry=expiry,
            strike=None,
            raw_symbol=raw,
        )

    raise SymbolParseError(
        f"could not parse derivative symbol '{raw}' (segment={seg}). "
        "Expected <UNDERLYING><YY><MMM><STRIKE><CE|PE> or <UNDERLYING><YY><MMM>FUT."
    )


def _fallback_expiry_from_symbol_monthly(yy: str, mmm: str) -> date:
    """Last-resort expiry derivation when the tradebook column is absent.

    Returns the *first day* of the encoded month, which is deliberately wrong
    (real expiries are last-Thursday/specific contract days). The caller should
    prefer the explicit expiry_date column. This exists only so the parser
    never returns None for a derivative.
    """
    year = 2000 + int(yy)
    return date(year, _MONTHS[mmm.upper()], 1)


def _fallback_expiry_from_symbol_weekly(yy: str, m: str, dd: str) -> date:
    year = 2000 + int(yy)
    return date(year, _WEEKLY_MONTH[m.upper()], int(dd))
