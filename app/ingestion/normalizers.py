from collections.abc import Mapping
from typing import Any


def get_required(row: Mapping[str, Any], *names: str) -> Any:
    for name in names:
        if name in row and row[name] not in (None, ""):
            return row[name]
    joined = ", ".join(names)
    raise ValueError(f"missing required field; expected one of: {joined}")


def get_optional(row: Mapping[str, Any], *names: str, default: Any = None) -> Any:
    for name in names:
        if name in row and row[name] not in (None, ""):
            return row[name]
    return default


def cleaned_mapping(row: Mapping[str, Any]) -> dict[str, Any]:
    return {str(key).strip(): value for key, value in row.items()}
