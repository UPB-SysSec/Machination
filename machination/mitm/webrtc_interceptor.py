from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any, Literal

import aiortc
from aiortc import RTCSessionDescription
from aiortc.rtcicetransport import RTCIceCandidate, RTCIceGatherer

from machination.media.receiver import BufferedMediaBlackhole, TrackRegistry
from machination.media.tracks import make_placeholder_loop
from machination.mitm.fast_ice import fast_ice
from machination.mitm.fast_turn import fast_turn
from machination.mitm.sdp import check_description_consistency, sdp_parse
from machination.mitm.streams import SdpModification, TrackProvider, ensure_tracks

if TYPE_CHECKING:
    from aiortc.mediastreams import MediaStreamTrack
    from aiortc.rtcconfiguration import RTCIceServer
    from aiortc.rtcdatachannel import RTCDataChannel
    from aiortc.sdp import MediaDescription, SessionDescription

    from machination.client.webrtc import RTCDataChannelOptions, RTCOfferOptions, RTCPeerConnection


# Monkey-patch aiortc to disable IPv6 (missing REQUESTED-ADDRESS-FAMILY TURN extension)
_aiortc_connection_kwargs = aiortc.rtcicetransport.connection_kwargs


def _connection_kwargs(servers: list[RTCIceServer]) -> dict[str, Any]:
    kwargs = _aiortc_connection_kwargs(servers)
    kwargs["use_ipv6"] = False
    return kwargs


aiortc.rtcicetransport.connection_kwargs = _connection_kwargs

logger = logging.getLogger(__name__)

# Silence ICE status messages at the INFO level
logging.getLogger("aioice.ice").setLevel(logging.WARNING)

# Show reasons for failing DTLS connections.
logging.getLogger("aiortc.rtcdtlstransport").setLevel(logging.DEBUG)


def placeholder_track_provider(media: MediaDescription) -> MediaStreamTrack:
    """Create a placeholder media stream of the appropriate kind."""
    return make_placeholder_loop(media.kind)


def extract_stun_turn_servers(servers: list[RTCIceServer] | None) -> tuple[str | None, str | None]:
    """Extract the STUN and TURN server that aiortc considers for the given list of RTCIceServers."""
    stun_server = None
    turn_server = None
    if servers is None:
        servers = RTCIceGatherer.getDefaultIceServers()

    for server in servers:
        urls = server.urls

        if isinstance(urls, str):
            urls = [urls]
        if stun_server is None:
            stun_server = next((url for url in urls if url.startswith("stun")), None)
        if turn_server is None:
            turn_server = next((url for url in urls if url.startswith("turn")), None)

    return (stun_server, turn_server)


