"""Shared pagination helpers for collection endpoints.

Clients ask for a page with ``page`` and ``page_size``. An endpoint that
gets neither parameter returns the full list, so lookups keep working.
Every paginated endpoint also sets the ``X-Total-Count`` header to the
number of matching rows.
"""

from dataclasses import dataclass
from typing import Annotated, Any

from fastapi import Depends, Query, Response
from sqlalchemy import Select, func, select
from sqlalchemy.ext.asyncio import AsyncSession

TOTAL_COUNT_HEADER = "X-Total-Count"
DEFAULT_PAGE_SIZE = 20
MAX_PAGE_SIZE = 100


@dataclass(frozen=True)
class PageParams:
    page: int
    page_size: int

    @property
    def limit(self) -> int:
        return self.page_size

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.page_size


def page_params(
    page: Annotated[int | None, Query(ge=1)] = None,
    page_size: Annotated[int | None, Query(ge=1, le=MAX_PAGE_SIZE)] = None,
) -> PageParams | None:
    """Read ``page`` and ``page_size``. None means "return the full list"."""

    if page is None and page_size is None:
        return None
    return PageParams(
        page=page or 1,
        page_size=page_size or DEFAULT_PAGE_SIZE,
    )


Page = Annotated[PageParams | None, Depends(page_params)]


async def fetch_page(
    db: AsyncSession,
    statement: Select[Any],
    page: PageParams | None,
) -> tuple[list[Any], int]:
    """Run a select and return (rows, total matching rows).

    The rows are limited to the requested page. The total counts every
    row that matches the same filters.
    """

    count_statement = select(func.count()).select_from(
        statement.order_by(None).subquery()
    )
    total = int(await db.scalar(count_statement) or 0)

    if page is not None:
        statement = statement.limit(page.limit).offset(page.offset)

    result = await db.execute(statement)
    return list(result.scalars().unique()), total


def set_total_header(response: Response, total: int) -> None:
    """Tell the client how many rows match, across all pages."""

    response.headers[TOTAL_COUNT_HEADER] = str(total)
