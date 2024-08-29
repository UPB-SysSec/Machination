from __future__ import annotations

import asyncio
import logging
import sys
from typing import TYPE_CHECKING

from playwright.async_api import Browser, async_playwright

from machination.client.context import MachinationClientContext, new_context
from machination.mitm.webrtc_interceptor import RTCInterceptor
from machination.systems.abstract_system import Conference, ConferenceSession

if TYPE_CHECKING:
    from machination.client.webrtc import RTCPeerConnection
    from machination.client.websocket import WebSocket

logging.getLogger().setLevel(logging.INFO)


class BBBConference(Conference):
    """An active BigBlueButton meeting."""

    def __init__(self, url: str) -> None:
        self.url = url

    async def new_session(self, browser: Browser, user_name: str) -> BBBClient:
        """Create a new user session in the meeting with the given user name."""
        client = BBBClient(await new_context(browser, user_name), self, user_name)

        await client.join()
        return client

    async def new_sessions(self, browser: Browser, user_names: list[str]) -> list[BBBClient]:
        """Create multiple user sessions in the meeting with the given user names."""
        clients = [self.new_session(browser, user_name) for user_name in user_names]
        return await asyncio.gather(*clients)


class BBBClient(ConferenceSession):
    def __init__(self, ctx: MachinationClientContext, meeting: BBBConference, user_name: str = "Nico") -> None:
        super().__init__(user_name=user_name)
        self._mctx = ctx
        self._ctx = ctx.context
        self.meeting = meeting

        self._websockets: list[WebSocket] = []

    async def join(self) -> None:
        """Join the given meeting and enable both the microphone and the camera."""

        page = await self._ctx.new_page()
        self.page = page

        await self._ctx.grant_permissions(["microphone", "camera"])
        self._mctx.on("websocket", self._on_websocket)
        self._mctx.on("webrtcpeerconnection", self._on_webrtc_pc)

        # Join the meeting room via Greenlight
        await page.goto(self.meeting.url)
        await page.get_by_role("textbox", name="name").fill(self.user_name)
        recording_checkbox = page.get_by_role("checkbox", name="may be recorded")
        if await recording_checkbox.is_visible():
            await recording_checkbox.check()
        await page.get_by_role("button", name="join").click()

        # Enable microphone
        await page.get_by_role("button", name="microphone").click()
        await page.get_by_role("button", name="join audio").click()

        # Enable camera
        await page.get_by_role("button", name="share webcam").click()
        camera = None
        if camera is not None:
            await page.get_by_role("combobox", name="camera").select_option(label=camera)
        await (
            page.get_by_role("group", name="virtual background settings")
            .locator(page.get_by_role("button", name="none"))
            .click()
        )
        # Wait for the effect to be applied.
        await asyncio.sleep(2)
        await page.get_by_role("button", name="start sharing").click()

    async def _on_websocket(self, ws: WebSocket) -> None:
        ws.client_send_hook = self.on_client_send
        ws.server_send_hook = self.on_server_send

    async def _on_webrtc_pc(self, pc: RTCPeerConnection) -> None:
        pci = await RTCInterceptor.new(pc)
        await pci.start_connection()

    async def on_server_send(self, ws: WebSocket, data: str) -> None:
        await ws.send_to_client(data)

    async def on_client_send(self, ws: WebSocket, data: str) -> None:
        await ws.send_to_server(data)


async def main() -> None:
    room_url = sys.argv[1]

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=False, ignore_default_args=["--mute-audio"])

        m = BBBConference(room_url)
        (c1,) = await m.new_sessions(browser, ["Alice"])

        await asyncio.sleep(300)
        await browser.close()


if __name__ == "__main__":
    asyncio.run(main())
