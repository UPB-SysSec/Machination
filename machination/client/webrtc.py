from __future__ import annotations

import asyncio
import dataclasses
import logging
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Awaitable, Callable, TypeVar

import playwright.async_api as playwright
from aioice.candidate import Candidate
from aiortc import RTCSessionDescription
from aiortc.rtcconfiguration import RTCConfiguration, RTCIceServer
from aiortc.rtcicetransport import (
    RTCIceCandidate,
    candidate_from_aioice,
    candidate_to_aioice,
)
from pyee.asyncio import AsyncIOEventEmitter

from machination.client.binding import Binding, BindingContext, BindingProvider
from machination.misc.async_tools import AsyncRegistry

if TYPE_CHECKING:
    from playwright.async_api import BrowserContext, JSHandle, Page

pc_registry: AsyncRegistry[str, RTCPeerConnection] = AsyncRegistry()


logger = logging.getLogger(__name__)

K = TypeVar("K")
V = TypeVar("V")


def maybe_none(val: dict[K, V] | None) -> dict[K, V]:
    """Return the given dict or an empty dict if the given value is None."""
    if val is None:
        return {}
    return val


@dataclass
class RTCBrowserConfiguration:
    iceServers: list[RTCIceServer] = dataclasses.field(default_factory=list)  # noqa: N815
    iceCandidatePoolSize: int = 0  # noqa: N815
    iceTransportPolicy: str | None = None  # noqa: N815
    bundlePolicy: str = "balanced"  # noqa: N815
    certificates: list[Any] = dataclasses.field(default_factory=list)
    peerIdentity: Any | None = None  # noqa: N815
    rtcpMuxPolicy: str = "require"  # noqa: N815
    # 'sdpSemantics': str = 'unified-plan' non-standard

    @staticmethod
    def from_dict(data: dict[str, Any] | None) -> RTCBrowserConfiguration:
        if data is None:
            return RTCBrowserConfiguration(iceServers=[])
        data_copy = dict(data)
        if data_copy.get("iceServers") is not None:
            data_copy["iceServers"] = [RTCIceServer(**iceServer) for iceServer in data_copy["iceServers"]]

        allowed_keys = {field.name for field in dataclasses.fields(RTCBrowserConfiguration)}
        for key in list(data_copy.keys()):
            if key not in allowed_keys:
                logger.debug("Dropping unsupported RTCPeerConnection option: %s", key)
                data_copy.pop(key, None)
        return RTCBrowserConfiguration(**data_copy)

    def to_aiortc_configuration(self) -> RTCConfiguration:
        return RTCConfiguration(iceServers=self.iceServers)


@dataclass
class RTCBrowserIceCandidate:
    candidate: str
    sdpMid: str | None  # noqa: N815
    sdpMLineIndex: int | None  # noqa: N815
    usernameFragment: str | None  # noqa: N815
    url: str | None = None

    def to_ice_candidate(self) -> RTCIceCandidate:
        """Convert an ICE candidate from an SDP dict to aiortc's representation."""
        candidate_str = self.candidate.removeprefix("candidate:")
        candidate = candidate_from_aioice(Candidate.from_sdp(candidate_str))
        candidate.sdpMid = self.sdpMid
        candidate.sdpMLineIndex = self.sdpMLineIndex

        return candidate

    @staticmethod
    def from_ice_candidate(candidate: RTCIceCandidate, url: str | None = None) -> RTCBrowserIceCandidate:
        """Convert an ICE candidate from aiortc's representation to an SDP dict."""
        return RTCBrowserIceCandidate(
            candidate="candidate:" + candidate_to_aioice(candidate).to_sdp(),
            sdpMid=candidate.sdpMid,
            sdpMLineIndex=candidate.sdpMLineIndex,
            usernameFragment=None,
            url=url,
        )

    @staticmethod
    def from_ice_candidate_maybe(
        candidate: RTCIceCandidate | None, url: str | None = None
    ) -> RTCBrowserIceCandidate | None:
        """Convert an ICE candidate from aiortc's representation to an SDP dict."""
        if candidate is None:
            return None
        return RTCBrowserIceCandidate.from_ice_candidate(candidate, url)


@dataclass
class RTCBrowserTrack:
    id: str
    kind: str


