import pytest
from django.core.cache import cache


@pytest.fixture(autouse=True)
def _clear_cache():
    """Cached lists and throttle counters must not leak between tests: the
    database is rolled back, the in-memory cache isn't."""
    cache.clear()
    yield
