"""Shared pagination helpers for list endpoints."""

import math
from typing import Callable, TypeVar

from fastapi import Response

from app.schemas import PaginatedResponse

ModelT = TypeVar("ModelT")
SchemaT = TypeVar("SchemaT")


def resolve_page_and_limit(
    page: int | None,
    limit: int,
    offset: int | None,
) -> tuple[int, int]:
    """Compute 1-based page number and clamped limit from query parameters."""
    actual_limit = limit or 10
    if offset is not None and page is None:
        actual_page = (offset // actual_limit) + 1
    else:
        actual_page = page or 1
    return actual_page, actual_limit


def build_paginated_response(
    response: Response,
    items: list[ModelT],
    total: int,
    page: int,
    limit: int,
    serializer: Callable[[ModelT], SchemaT],
) -> PaginatedResponse[SchemaT]:
    """Build a PaginatedResponse and attach X-Total-Count header."""
    total_pages = math.ceil(total / limit) if total > 0 else 1
    response.headers["X-Total-Count"] = str(total)
    return PaginatedResponse[SchemaT](
        items=[serializer(item) for item in items],
        total=total,
        page=page,
        page_size=limit,
        total_pages=total_pages,
        limit=limit,
        offset=(page - 1) * limit,
    )
