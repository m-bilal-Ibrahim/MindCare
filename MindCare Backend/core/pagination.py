"""Shared DRF pagination: page-number, default 20 per page, at most 50."""

from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response


class StandardPagination(PageNumberPagination):
    page_size = 20
    page_size_query_param = "page_size"
    max_page_size = 50


PAGE_PARAMS = ("page", "page_size")


def list_response(view, request, rows, serialize, *, cache_namespace=None):
    """For lists that have always answered a plain array. With `page` or
    `page_size` in the query they answer the standard
    {count, next, previous, results} envelope; without, the whole array as
    before, so clients that don't page yet keep working.

    `serialize(rows)` returns the data for those rows. With
    `cache_namespace` (shared content only) the answer is cached."""

    def compute():
        if not any(p in request.query_params for p in PAGE_PARAMS):
            return serialize(rows)
        paginator = StandardPagination()
        page = paginator.paginate_queryset(rows, request, view=view)
        return paginator.get_paginated_response(serialize(page)).data

    if cache_namespace is None:
        return Response(compute())
    from core import caching

    key = request.build_absolute_uri()
    return Response(caching.cached(cache_namespace, key, compute))
