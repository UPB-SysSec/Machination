from __future__ import annotations

import logging

import click
from playwright.async_api import async_playwright

from machination.attacks.lingering import MediaLingering
from machination.misc.async_tools import run_async
from machination.systems.machination_conf import MachConferenceProvider

logger = logging.getLogger(__name__)


@click.command()
@click.option("--headless/--no-headless", help="Whether to hide the browser UI.")
@run_async
async def run(*, headless: bool) -> None:
    """Run tests and attacks with machination (placeholder)."""
    if headless:
        logger.info("Running in headless mode.")

    test_case = MediaLingering("leave")
    async with async_playwright() as p:
        c = await p.chromium.launch(headless=headless, channel="chromium")

        conf_provider = MachConferenceProvider("http://localhost:8080/")
        conf = await conf_provider.new_conference(c)
        result = await test_case.run(c, conf)  # type: ignore
        logger.info("Finished test run with result: %s", result)
