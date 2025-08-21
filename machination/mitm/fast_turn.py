from __future__ import annotations

import contextlib
import contextvars
from typing import AsyncIterator

from aioice.ice import StunProtocol

_StunProtocol_close = StunProtocol.close

_fast_stun_close = contextvars.ContextVar("fast_stun_close", default=False)


async def _close(self: StunProtocol) -> None:
    if _fast_stun_close.get():
        self.transport.close()
    else:
        await _StunProtocol_close(self)


StunProtocol.close = _close  # type: ignore[method-assign]


@contextlib.asynccontextmanager
async def fast_turn() -> AsyncIterator[None]:
    token = _fast_stun_close.set(True)
    try:
        yield None
    finally:
        _fast_stun_close.reset(token)
