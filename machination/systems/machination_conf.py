from __future__ import annotations

import asyncio
import logging
from typing import TYPE_CHECKING

from machination.client.context import MachinationClientContext, new_context
from machination.systems.abstract_system import (
    Conference,
    ConferenceProvider,
    ConferenceSession,
    ConferenceUser,
    element_screenshot,
)

if TYPE_CHECKING:
    from PIL.Image import Image
    from playwright.async_api import Browser


logging.getLogger().setLevel(logging.INFO)


class MachConferenceProvider(ConferenceProvider["MachConference"]):
    def __init__(self, instance_url: str):
        self.instance_url = instance_url

    async def new_conference(self) -> MachConference:
        return MachConference(self.instance_url)

    @property
    def name(self) -> str:
        return "machination_conf"


class MachConference(Conference["MachClient"]):
    """An active machination_conf meeting."""

    def __init__(self, instance_url: str) -> None:
        self.instance_url = instance_url

    async def new_session(self, browser: Browser, user_name: str, *, moderator: bool = False) -> MachClient:
        _ = moderator
        ctx = await new_context(browser, name=user_name)
        return MachClient(ctx, self, user_name)

    async def new_sessions(self, browser: Browser, user_names: list[str]) -> list[MachClient]:
        """Create multiple user sessions in the meeting with the given user names."""
        clients = [self.new_session(browser, user_name) for user_name in user_names]
        return await asyncio.gather(*clients)

    @property
    def meeting_id(self) -> str:
        raise NotImplementedError


class MachUser(ConferenceUser):
    """User in a machination_conf meeting."""

    def __init__(self, name: str) -> None:
        self._name = name

    @property
    def name(self) -> str:
        return self._name


class MachClient(ConferenceSession[MachUser]):
    """Session in a machination_conf meeting."""

    def __init__(self, ctx: MachinationClientContext, meeting: MachConference, user_name: str) -> None:
        super().__init__(user_name=user_name)
        self._mctx = ctx
        self._ctx = ctx.context
        self.meeting = meeting

    async def join(self) -> None:
        page = await self._ctx.new_page()
        self.page = page

        await self._ctx.grant_permissions(["microphone", "camera"])
        await self._intercept_mach_context(self._mctx)

        await page.goto(self.meeting.instance_url + "index.html")
        await page.get_by_role("textbox", name="name").fill(self.user_name)
        await page.get_by_role("button", name="join").click()

        # Wait until camera share is active
        await asyncio.sleep(2)

    @property
    def as_user(self) -> MachUser:
        return MachUser(self.user_name)

    async def mute(self) -> None:
        await self.page.get_by_role("button", name="Mute", exact=True).click()

    async def unmute(self) -> None:
        await self.page.get_by_role("button", name="Unmute", exact=True).click()

    @property
    async def audio_active(self) -> bool:
        return await self.page.get_by_role("button", name="Mute", exact=True).is_enabled()

    async def set_video(self, *, enabled: bool) -> None:
        # Not implemented in machination_conf
        raise NotImplementedError

    async def video_active(self) -> bool:
        # Not implemented in machination_conf
        return True

    async def leave(self, *, active: bool = True) -> None:
        if active:
            await self.page.get_by_role("button", name="leave").click()
        else:
            await self.page.close()

    @property
    async def current_users(self) -> list[MachUser]:
        user_locs = self.page.locator("conference-peer span")

        users = [MachUser(name) for name in await user_locs.all_text_contents()]
        return [self.as_user, *users]

    async def screenshot_video_other(self, user: MachUser) -> Image:
        user_locs = self.page.locator("conference-peer")
        user_locs = user_locs.filter(has=self.page.locator("span").filter(has_text=user.name))

        return await element_screenshot(user_locs.locator("video").first)

    @property
    async def is_moderator(self) -> bool:
        # Not implemented in machination_conf
        return True

    async def mute_other(self, user: MachUser) -> None:
        user_locs = self.page.locator("conference-peer")
        user_loc = user_locs.filter(has=self.page.locator("span").filter(has_text=user.name))

        await user_loc.get_by_role("button", name="mute").click()

    async def audio_active_other(self, user: MachUser) -> bool:
        user_locs = self.page.locator("conference-peer")
        user_loc = user_locs.filter(has=self.page.locator("span").filter(has_text=user.name))

        return await user_loc.get_by_role("button", name="mute").is_enabled()

    async def stop_video_other(self, user: MachUser) -> None:
        # Not implemented in machination_conf
        raise NotImplementedError

    async def promote_to_moderator(self, user: MachUser) -> None:
        # Not implemented in machination_conf
        pass

    async def kick_other(self, user: MachUser) -> None:
        user_locs = self.page.locator("conference-peer")
        user_loc = user_locs.filter(has=self.page.locator("span").filter(has_text=user.name))

        await user_loc.get_by_role("button", name="kick").click()
