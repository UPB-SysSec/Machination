from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from machination.client.binding import Binding, BindingContext
from machination.client.user_media import MediaContext
from machination.client.webrtc import WebRTCContext

if TYPE_CHECKING:
    from playwright.async_api import Browser, BrowserContext


class MachinationClientContext(WebRTCContext, MediaContext):
    """Extended context bound to a playwright browser context.

    This gives access to functionality provided by the machination hooks.
    """

    def __init__(self, context: BrowserContext, name: str):
        super().__init__(context)
        self.context = context
        self.name = name
        self.js_logger = logging.getLogger(__name__).getChild("jshooks")

    async def register(self) -> None:
        """Install the functionality of this context in its containing context."""
        await super().register()

    @staticmethod
    async def register_on(context: BrowserContext, name: str) -> MachinationClientContext:
        """Create and install a new context on the given browser context."""
        self = MachinationClientContext(context, name)
        await self.register()
        return self

    @Binding
    async def _machination_log(self, _ctx: BindingContext, *args: str) -> None:
        """Log a message from JavaScript."""
        self.js_logger.info("; ".join([str(arg) for arg in args]))


async def new_context(
    browser: Browser,
    name: str,
    *,
    debug: bool = True,
    no_viewport: bool = False,
    ignore_https_errors: bool = False,
    storage_state: str | None = None,
) -> MachinationClientContext:
    """Create a new context with all machination hooks.

    In debug mode, this additionally opens a webrtc-internals tab, and disables the fixed viewport size."""
    ctx = await browser.new_context(
        ignore_https_errors=ignore_https_errors,
        no_viewport=no_viewport or debug,
        storage_state=storage_state,
    )
    mcc = await MachinationClientContext.register_on(ctx, name)

    if debug:
        debug_webrtc_page = await ctx.new_page()
        await debug_webrtc_page.goto("chrome://webrtc-internals")

    return mcc
