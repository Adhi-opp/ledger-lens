from datetime import date, datetime
from typing import Any
from zoneinfo import ZoneInfo

import pandas as pd


def parse_timestamp(value: Any, source_tz: str = "Asia/Kolkata") -> datetime:
    if value is None or value == "":
        raise ValueError("timestamp value is required")

    parsed = pd.Timestamp(value)
    if parsed.tzinfo is None:
        parsed = parsed.tz_localize(ZoneInfo(source_tz))
    return parsed.tz_convert("UTC").to_pydatetime()


def parse_date(value: Any) -> date:
    if value is None or value == "":
        raise ValueError("date value is required")
    return pd.Timestamp(value).date()
