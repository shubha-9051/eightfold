

from __future__ import annotations

from typing import Any


class MissingValueError(ValueError):
    """Raised when a required value is missing (or ``on_missing: error``)."""


def coerce_value(value: Any, type_name: str | None, path: str) -> Any:
    if value is None:
        return None
    if type_name in (None, "object", "any"):
        return value
    if type_name == "string":
        if isinstance(value, (dict, list)):
            raise TypeError(f"{path}: expected string, got {type(value).__name__}")
        return str(value)
    if type_name == "number":
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise TypeError(f"{path}: expected number, got {value!r}")
        return value
    if type_name == "boolean":
        if not isinstance(value, bool):
            raise TypeError(f"{path}: expected boolean, got {value!r}")
        return value
    if type_name in ("string[]", "array", "list"):
        if not isinstance(value, list):
            raise TypeError(f"{path}: expected array, got {type(value).__name__}")
        return value
    return value


def validate_output(out: dict, fields: list) -> None:
    for spec in fields:
        if not getattr(spec, "required", False):
            continue
        cur: Any = out
        for k in spec.path.split("."):
            if not isinstance(cur, dict) or k not in cur:
                raise MissingValueError(f"validation: required '{spec.path}' absent")
            cur = cur[k]
        if cur is None:
            raise MissingValueError(f"validation: required '{spec.path}' is null")
