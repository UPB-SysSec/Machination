from __future__ import annotations

import asyncio
import functools
import logging
from typing import Any, Awaitable, Callable, Coroutine, Generic, TypeVar, cast

from typing_extensions import ParamSpec

K = TypeVar("K")
T = TypeVar("T")
P = ParamSpec("P")


def run_async(func: Callable[P, Coroutine[Any, Any, T]]) -> Callable[P, T]:
    """Decorator that runs async functions in the default event loop."""

    @functools.wraps(func)
    def wrapper(*args: P.args, **kwargs: P.kwargs) -> T:
        coro = func(*args, **kwargs)
        return asyncio.run(coro)

    return wrapper


def async_lazy(func: Callable[P, Awaitable[T]]) -> property:
    """Converts an async function to a lazy property.

    The function is run at most once, when the property is accessed for the first time."""
    _val: T | None = None
    _event: asyncio.Event | None = None

    @functools.wraps(func)
    async def get_func(*args: P.args, **kwargs: P.kwargs) -> T:
        nonlocal _event, _val
        if _event is None:
            _event = asyncio.Event()
            _val = await func(*args, **kwargs)
            _event.set()
            return _val

        # Invariant: _val is always populated after the event fires
        await _event.wait()
        return cast("T", _val)

    return property(fget=get_func)


class AsyncRegistry(Generic[K, T]):
    """Async dict with support to wait for elements to become available."""

    def __init__(self) -> None:
        self._items: dict[K, T] = {}
        self._waiting_items: dict[K, asyncio.Event] = {}

    def register(self, key: K, value: T) -> None:
        """Register a new item and notify all waiting coroutines."""
        if key in self._items:
            msg = f"Key already registered: {key}"
            raise ValueError(msg)
        self._items[key] = value

        if key in self._waiting_items:
            self._waiting_items[key].set()
            del self._waiting_items[key]

    # BUG: calling remove may cause waiting _get to fail
    def remove(self, key: K) -> None:
        if key not in self._items:
            msg = f"Key not registered: {key}"
            raise ValueError(msg)
        del self._items[key]

    async def _get(self, key: K) -> T:
        res = self._items.get(key, None)
        if res is None:
            logging.debug("waiting for element to become available: %s", key)
            if key not in self._waiting_items:
                self._waiting_items[key] = asyncio.Event()
            await self._waiting_items[key].wait()
            res = self._items[key]
        return res

    async def get(self, key: K, timeout: float = 5) -> T:
        """Get an element from the registry, waiting if it is not available."""
        try:
            return await asyncio.wait_for(self._get(key), timeout=timeout)
        except TimeoutError as err:
            msg = f"Timed out waiting for element to become available: {key}"
            raise ValueError(msg) from err
