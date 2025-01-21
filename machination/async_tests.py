from __future__ import annotations

import asyncio
import functools
from typing import Any, Callable, Coroutine, ParamSpec, TypeVar

P = ParamSpec("P")
T = TypeVar("T")
V = TypeVar("V")


def run_async(async_func: Callable[P, Coroutine[Any, Any, T]]) -> Callable[P, T]:
    """Decorator to run async functions as regular test functions."""

    @functools.wraps(async_func)
    def run_in_loop(*args: P.args, **kwargs: P.kwargs) -> T:
        return asyncio.run(async_func(*args, **kwargs))

    return run_in_loop
