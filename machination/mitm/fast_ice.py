from __future__ import annotations

import contextlib
import contextvars
from typing import AsyncIterator, cast

from aioice.ice import Candidate, Connection

_get_component_candidates = Connection.get_component_candidates

_fast_ice_timeout = contextvars.ContextVar[float | None]("fast_ice_timeout", default=None)


async def _new_get_component_candidates(
    self: Connection, component: int, addresses: list[str], timeout: float = 5
) -> list[Candidate]:
    fast_timeout = _fast_ice_timeout.get()
    if fast_timeout is not None:
        timeout = fast_timeout

    # Incorrect type hint in aioice: This also accepts a float.
    return await _get_component_candidates(self, component, addresses, cast("int", timeout))


Connection.get_component_candidates = _new_get_component_candidates  # type: ignore[method-assign]


@contextlib.asynccontextmanager
async def fast_ice(timeout: float = 0) -> AsyncIterator[None]:
    token = _fast_ice_timeout.set(timeout)
    try:
        yield None
    finally:
        _fast_ice_timeout.reset(token)
