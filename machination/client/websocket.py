from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Awaitable, Callable

from pyee.asyncio import AsyncIOEventEmitter

from machination.client.binding import Binding, BindingContext, BindingProvider
from machination.misc.async_tools import AsyncRegistry

if TYPE_CHECKING:
    from playwright.async_api import BrowserContext, JSHandle, Page


ws_registry: AsyncRegistry[str, WebSocket] = AsyncRegistry()


# BUG: incoming messages / sent messages may be reordered by python asyncio timing
class WebSocket:
    """Representation of a WebSocket in a browser context, with methods to inject messages and optional hooks."""

    def __init__(self, page: Page, ws_handle: JSHandle):
        self._page = page
        self._ws_handle = ws_handle

        self.client_send_hook: Callable[[WebSocket, str], Awaitable[None]] | None = None
        self.server_send_hook: Callable[[WebSocket, str], Awaitable[None]] | None = None

        self.url: str | None = None

    @staticmethod
    async def new(page: Page, ws_handle: JSHandle) -> WebSocket:
        """Create a new WebSocket instance from a JSHandle of a WebSocket."""
        self = WebSocket(page=page, ws_handle=ws_handle)
        await self._populate_data()
        return self

    async def _populate_data(self) -> None:
        self.url = str(await self._ws_handle.evaluate("ws => ws.url"))

    async def on_client_send(self, data: str) -> None:
        """Called when the client attempts to send data on this WebSocket.

        Calls client_send_hook if present."""
        if self.client_send_hook is not None:
            await self.client_send_hook(self, data)
        else:
            await self.send_to_server(data)

    async def on_server_send(self, data: str) -> None:
        """Called when the this WebSocket received data from the server.

        Calls server_send_hook if present."""
        if self.server_send_hook is not None:
            await self.server_send_hook(self, data)
        else:
            await self.send_to_client(data)

    async def send_to_server(self, data: str) -> None:
        """Inject the given packet to the server this WebSocket is connected to."""
        await self._page.evaluate("([ws, data]) => ws.__machination_send_to_server(data)", [self._ws_handle, data])

    async def send_to_client(self, data: str) -> None:
        """Inject the given packet to the client of this WebSocket."""
        await self._page.evaluate("([ws, data]) => ws.__machination_send_to_client(data)", [self._ws_handle, data])

    async def close(self) -> None:
        """Close this WebSocket in the browser."""
        await self._page.evaluate("ws => ws.close()", self._ws_handle)

    async def dispose(self) -> None:
        """Dispose the handle of this WebSocket."""
        # TODO: unsafe
        await self._ws_handle.dispose()


class WebSocketContext(BindingProvider, AsyncIOEventEmitter):
    def __init__(self, ctx: BrowserContext) -> None:
        super().__init__(ctx=ctx)

    async def register(self) -> None:
        await super().register()
        await self._ctx.add_init_script(path="./machination-js/websocket-shim.js")

    @Binding
    async def _machination_ws_send(self, /, _ctx: BindingContext, ws_id: str, val: str) -> None:
        """Called when the client attempts to send a message on a WebSocket."""
        ws = await ws_registry.get(ws_id)
        await ws.on_client_send(val)

    @Binding
    async def _machination_ws_recv_from_server(self, _ctx: BindingContext, ws_id: str, val: str) -> None:
        """Called when the client receives a message on a WebSocket."""
        ws = await ws_registry.get(ws_id)
        await ws.on_server_send(val)

    @Binding.where(handle=True)
    async def _machination_ws_register(self, ctx: BindingContext, ws_handle: JSHandle) -> None:
        """Called when the client opens a new WebSocket connection."""
        ws = await WebSocket.new(ctx.page, ws_handle)

        logging.info("Registering new websocket to %s", ws.url)
        ws_id = await ws_handle.evaluate("ws => ws.__machination_id")
        ws_registry.register(ws_id, ws)

        self.emit("websocket", ws)

    @Binding
    async def _machination_ws_close(self, _ctx: BindingContext, ws_id: str) -> None:
        """Called when the "close" event fires on a WebSocket."""
        logging.info("Closing WebSocket: %s", ws_id)
        if ws_id is not None:
            try:
                ws = await ws_registry.get(ws_id)
                logging.info("Deregistering websocket to %s", ws.url)

                # TODO: When the event arrives at the listeners, the WebSocket handle may already be disposed.
                # self.emit("close", ws)
                ws_registry.remove(ws_id)
                # await ws.dispose()
            except TimeoutError:
                logging.warning("Unable to remove closed WebSocket from data structure.")
        else:
            logging.warning("Unable to deregister WebSocket: no __machination_id")
