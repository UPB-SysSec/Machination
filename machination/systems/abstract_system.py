from __future__ import annotations

import asyncio
from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, Any, Generic, Iterable, TypeVar

import PIL
from pyee.asyncio import AsyncIOEventEmitter

from machination.media.receiver import TrackRegistry
from machination.mitm.webrtc_interceptor import RTCInterceptor

if TYPE_CHECKING:
    from PIL.Image import Image
    from playwright.async_api import Browser, ElementHandle, Locator

    from machination.client.context import MachinationClientContext
    from machination.client.webrtc import RTCPeerConnection

ConferenceType = TypeVar("ConferenceType", bound="Conference[Any]")
UserType = TypeVar("UserType", bound="ConferenceUser")
SessionType = TypeVar("SessionType", bound="ConferenceSession[Any]")


async def element_screenshot(element: Locator | ElementHandle) -> Image:
    """Record a screenshot of an element as a PIL image."""
    return PIL.Image.open(await element.screenshot())


class UnsupportedFeatureError(Exception):
    """Exception class for when a conferencing system does not support the requested feature."""


class ConferenceProvider(Generic[ConferenceType], ABC):
    """Provider for new conferences."""

    @abstractmethod
    async def new_conference(self, browser: Browser) -> ConferenceType:
        """Return a newly started conference."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Return the name of this conferencing system."""


class Conference(ABC, Generic[SessionType]):
    """Conference on a conferencing server."""

    @abstractmethod
    async def new_session(self, browser: Browser, user_name: str, *, moderator: bool = False) -> SessionType:
        """Start a new session in the given browser."""

    async def new_sessions(self, browser: Browser, user_names: Iterable[str]) -> list[SessionType]:
        """Create multiple user sessions in the meeting with the given user names."""
        clients = [self.new_session(browser, user_name) for user_name in user_names]
        return await asyncio.gather(*clients)

    @property
    @abstractmethod
    def moderator_session(self) -> SessionType | None:
        """The moderator session that hosts this session."""


class ConferenceUser:
    @property
    @abstractmethod
    def name(self) -> str:
        """A human-readable name of the user."""


class ConferenceSession(ABC, Generic[UserType], AsyncIOEventEmitter):
    """Session within a conference.

    There may be multiple conferencing sessions within a conference."""

    def __init__(self, user_name: str) -> None:
        super().__init__()

        self.user_name = user_name

        self.track_registry = TrackRegistry(user_name)

    async def _intercept_mach_context(self, mctx: MachinationClientContext) -> None:
        """Start intercepting all WebRTC connections on the given context."""

        @mctx.listens_to("webrtcpeerconnection")
        async def intercept_webrtc(pc: RTCPeerConnection) -> None:
            interceptor = await RTCInterceptor.intercept(pc, self.track_registry, mctx.name)
            self.emit("rtcinterceptor", interceptor)

    @abstractmethod
    async def join(self) -> None:
        """Join the given meeting and enable both the microphone and the camera."""

    @property
    @abstractmethod
    def as_user(self) -> UserType:
        """Return the user of this session as the associated user type."""

    @abstractmethod
    async def mute(self) -> None:
        """Mute or disable the outgoing audio stream."""

    @abstractmethod
    async def unmute(self) -> None:
        """Unmute or enable the outgoing audio stream."""

    @property
    @abstractmethod
    async def audio_active(self) -> bool:
        """Returns whether the outgoing audio stream is currently active according to the user interface."""

    @abstractmethod
    async def set_video(self, *, enabled: bool) -> None:
        """Toggle the outgoing video stream."""

    @property
    @abstractmethod
    async def video_active(self) -> bool:
        """Returns whether the outgoing video stream is currently active according to the user interface."""

    @abstractmethod
    async def leave(self, *, active: bool = True) -> None:
        """Leave the meeting."""

    @property
    @abstractmethod
    async def current_users(self) -> list[UserType]:
        """Return the list of users currently in the meeting."""

    @abstractmethod
    async def screenshot_video_other(self, user: UserType) -> Image:
        """Return a frame of another user's video as an image."""

    @property
    @abstractmethod
    async def is_moderator(self) -> bool:
        """Return whether this session is a moderator."""

    @abstractmethod
    async def mute_other(self, user: UserType) -> None:
        """Mute another user in the meeting. (moderator action)"""

    @abstractmethod
    async def audio_active_other(self, user: UserType) -> bool:
        """Returns whether another user's outgoing audio stream is currently active according to the user interface."""

    @abstractmethod
    async def stop_video_other(self, user: UserType) -> None:
        """Stop the video stream of another user in the meeting. (moderator action)"""

    @abstractmethod
    async def promote_to_moderator(self, user: UserType) -> None:
        """Promote another user to a moderator.

        Raises an appropriate exception if this is not a supported action."""

    @abstractmethod
    async def kick_other(self, user: UserType) -> None:
        """Kick another user in the meeting. (moderator action)"""
