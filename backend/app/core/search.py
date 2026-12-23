"""Shared helpers for text search filters."""

from typing import Any

from sqlalchemy import func, or_
from sqlalchemy.sql.elements import ColumnElement


def like_pattern(search: str) -> str:
    """Turn search text into a case-insensitive "contains" pattern."""

    return f"%{search.strip().lower()}%"


def matches_any(pattern: str, *columns: Any) -> ColumnElement[bool]:
    """Match when any one of the columns contains the pattern."""

    return or_(*(func.lower(column).like(pattern) for column in columns))
