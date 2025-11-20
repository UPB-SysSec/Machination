from __future__ import annotations

import asyncio
import contextlib
import logging
import os
import shutil
from pathlib import Path
from typing import TYPE_CHECKING, Iterable

import click
from playwright.async_api import BrowserContext, Page, async_playwright

from machination.client.context import new_context
from machination.media.receiver import TrackRegistry
from machination.misc.async_tools import run_async
from machination.mitm.streams import interactive_track_provider
from machination.mitm.webrtc_interceptor import RTCInterceptor

if TYPE_CHECKING:
    from machination.client.webrtc import RTCPeerConnection


logger = logging.getLogger(__name__)


async def wait_for_close(ctx: BrowserContext) -> None:
    """Wait for the given browser context to be closed."""
    ev = asyncio.Event()

    async def set_event(_: Page) -> None:
        ev.set()

    while ctx.pages:
        page = ctx.pages[0]
        page.once("close", set_event)
        await ev.wait()
        ev.clear()


class ShortcutsLevel:
    """Enumeration of the amount of shortcuts attempted by Machination."""

    NONE = 0
    AUTO_FILL = 1
    AUTO_JOIN = 2


@click.command()
@click.option("--url", "-u", "urls", metavar="URL", help="Open the given url as a tab.", multiple=True)
@click.option("--enable-audio/--mute-audio", default=True, help="Whether to enable audio output.")
@click.option(
    "--grant-permissions/--no-grant-permissions",
    default=True,
    help="Whether to grant all sites microphone and camera permissions.",
)
@click.option("--intercept-webrtc/--no-intercept-webrtc", default=True, help="Whether to intercept WebRTC connections.")
@click.option("--linger/--no-linger", default=False, help="Whether to enable lingering.")
@click.option(
    "--attempt-shortcuts",
    "-f",
    help="Attempt to apply shortcuts for interactive usage, such as autofilling user name fields.",
    count=True,
)
@click.option("--instance-name", help="Name to identify this instance in recorded files.", default=None)
@click.option("--record-dir", help="Directory to save track recordings to.", default=None)
@click.option(
    "--state-file",
    help="Use the given file to load and store cookies and local storage.",
)
@run_async
async def interactive(
    *,
    enable_audio: bool,
    grant_permissions: bool,
    intercept_webrtc: bool,
    urls: Iterable[str],
    linger: bool,
    attempt_shortcuts: int,
    instance_name: str | None,
    record_dir: str | None,
    state_file: str,
) -> None:
    """Start an interactive browser with debug tools.

    By default, this enables all of machination's JavaScript injection.
    """

    ignored_args = []
    if enable_audio:
        ignored_args.append("--mute-audio")

    instance_name = instance_name or "interactive"

    state_file_path: Path | None = Path(state_file).expanduser() if state_file else None

    async with async_playwright() as p:
        args = []
        env: dict[str, str | float | bool] = dict(os.environ)

        if "CHROME_LOG_FILE" not in env:
            # Log to the working directory instead of the data directory.
            env["CHROME_LOG_FILE"] = "chrome_debug.log"
        args += ["--enable-logging", "--vmodule=*/webrtc/*=2,*/libjingle/*=2,*=-2"]

        browser = await p.chromium.launch(
            headless=False,
            ignore_default_args=ignored_args,
            args=args,
            env=env,
            channel="chromium",
            executable_path=shutil.which("chromium"),
        )
        ctx = await new_context(
            browser,
            name=instance_name,
            storage_state=(str(state_file_path) if state_file_path and state_file_path.exists() else None),
        )

        if grant_permissions:
            await ctx.context.grant_permissions(["microphone", "camera"])

        track_registry = TrackRegistry(name="interactive")
        if intercept_webrtc:

            @ctx.listens_to("webrtcpeerconnection")
            async def _intercept_webrtc(pc: RTCPeerConnection) -> None:
                interceptor = await RTCInterceptor.intercept(pc, track_registry, instance_name)
                interceptor.record_dir = record_dir
                interceptor.honor_close = not linger

                interceptor.track_provider_to_server = interactive_track_provider
                interceptor.track_provider_to_client = interactive_track_provider

        if not urls:
            urls = ["chrome:newtab"]

        async def new_page_at(url: str) -> None:
            page = await ctx.context.new_page()
            await page.goto(url)
            if attempt_shortcuts:
                await run_shortcuts(page, attempt_shortcuts, instance_name)

        await asyncio.gather(*[new_page_at(url) for url in urls])

        # Wait until all tabs are closed
        with contextlib.suppress(asyncio.CancelledError):
            await wait_for_close(ctx.context)

        logger.info("Shutting down cleanly...")
        for recorder in track_registry.get_all_recorders("both"):
            await recorder.stop()

        # Save storage state into the file if requested.
        if state_file_path:
            await ctx.context.storage_state(path=str(state_file_path))


DEFAULT_USERNAME = "Alice"


async def run_shortcuts(page: Page, level: int, user_name: str | None) -> None:
    """Run heuristic shortcuts to join meetings on unknown conferencing systems."""
    if level >= ShortcutsLevel.AUTO_FILL:
        await page.get_by_role("textbox", name="name").fill(user_name or DEFAULT_USERNAME, timeout=10000)
    if level >= ShortcutsLevel.AUTO_JOIN:
        await page.get_by_role("button", name="join meeting").click(timeout=10000)
