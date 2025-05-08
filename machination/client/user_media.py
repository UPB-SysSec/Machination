from __future__ import annotations

import dataclasses
import uuid
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Literal
from urllib.parse import urlparse

from pyee.asyncio import AsyncIOEventEmitter

from machination.client.binding import Binding, BindingContext, BindingProvider

if TYPE_CHECKING:
    from playwright.async_api import BrowserContext


def to_origin(url: str) -> str:
    """Return the origin of the given url."""
    parsed = urlparse(url)
    if parsed.hostname is None:
        raise ValueError

    origin = parsed.scheme + "://" + parsed.hostname
    if parsed.port is not None:
        origin += ":" + str(parsed.port)
    return origin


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
    """Machination context for mocking media devices."""

    def __init__(self, ctx: BrowserContext) -> None:
        super().__init__(ctx=ctx)

        self._media_devices: dict[str, MediaDevices] = {}

    async def register(self) -> None:
        await super().register()
        await self._ctx.add_init_script(path="./machination-js/gum-shim.js")

    def get_media_devices(self, origin: str) -> MediaDevices:
        if origin not in self._media_devices:
            self._media_devices[origin] = MediaDevices()
        return self._media_devices[origin]

    @Binding
    async def _machination_gum_enumerate_devices(
        self,
        ctx: BindingContext,
    ) -> list[dict[str, Any]]:
        """Return a list of all devices the the mocked context should present."""
        origin = to_origin(ctx.frame.url)
        devices = self.get_media_devices(origin)

        return [dataclasses.asdict(device) for device in devices.all_devices]