class RTCInterceptor:
    """Class for coordinating WebRTC connection interception.

    This class works with three WebRTC connections: Both sides of the connection from the browser, and one side of the connection to the target server.
    """

    def __init__(self, pc: RTCPeerConnection, track_registry: TrackRegistry, name: str) -> None:
        self._browser_connection = pc
        self._track_registry = track_registry
        self._name = name

        self._datachannel_map: dict[RTCDataChannel, RTCDataChannel] = {}

        self._browser_local_description: RTCSessionDescription | None = None

        self._sdp_modification_client_to_server: SdpModification | None = None
        self._sdp_modification_server_to_client: SdpModification | None = None

        self.track_provider_to_server: TrackProvider | None = None
        self.track_provider_to_client: TrackProvider | None = None

        self.record_dir: str | None = ""

        self.honor_close = True

    @staticmethod
    async def new(pc: RTCPeerConnection, track_registry: TrackRegistry, name: str) -> RTCInterceptor:
        """Create a new RTCInterceptor for the given peer connection and register it."""
        self = RTCInterceptor(pc, track_registry, name)
        self._register_hooks(pc)

        return self

    @staticmethod
    async def intercept(pc: RTCPeerConnection, track_registry: TrackRegistry, name: str) -> RTCInterceptor:
        """Start intercepting the given RTCPeerConnection."""
        self = await RTCInterceptor.new(pc, track_registry, name)
        await self.start_connection()
        return self

    async def start_connection(self) -> None:
        """Prepare the connections to the browser and the server."""

        logger.info("Browser configuration:")
        logger.info(self._browser_connection.configuration)

        self._server_configuration = self._browser_connection.configuration.to_aiortc_configuration()
        logger.info("Server connection config: %s", self._server_configuration)

        self._server_connection = aiortc.RTCPeerConnection(self._server_configuration)
        self._client_connection = aiortc.RTCPeerConnection()

        # Use new SDP format for data channels
        self._server_connection._sctpLegacySdp = False  # type: ignore[attr-defined] # noqa: SLF001
        self._client_connection._sctpLegacySdp = False  # type: ignore[attr-defined] # noqa: SLF001

        if not self._hooks_installed:
            raise ValueError

        self._client_connection.on("track", self._on_client_track)
        self._server_connection.on("track", self._on_server_track)

        self._server_connection.on("icegatheringstatechange", self._on_server_ice_gathering)
        self._client_connection.on("icegatheringstatechange", self._on_client_ice_gathering)

        self._server_connection.on("iceconnectionstatechange", self._on_server_ice_connection_state)
        self._client_connection.on("iceconnectionstatechange", self._on_client_ice_connection_state)

        self._server_connection.on("connectionstatechange", self._on_server_connection_state)
        self._client_connection.on("connectionstatechange", self._on_client_connection_state)

        # Data channels
        self._server_connection.on("datachannel", self._on_server_datachannel)
        self._client_connection.on("datachannel", self._on_client_datachannel)

    async def close(self) -> None:
        """Close both directions of this connection."""
        logger.info("Closing RTCInterceptor")
        await self._client_connection.close()
        await self._server_connection.close()

    def _register_hooks(self, _pc: RTCPeerConnection) -> None:
        """Register the necessary hooks on the browser's connection instance."""
        self._browser_connection.ice_candidate_hook_browser = self._ice_candidate_hook_browser
        self._browser_connection.ice_candidate_hook_server = self._ice_candidate_hook_server
        self._deferred_server_ice_candidates: list[RTCIceCandidate] = []

        self._browser_connection.offer_hook = self._offer_hook
        self._browser_connection.answer_hook = self._answer_hook

        self._browser_connection.local_description_hook = self._local_description_hook
        self._browser_connection.remote_description_hook = self._remote_description_hook

        self._browser_connection.data_channel_hook = self._on_create_data_channel

        self._hooks_installed = True
        self._browser_connection.set_ready()

    async def _ice_candidate_hook_browser(
        self, _pc: RTCPeerConnection, candidate: RTCIceCandidate | None, _url: str | None
    ) -> None:
        """Called when the browser reports a new IDE candidate to the client."""
        # Needs to ignore the ice candidate in the client. Instead place it in the "client connection".
        if candidate is not None:
            await self._client_connection.addIceCandidate(candidate)

    async def _ice_candidate_hook_server(self, _pc: RTCPeerConnection, candidate: RTCIceCandidate | None) -> None:
        """Called when the client reports a new IDE candidate from the server to the browser."""
        # Needs to ignore the ice candidate in the browser. Instead place it in the "server connection".
        if candidate is not None:
            if self._server_connection.remoteDescription is not None:
                await self._server_connection.addIceCandidate(candidate)
            else:
                self._deferred_server_ice_candidates.append(candidate)

        # Update this.localDescription in the browser
        if self._server_connection.localDescription is not None:
            await self._browser_connection.set_client_local_description(self._server_connection.localDescription)

    async def _on_server_ice_gathering(self) -> None:
        """Called when aiortc changes the ICE gathering state for the server connection."""
        logger.info(
            "server: icegatheringstatechange: %s",
            self._server_connection.iceGatheringState,
        )

    async def _on_client_ice_gathering(self) -> None:
        """Called when aiortc changes the ICE gathering state for the client connection."""
        logger.info(
            "client: icegatheringstatechange: %s",
            self._client_connection.iceGatheringState,
        )

    async def _on_server_connection_state(self) -> None:
        """Called when aiortc changes the connection state for the server connection."""
        connection_state = self._server_connection.connectionState
        logger.info("server: connectionstatechange: %s", connection_state)

        if connection_state == "closed" and self.honor_close:
            logger.info("Server connection closed, also closing client connection.")
            await self._client_connection.close()

    async def _on_client_connection_state(self) -> None:
        """Called when aiortc changes the connection state for the client connection."""
        connection_state = self._client_connection.connectionState
        logger.info("client: connectionstatechange: %s", connection_state)

        if connection_state == "closed" and self.honor_close:
            logger.info("Client connection closed, also closing server connection.")
            await self._server_connection.close()

    async def _on_server_ice_connection_state(self) -> None:
        """Called when aiortc changes the ICE connection state for the server connection."""
        logger.info(
            "server: iceconnectionstatechange: %s",
            self._server_connection.iceConnectionState,
        )

    async def _on_client_ice_connection_state(self) -> None:
        """Called when aiortc changes the ICE connection state for the client connection."""
        logger.info(
            "client: iceconnectionstatechange: %s",
            self._client_connection.iceConnectionState,
        )

    async def _offer_hook(self, _pc: RTCPeerConnection, options: RTCOfferOptions | None) -> RTCSessionDescription:
        """Called when the client attempts to create an offer via the browser API."""
        # Needs to return the offer of our "server connection".
        # Prerequesite: Offer of the browser connection, for the list of media tracks.
        logger.info("client called createOffer(%s)", options)

        # We do not handle options.offerToReceive{audio,video} here. The browser handles them, and we add the tracks from its offer via ensure_tracks.
        browser_offer = await self._browser_connection.create_browser_offer(options)
        self._browser_local_description = browser_offer

        # Place the browser offer into the client connection.
        # The client connection answer will be provided to the browser connection in set_remote_description.
        logger.debug("browser offer: %s", browser_offer.sdp)
        await self._client_connection.setRemoteDescription(browser_offer)

        # Prepare the state of _server_connection to create the offer.
        await self.ensure_tracks(self._server_connection, sdp_parse(browser_offer))
        to_server_offer = await self._server_connection.createOffer()
        check_description_consistency(browser_offer, to_server_offer)
        logger.debug("Generated to server offer: %s", to_server_offer.sdp)
        return to_server_offer

    async def _answer_hook(self, _pc: RTCPeerConnection) -> RTCSessionDescription:
        """Called when the client attempts to create an answer via the browser API."""
        logger.info("client called createAnswer(...)")
        # Needs to return the answer of our "server connection"
        # Prerequisite: Media server offer saved in the server connection.
        #               (done in _remote_description_hook)
        browser_answer = await self._browser_connection.create_browser_answer()
        self._browser_local_description = browser_answer

        # Place the browser answer into the client connection. All ready for browser <=> client.
        await self._client_connection.setRemoteDescription(browser_answer)

        await self.ensure_tracks(self._server_connection, sdp_parse(browser_answer))
        answer = await self._server_connection.createAnswer()
        check_description_consistency(browser_answer, answer)
        await self._server_connection.setLocalDescription(answer)
        check_description_consistency(answer, self._server_connection.localDescription)

        await self._browser_connection.set_client_local_description(self._server_connection.localDescription)
        return self._server_connection.localDescription

    async def _local_description_hook(
        self, _pc: RTCPeerConnection, sdp: RTCSessionDescription | None
    ) -> RTCSessionDescription:
        """Called when the client attempts to save its local description via the browser API."""
        if sdp is None:
            implicit_local_description = True
            logger.info("client called setLocalDescription(): %s", _pc.mach_id)

            state = self._server_connection.signalingState
            if state in ("stable", "have-local-offer"):
                sdp = await self._offer_hook(self._browser_connection, None)
            elif state in ("have-remote-offer", "have-local-pranswer"):
                sdp = await self._answer_hook(self._browser_connection)
            elif state == "have-remote-pranswer":
                sdp = None
            else:  # closed
                raise ValueError

            if sdp is None:
                # No new implicit local description to apply
                return self._server_connection.localDescription
        else:
            implicit_local_description = False
            logger.info("client called setLocalDescription(<%s>): %s", sdp.type, _pc.mach_id)

        if sdp.type == "rollback":
            msg = "aiortc does not implement rollback"
            raise NotImplementedError(msg)

        # In the browser, createOffer/createAnswer returned our modified SDP offer/answer from the server connection.
        # Therefore, whatever the client did to it, it should remain compatible with our server connection.

        # Set the browser's value from its own createOffer/createAnswer.
        if self._browser_local_description is None:
            raise ValueError

        # Only apply the local description if it is an offer. When this is an answer, we already applied it locally in
        # the answer hook.
        if sdp.type == "offer" or implicit_local_description:
            async with fast_ice(2):
                await self._server_connection.setLocalDescription(sdp)
            check_description_consistency(sdp, self._server_connection.localDescription)

            await self._browser_connection.set_client_local_description(self._server_connection.localDescription)

        await self._browser_connection.set_local_description(self._browser_local_description)

        await self._browser_connection.set_client_ice_gathering_state("gathering")
        stun_server, turn_server = extract_stun_turn_servers(self._server_configuration.iceServers)

        for transciever in self._server_connection.getTransceivers():
            ice_transport = transciever.sender.transport.transport
            candidates = ice_transport.iceGatherer.getLocalCandidates()

            for c in candidates:
                mid = transciever.mid
                mline = transciever._get_mline_index()  # type: ignore[attr-defined] # noqa: SLF001
                c_copy = RTCIceCandidate(
                    component=c.component,
                    foundation=c.foundation,
                    ip=c.ip,
                    port=c.port,
                    priority=c.priority,
                    protocol=c.protocol,
                    type=c.type,
                    relatedAddress=c.relatedAddress,
                    relatedPort=c.relatedPort,
                    sdpMid=mid,
                    sdpMLineIndex=mline,
                    tcpType=c.tcpType,
                )
                if c_copy.type == "host":
                    url = None
                elif c_copy.type == "srflx":
                    url = stun_server
                elif c_copy.type == "relay":
                    url = turn_server
                else:
                    msg = f"Unsupported candidate type: {c_copy.type}"
                    raise ValueError(msg)
                await self._browser_connection.add_ice_candidate_to_server(c_copy, url)

        await self._browser_connection.add_ice_candidate_to_server(None, None)
        await self._browser_connection.set_client_ice_gathering_state("complete")

        return sdp  # self._server_connection.localDescription

    async def _remote_description_hook(self, _pc: RTCPeerConnection, server_sdp: RTCSessionDescription) -> None:
        """Called when the client attempts to save its remote description via the browser API."""
        logger.info("client called setRemoteDescription(<%s>): %s", server_sdp.type, _pc.mach_id)

        # SDP received from the media server, destined for our server connection.
        logger.debug("Current local description of our server connection: %s", self._server_connection.localDescription)
        logger.debug("Should be updated to match the following %s: %s", server_sdp.type, server_sdp.sdp)

        if server_sdp.type == "rollback":
            msg = "aiortc does not implement rollback"
            raise NotImplementedError(msg)

        async with fast_turn():
            await self._server_connection.setRemoteDescription(server_sdp)

        for candidate in self._deferred_server_ice_candidates:
            await self._server_connection.addIceCandidate(candidate)
        self._deferred_server_ice_candidates = []

        await self.ensure_tracks(self._client_connection, sdp_parse(server_sdp))
        if server_sdp.type == "offer":
            client_sdp = await self._client_connection.createOffer()
        elif server_sdp.type == "answer":
            client_sdp = await self._client_connection.createAnswer()
        else:
            raise ValueError
        check_description_consistency(server_sdp, client_sdp)

        async with fast_ice():
            await self._client_connection.setLocalDescription(client_sdp)
        check_description_consistency(client_sdp, self._client_connection.localDescription)

        logger.debug("Setting remote description in browser: %s", self._client_connection.localDescription.sdp)
        await self._browser_connection.set_client_remote_description(server_sdp)
        await self._browser_connection.set_remote_description(self._client_connection.localDescription)

    async def ensure_tracks(self, target: aiortc.RTCPeerConnection, sdp: SessionDescription) -> None:
        """Ensure that all tracks from the given offer or answer are present in the target peer connection.

        This adds placeholder tracks (may be replaced by relay tracks) to the target for all media entries that are
        missing in the target peer connection."""

        side: Literal["server", "browser"]
        if target is self._client_connection:
            side = "browser"
            if self._sdp_modification_server_to_client is not None:
                sdp = self._sdp_modification_server_to_client(sdp)
            track_provider = self.track_provider_to_client
        if target is self._server_connection:
            side = "server"
            if self._sdp_modification_client_to_server is not None:
                sdp = self._sdp_modification_client_to_server(sdp)
            track_provider = self.track_provider_to_server

        if track_provider is None:
            track_provider = placeholder_track_provider

        def new_track(media: MediaDescription) -> MediaStreamTrack:
            track = track_provider(media)
            self._track_registry.add_track(track, side)
            return track

        return await ensure_tracks(target, sdp, new_track)

    async def _on_server_track(self, track: MediaStreamTrack) -> None:
        """Called when aiortc receives a new track on the server connection."""
        receiver = BufferedMediaBlackhole(
            track,
            name=f"{self._name}_from_server",
            record_dir=self.record_dir,
        )
        await receiver.start()
        logger.info("Got server track: %s", track)

        self._track_registry.add_track(receiver, side="server")

    async def _on_client_track(self, track: MediaStreamTrack) -> None:
        """Called when aiortc receives a new track on the client connection."""
        receiver = BufferedMediaBlackhole(
            track,
            name=f"{self._name}_from_client",
            record_dir=self.record_dir,
        )
        await receiver.start()
        logger.info("Got client track: %s", track)

        self._track_registry.add_track(receiver, side="browser")

    @staticmethod
    def copy_channel_onto(pc: aiortc.RTCPeerConnection, channel: RTCDataChannel) -> RTCDataChannel:
        """Create a new data channel on the given peer connection, based on the settings of the given data channel."""
        return pc.createDataChannel(
            label=channel.label,
            maxPacketLifeTime=channel.maxPacketLifeTime,
            maxRetransmits=channel.maxRetransmits,
            ordered=channel.ordered,
            protocol=channel.protocol,
            negotiated=channel.negotiated,
            id=channel.id,
        )

    def _add_datachannel_pair(self, client_channel: RTCDataChannel, server_channel: RTCDataChannel) -> None:
        """Start tracking a pair of data channels."""
        if client_channel in self._datachannel_map or server_channel in self._datachannel_map:
            msg = "New data channel should not be present in datachannel_map."
            raise ValueError(msg)

        def bind_channel_with_queue(
            from_channel: RTCDataChannel, to_channel: RTCDataChannel, *, direction_symbol: str, bind_close: bool = True
        ) -> None:
            waiting_queue: list[bytes | str] = []

            @to_channel.listens_to("open")
            def to_channel_ready() -> None:
                for msg in waiting_queue:
                    to_channel.send(msg)

            @from_channel.listens_to("message")
            def on_message(msg: bytes | str) -> None:
                logger.info("%s %s %s", from_channel, direction_symbol, msg)

                if to_channel.readyState == "open":
                    to_channel.send(msg)
                else:
                    waiting_queue.append(msg)

            if bind_close:
                from_channel.add_listener("close", lambda: to_channel.close())

        self._datachannel_map[client_channel] = server_channel
        self._datachannel_map[server_channel] = client_channel

        bind_channel_with_queue(client_channel, server_channel, direction_symbol=">")
        bind_channel_with_queue(server_channel, client_channel, direction_symbol="<")

    async def _on_server_datachannel(self, server_channel: RTCDataChannel) -> None:
        """Called when the server opens a new data channel."""
        logger.info("Received new data channel from server: %s", server_channel)
        client_channel = self.copy_channel_onto(self._client_connection, server_channel)

        self._add_datachannel_pair(client_channel, server_channel)

    async def _on_client_datachannel(self, client_channel: RTCDataChannel) -> None:
        """Called when the client opens a new data channel."""
        logger.info("Received new data channel from client: %s", client_channel)
        server_channel = self.copy_channel_onto(self._server_connection, client_channel)

        self._add_datachannel_pair(client_channel, server_channel)

    async def _on_create_data_channel(self, label: str, options: RTCDataChannelOptions) -> None:
        """Called when the client attempts to add a data channel in the browser."""
        if not options.negotiated:
            # Non-negotiated data channels are already handled in the transport.
            return

        # TODO: handle pre-negotiated data channels
        logger.info('Client added new out-of-band negotiated data channel "%s"', label)
        raise NotImplementedError