@dataclass
class RTCOfferOptions:
    """Dictionary of options that may be passed to createOffer."""

    iceRestart: bool = False  # noqa: N815

    offerToReceiveAudio: int = -1  # noqa: N815
    offerToReceiveVideo: int = -1  # noqa: N815

    offerAudio: bool = False  # noqa: N815
    offerVideo: bool = False  # noqa: N815
    voiceActivityDetection: bool = True  # noqa: N815


@dataclass
class RTCAnswerOptions:
    """Dictionary of options that may be passed to createAnswer."""

    voiceActivityDetection: bool = True  # noqa: N815


@dataclass
class RTCDataChannelOptions:
    ordered: bool = True
    maxPacketLifeTime: int | None = None  # noqa: N815
    maxRetransmits: int | None = None  # noqa: N815
    protocol: str = ""
    negotiated: bool = False
    id: int | None = None


class RTCPeerConnection:
    """Representation of a WebRTC connection in a browser context, with optional hooks."""

    def __init__(
        self,
        page: Page,
        pc_handle: JSHandle,
        configuration: RTCBrowserConfiguration | None,
    ):
        self._page = page
        self._pc_handle = pc_handle
        if configuration is None:
            logger.warning("Configuration of RTCPeerConnection is empty, this may be unintended.")
        self.configuration: RTCBrowserConfiguration = configuration or RTCBrowserConfiguration(iceServers=[])

        self.ice_candidate_hook_browser: (
            Callable[[RTCPeerConnection, RTCIceCandidate | None, str | None], Awaitable[None]] | None
        ) = None
        self.ice_candidate_hook_server: (
            Callable[[RTCPeerConnection, RTCIceCandidate | None], Awaitable[None]] | None
        ) = None

        self.client_track_hook: Callable[[RTCBrowserTrack], None] | None = None

        self.offer_hook: (
            Callable[[RTCPeerConnection, RTCOfferOptions | None], Awaitable[RTCSessionDescription]] | None
        ) = None
        self.answer_hook: Callable[[RTCPeerConnection], Awaitable[RTCSessionDescription]] | None = None

        self.local_description_hook: (
            Callable[
                [RTCPeerConnection, RTCSessionDescription | None],
                Awaitable[RTCSessionDescription],
            ]
            | None
        ) = None
        self.remote_description_hook: Callable[[RTCPeerConnection, RTCSessionDescription], Awaitable[None]] | None = (
            None
        )

        self.data_channel_hook: Callable[[str, RTCDataChannelOptions], Awaitable[None]] | None = None

        self._mach_id: str | None = None

        self._ready_flag = asyncio.Event()

    @staticmethod
    async def new(page: Page, pc_handle: JSHandle, configuration: Any) -> RTCPeerConnection:
        """Create a new RTCPeerConnection for the given JSHandle.

        The JSHandle must point to a RTCPeerConnection object that has already been patched by machination. Additionally, this method must be called at most once for each handle."""
        self = RTCPeerConnection(page=page, pc_handle=pc_handle, configuration=configuration)
        await self._populate_data()
        return self

    def set_ready(self) -> None:
        self._ready_flag.set()

    async def on_create_offer(self, options: RTCOfferOptions | None) -> RTCSessionDescription:
        """Called when the client attempts to generate a WebRTC offer."""
        await self._ready_flag.wait()
        if self.offer_hook is not None:
            return await self.offer_hook(self, options)
        return await self.create_browser_offer(options)

    async def on_create_answer(self) -> RTCSessionDescription:
        """Called when the client attempts to generate a WebRTC answer."""
        await self._ready_flag.wait()
        if self.answer_hook is not None:
            return await self.answer_hook(self)
        return await self.create_browser_answer()

    async def on_set_local_description(self, sdp: RTCSessionDescription | None) -> RTCSessionDescription:
        """Called when the client attempts to call setLocalDescription."""
        await self._ready_flag.wait()
        if self.local_description_hook is not None:
            return await self.local_description_hook(self, sdp)

        if sdp is not None:
            await self.set_local_description(sdp)
        else:
            await self.set_implicit_local_description()
            sdp = await self.get_local_description()
        return sdp

    async def on_set_remote_description(self, sdp: RTCSessionDescription) -> None:
        """Called when the client attempts to call setRemoteDescription."""
        await self._ready_flag.wait()
        if self.remote_description_hook is not None:
            await self.remote_description_hook(self, sdp)
        else:
            await self.set_client_remote_description(sdp)
            await self.set_remote_description(sdp)

    async def create_browser_offer(self, options: RTCOfferOptions | None = None) -> RTCSessionDescription:
        """Get an SDP offer from the browser."""
        options_dict = {}
        if options is not None:
            options_dict = dataclasses.asdict(options)

        offer_json = await self._pc_handle.evaluate(
            "(pc, options) => pc.__machination_create_browser_offer(options)", options_dict
        )
        return RTCSessionDescription(**offer_json)

    async def create_browser_answer(self) -> RTCSessionDescription:
        """Get an SDP answer from the browser."""
        answer_json = await self._pc_handle.evaluate("pc => pc.__machination_create_browser_answer(undefined)")
        return RTCSessionDescription(**answer_json)

    async def set_local_description(self, sdp: RTCSessionDescription) -> None:
        """Set the local description in the browser."""
        logger.info("Setting local description: %s", self._mach_id)
        await self._pc_handle.evaluate(
            "(pc, sdp) => pc.__machination_set_local_description(sdp)", dataclasses.asdict(sdp)
        )

    async def set_implicit_local_description(self) -> None:
        """Set the local description in the browser, using an appropriate offer or answer by the browser."""
        logger.info("Setting local description: %s", self._mach_id)
        await self._pc_handle.evaluate(
            "pc => pc.__machination_set_local_description()",
        )

    async def set_remote_description(self, sdp: RTCSessionDescription) -> None:
        """Set the remote description in the browser."""
        logger.info("Setting remote description: %s", self._mach_id)
        await self._pc_handle.evaluate(
            "(pc, sdp) => pc.__machination_set_remote_description(sdp)", dataclasses.asdict(sdp)
        )

    async def get_local_description(self) -> RTCSessionDescription:
        """Retrieve the browser's local description."""
        sdp = await self._pc_handle.evaluate(
            "pc => pc.__machination_get_local_description()",
        )
        return RTCSessionDescription(**sdp)

    async def get_remote_description(self) -> RTCSessionDescription:
        """Retrieve the browser's remote description."""
        sdp = await self._pc_handle.evaluate(
            "pc => pc.__machination_get_remote_description()",
        )
        return RTCSessionDescription(**sdp)

    async def set_client_local_description(self, sdp: RTCSessionDescription) -> None:
        """Set the value of the localDescription field that is exposed to the client running in the browser."""
        await self._pc_handle.evaluate(
            "(pc, sdp) => pc.__machination_set_client_local_description(sdp)", dataclasses.asdict(sdp)
        )

    async def set_client_remote_description(self, sdp: RTCSessionDescription) -> None:
        """Set the value of the remoteDescription field that is exposed to the client running in the browser."""
        await self._pc_handle.evaluate(
            "(pc, sdp) => pc.__machination_set_client_remote_description(sdp)", dataclasses.asdict(sdp)
        )

    async def on_ice_gathering_state_change(self, state: str) -> None:
        if self.ice_candidate_hook_browser is None:
            logger.warning("Got state change event: %s", state)
            await self.set_client_ice_gathering_state(state)

    async def set_client_ice_gathering_state(self, state: str) -> None:
        """Set the value of the icegatheringstate field that is exposed to the client running in the browser."""
        await self._pc_handle.evaluate("(pc, state) => pc.__machination_set_client_icegatheringstate(state)", state)
        await self._pc_handle.evaluate("(pc) => pc.__machination_client_on_icegatheringstatechange()")

    async def on_ice_candidate_from_browser(self, candidate: RTCIceCandidate | None, url: str | None = None) -> None:
        """Called when the browser reports a new IDE candidate to the client.

        This ordinarily updates the browser's local description field.
        """
        await self._ready_flag.wait()
        if self.ice_candidate_hook_browser is not None:
            await self.ice_candidate_hook_browser(self, candidate, url)
        else:
            await self.add_ice_candidate_to_server(candidate, url)

    async def on_ice_candidate_from_server(self, candidate: RTCIceCandidate | None) -> None:
        """Called when the client attempts to add a new ICE candidate to the browser."""
        await self._ready_flag.wait()
        if self.ice_candidate_hook_server is not None:
            await self.ice_candidate_hook_server(self, candidate)
        else:
            await self.add_ice_candidate_to_browser(candidate)

    async def add_ice_candidate_to_browser(self, candidate: RTCIceCandidate | None) -> None:
        """Add an ICE candidate to the browser's connection state."""
        # IMPORTANT: this updates the browser's RTCPeerConnection.localDescription field
        if candidate is not None:
            browser_candidate = RTCBrowserIceCandidate.from_ice_candidate(candidate)
            candidate_dict = dataclasses.asdict(browser_candidate)
        else:
            candidate_dict = None
        await self._pc_handle.evaluate(
            "(pc, candidate) => pc.__machination_add_ice_candidate(candidate)", candidate_dict
        )

    async def add_ice_candidate_to_server(self, candidate: RTCIceCandidate | None, url: str | None) -> None:
        """Inject an ICE candidate as if the browser reported it to the client."""
        if candidate is not None:
            browser_candidate = RTCBrowserIceCandidate.from_ice_candidate(candidate, url)
            candidate_dict = dataclasses.asdict(browser_candidate)
        else:
            candidate_dict = None
        await self._pc_handle.evaluate(
            "(pc, candidate) => pc.__machination_client_on_icecandidate(candidate)", candidate_dict
        )

    async def on_create_data_channel(self, label: str, options: RTCDataChannelOptions) -> None:
        """Called when the client calls createDataChannel."""
        await self._ready_flag.wait()
        if self.data_channel_hook is not None:
            await self.data_channel_hook(label, options)

        if options.negotiated:
            logger.info('Out of band data channel "%s"registered.', label)

    async def close(self) -> None:
        """Close the browser side of the connection."""
        try:
            await self._pc_handle.evaluate(
                "pc => pc.__machination_close()",
            )
        except playwright.Error as e:
            if "Execution context was destroyed" not in e.message:
                raise

    async def add_track(self, track: RTCBrowserTrack) -> None:
        """Called when the client calls addTrack on its RTCPeerConnection object.

        Note that this is not the only way tracks may be added to the connection. They can also appear as part of the remote description."""
        await self._ready_flag.wait()
        if self.client_track_hook is not None:
            self.client_track_hook(track)

    async def _populate_data(self) -> None:
        self._mach_id = await self._pc_handle.evaluate("pc => pc.__machination_id")

    @property
    def mach_id(self) -> str | None:
        """Unique identifier for this JS object."""
        return self._mach_id

    async def dispose(self) -> None:
        """Dispose the handle of this RTCPeerConnection."""
        # TODO: unsafe
        await self._pc_handle.dispose()


