from __future__ import annotations

import asyncio
import logging
from typing import Iterable

import click
from playwright.async_api import BrowserContext, async_playwright

from machination.client.context import new_context
from machination.misc.async_tools import run_async
from machination.mitm.webrtc_interceptor import RTCInterceptor


# TODO: this is inefficient polling
async def wait_for_close(ctx: BrowserContext) -> None:
    while True:
        if not ctx.pages:
            return
        await asyncio.sleep(3)


@click.command()
@click.option("--url", "-u", "urls", metavar="URL", help="Open the given url as a tab.", multiple=True)
@click.option("--enable-audio/--mute-audio", default=True, help="Whether to enable audio output.")
@click.option(
    "--grant-permissions/--no-grant-permissions",
    default=True,
    help="Whether to grant all sites microphone and camera permissions.",
)
@click.option("--intercept-webrtc/--no-intercept-webrtc", default=True, help="Whether to intercept WebRTC connections.")
@run_async
async def interactive(
    *, enable_audio: bool, grant_permissions: bool, intercept_webrtc: bool, urls: Iterable[str]
) -> None:
    """Start an interactive browser with debug tools.

    By default, this enables all of machination's JavaScript injection.
    """
    logging.getLogger("root").setLevel(logging.INFO)

    ignored_args = []
    if enable_audio:
        ignored_args.append("--mute-audio")

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=False, ignore_default_args=ignored_args)
        ctx = await new_context(browser, name="interactive")

        if grant_permissions:
            await ctx.context.grant_permissions(["microphone", "camera"])

        if intercept_webrtc:
            ctx.on("webrtcpeerconnection", RTCInterceptor.intercept)

        if not urls:
            urls = ["chrome:newtab"]

        async def new_page_at(url: str) -> None:
            page = await ctx.context.new_page()
            await page.goto(url)

        asyncio.gather(*[new_page_at(url) for url in urls])

        # Wait until all tabs are closed
        await wait_for_close(ctx.context)
