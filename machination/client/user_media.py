from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal

from pyee.asyncio import AsyncIOEventEmitter

from machination.client.binding import Binding, BindingContext, BindingProvider

if TYPE_CHECKING:
    from playwright.async_api import BrowserContext


@dataclass
class MediaDeviceInfo:
    """Description of a media device as provided by getUserMedia()."""

    kind: Literal["videoinput", "audioinput", "audiooutput"]
    deviceId: str  # noqa: N815
    groupId: str  # noqa: N815
    label: str


class MediaDevices:
    def __init__(self) -> None:
        self.microphone = MediaDeviceInfo(
            kind="audioinput", deviceId=str(uuid.uuid4()), groupId=str(uuid.uuid4()), label="Internal Microphone"
        )
        self.camera = MediaDeviceInfo(
            kind="videoinput", deviceId=str(uuid.uuid4()), groupId=str(uuid.uuid4()), label="Internal Camera"
        )
        self.all_recording_devices = [self.microphone, self.camera]

        self.speakers = MediaDeviceInfo(
            kind="audiooutput", deviceId=str(uuid.uuid4()), groupId=str(uuid.uuid4()), label="Internal Speakers"
        )
        self.all_devices = [self.speakers, *self.all_recording_devices]


class MediaContext(BindingProvider, AsyncIOEventEmitter):
    def __init__(self, ctx: BrowserContext) -> None:
        super().__init__(ctx=ctx)

        self._devices = MediaDevices()

    async def register(self) -> None:
        await super().register()
        await self._ctx.add_init_script(path="./machination-js/gum-shim.js")

    @Binding
    async def _machination_gum_enumerate_devices(
        self,
        _ctx: BindingContext,
    ) -> list[MediaDeviceInfo]:
        self._frame = _ctx.frame
        return self._devices.all_devices