class WebRTCContext(BindingProvider, AsyncIOEventEmitter):
    def __init__(self, ctx: BrowserContext) -> None:
        super().__init__(ctx=ctx)

    async def register(self) -> None:
        await super().register()
        await self._ctx.add_init_script(path="./machination-js/webrtc-shim.js")

    @Binding.where(handle=True)
    async def _machination_webrtc_register(self, ctx: BindingContext, pc_args_handle: JSHandle) -> None:
        """Called when the client opens a new RTCPeerConnection."""
        pc_handle = await pc_args_handle.evaluate_handle("pc_args => pc_args.object")
        args = await pc_args_handle.evaluate("pc_args => pc_args.args")

        if len(args) >= 3 or (len(args) >= 2 and args[1] is not None and list(args[1].keys()) != ["optional"]):  # noqa: PLR2004
            msg = f"Unsupported options for RTCPeerConnection: {args[1:]}"
            raise ValueError(msg)

        if len(args) == 0:
            configuration = None
        elif len(args) in (1, 2):
            configuration = RTCBrowserConfiguration.from_dict(args[0])
        pc = await RTCPeerConnection.new(ctx.page, pc_handle, configuration)
        self.emit("webrtcpeerconnection", pc)

        pc_id = await pc_handle.evaluate("pc => pc.__machination_id")
        logger.info("Registering new WebRTC peer connection: %s", pc_id)
        pc_registry.register(pc_id, pc)

    @Binding
    async def _machination_webrtc_add_track(
        self,
        _ctx: BindingContext,
        pc_id: str,
        track: Any,
    ) -> None:
        """Called when the client adds a new track to its end of the peer connection."""
        pc = await pc_registry.get(pc_id)
        await pc.add_track(RTCBrowserTrack(**track))

    @Binding
    async def _machination_webrtc_create_offer(
        self, _ctx: BindingContext, pc_id: str, options_dict: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        """Called when the client attempts to generate an offer."""
        options = None
        if options_dict is not None:
            options = RTCOfferOptions(**maybe_none(options_dict))

        pc = await pc_registry.get(pc_id)
        return dataclasses.asdict(await pc.on_create_offer(options))

    @Binding
    async def _machination_webrtc_create_answer(
        self, _ctx: BindingContext, pc_id: str, options: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        """Called when the client attempts to generate an answer."""
        if options is not None:
            logger.info("create_answer: %s", options)
            logger.warning("Ignored non-standard options in createAnswer: %s", options)

        pc = await pc_registry.get(pc_id)
        return dataclasses.asdict(await pc.on_create_answer())

    @Binding
    async def _machination_webrtc_set_local_description(
        self, _ctx: BindingContext, pc_id: str, sdp_dict: dict[str, Any] | None = None
    ) -> dict[str, str]:
        """Called when the client stores the local description from its offer/answer."""
        pc = await pc_registry.get(pc_id)
        sdp = None if sdp_dict is None else RTCSessionDescription(**sdp_dict)
        return dataclasses.asdict(await pc.on_set_local_description(sdp))

    @Binding
    async def _machination_webrtc_set_remote_description(
        self, _ctx: BindingContext, pc_id: str, sdp: dict[str, Any]
    ) -> None:
        """Called when the client stores the description it received from its peer."""
        pc = await pc_registry.get(pc_id)
        await pc.on_set_remote_description(RTCSessionDescription(**sdp))

    @Binding
    async def _machination_webrtc_on_icecandidate(
        self, _ctx: BindingContext, pc_id: str, candidate_dict: dict[str, Any]
    ) -> None:
        """Called when the browser reports a new ICE candidate to the client's RTCPeerConnection."""
        pc = await pc_registry.get(pc_id)
        if candidate_dict is not None:
            candidate_browser = RTCBrowserIceCandidate(**candidate_dict)
            candidate = candidate_browser.to_ice_candidate()
            await pc.on_ice_candidate_from_browser(candidate, candidate_browser.url)
        else:
            await pc.on_ice_candidate_from_browser(None)

    @Binding
    async def _machination_webrtc_on_icegatheringstatechange(
        self, _ctx: BindingContext, pc_id: str, ice_gathering_state: str
    ) -> None:
        """Called when the browser reports a new ICE candidate to the client's RTCPeerConnection."""
        pc = await pc_registry.get(pc_id)
        await pc.on_ice_gathering_state_change(ice_gathering_state)

    @Binding
    async def _machination_webrtc_add_ice_candidate(
        self, _ctx: BindingContext, pc_id: str, candidate_dict: dict[str, Any]
    ) -> None:
        """Called when the client reports a new ICE candidate to the browser via its RTCPeerConnection."""
        pc = await pc_registry.get(pc_id)
        candidate = RTCBrowserIceCandidate(**candidate_dict).to_ice_candidate() if candidate_dict is not None else None
        await pc.on_ice_candidate_from_server(candidate)

    @Binding
    async def _machination_webrtc_create_data_channel(
        self, _ctx: BindingContext, pc_id: str, label: str, options_dict: dict[str, Any] | None = None
    ) -> None:
        """Called when the client reports a new ICE candidate to the browser via its RTCPeerConnection."""
        pc = await pc_registry.get(pc_id)
        options = RTCDataChannelOptions(**maybe_none(options_dict))

        await pc.on_create_data_channel(label, options)

    @Binding
    async def _machination_webrtc_close(self, _ctx: BindingContext, pc_id: str) -> None:
        """Called when the client closes its RTCPeerConnection."""
        logging.info("WebRTC peer connection closed: %s", pc_id)
        pc = await pc_registry.get(pc_id)
        await pc.close()
