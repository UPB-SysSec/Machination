from __future__ import annotations

import contextlib
import contextvars
from typing import AsyncIterator

from aioice.ice import Candidate, Connection

_get_component_candidates = Connection.get_component_candidates

_fast_ice = contextvars.ContextVar("fast_ice", default=False)


async def _new_get_component_candidates(
    self: Connection, component: int, addresses: list[str], timeout: int = 5
) -> list[Candidate]:
    if _fast_ice.get():
        timeout = 0

    return await _get_component_candidates(self, component, addresses, timeout)


Connection.get_component_candidates = _new_get_component_candidates  # type: ignore[method-assign]


@contextlib.asynccontextmanager
async def fast_ice() -> AsyncIterator[None]:
    token = _fast_ice.set(True)
    try:
        yield None
    finally:
        _fast_ice.reset(token)
