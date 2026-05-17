from enum import StrEnum


class TransactionState(StrEnum):
    INGESTED = "INGESTED"
    RECONCILED = "RECONCILED"
    UNRECONCILED = "UNRECONCILED"
    RESOLVED_OVERRIDE = "RESOLVED_OVERRIDE"


class BreakFlag(StrEnum):
    PRICE_MISMATCH = "PRICE_MISMATCH"
    ORPHAN_TX = "ORPHAN_TX"
    STALE_VALUATION = "STALE_VALUATION"


class MatchPass(StrEnum):
    PASS_1_EXACT = "PASS_1_EXACT"
    PASS_2_TIME_PRICE_FUZZY = "PASS_2_TIME_PRICE_FUZZY"


class InstrumentType(StrEnum):
    EQ_CASH = "EQ_CASH"
    FUT = "FUT"
    OPT_CE = "OPT_CE"
    OPT_PE = "OPT_PE"


class Segment(StrEnum):
    NSE_CM = "NSE_CM"
    NSE_FO = "NSE_FO"
    BSE_CM = "BSE_CM"
    BSE_FO = "BSE_FO"
    MCX_COM = "MCX_COM"
