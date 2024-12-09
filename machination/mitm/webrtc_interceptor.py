from __future__ import annotations

import asyncio
import logging
from typing import TYPE_CHECKING, Any, NoReturn

import aiortc
from aiortc import RTCSessionDescription
from aiortc.rtcconfiguration import RTCConfiguration, RTCIceServer
from aiortc.sdp import SessionDescription

from machination.client.binding import log_errors
from machination.media.debug import MediaBlackhole
from machination.media.placeholder import make_placeholder_loop

if TYPE_CHECKING:
    from aiortc.mediastreams import MediaStreamTrack
    from aiortc.rtcdatachannel import RTCDataChannel
    from aiortc.rtcicetransport import RTCIceCandidate

    from machination.client.webrtc import RTCDataChannelOptions, RTCOfferOptions, RTCPeerConnection


# Monkey-patch aiortc to disable IPv6 (missing REQUESTED-ADDRESS-FAMILY TURN extension)
_aiortc_connection_kwargs = aiortc.rtcicetransport.connection_kwargs


def _connection_kwargs(servers: list[RTCIceServer]) -> dict[str, Any]:
    kwargs = _aiortc_connection_kwargs(servers)
    kwargs["use_ipv6"] = False
    return kwargs


aiortc.rtcicetransport.connection_kwargs = _connection_kwargs


# Silence ICE status messages at the INFO level
logging.getLogger("aioice.ice").setLevel(logging.WARNING)

# Show reasons for failing DTLS connections.
logging.getLogger("aiortc.rtcdtlstransport").setLevel(logging.DEBUG)


class RTCInterceptor:
    """Helper for intercepting a WebRTC connection.

    The MITM logic for WebRTC implemented here is somewhat complicated. This needs to be documented in more detail, and
    should be tested for stranger negotiation edge cases.
    """

    def __init__(self, pc: RTCPeerConnection) -> None:
        self._browser_connection = pc
        self._client_msid_map: dict[str, MediaStreamTrack] = {}
        self._server_msid_map: dict[str, MediaStreamTrack] = {}

        self._datachannel_map: dict[RTCDataChannel, RTCDataChannel] = {}

        self._browser_local_description: RTCSessionDescription | None = None

    @staticmethod
    async def new(pc: RTCPeerConnection) -> RTCInterceptor:
        """Create a new RTCInterceptor for the given peer connection and register it."""
        self = RTCInterceptor(pc)
        await self._register_hooks(pc)

        return self

    @staticmethod
    async def intercept(pc: RTCPeerConnection) -> None:
        self = await RTCInterceptor.new(pc)
        await self.start_connection()

    async def _start(self) -> None:
        """Start transferring media between the coupled endpoints."""

    async def log_task(self) -> NoReturn:
        """Background task for logging information about this object."""
        while True:
            await self.log_stats()
            await asyncio.sleep(10)

    @log_errors
    async def log_stats(self) -> None:
        """Log current stats of this RTCInterceptor and its connections."""
        logging.info("RTCInterceptor(...)")
        logging.info(
            "- server connection: %s %s %s",
            self._server_connection.connectionState,
            self._server_connection.iceConnectionState,
            self._server_connection.iceGatheringState,
        )
        for t in self._server_connection.getTransceivers():
            dtls_transport = t._transport  # type: ignore[attr-defined]  # noqa: SLF001
            ice_transport = dtls_transport.transport
            logging.info("  - %s %s", dtls_transport.state, t.currentDirection)

            logging.info(
                "    %s %s",
                ice_transport.iceGatherer.getLocalCandidates(),
                t in self._client_connection._RTCPeerConnection__remoteIce,  # type: ignore[attr-defined]  # noqa: SLF001
            )
            logging.info("    %s", t._offerDirection)  # type: ignore[attr-defined]  # noqa: SLF001
            logging.info("    %s", t.direction)
            logging.info("    %s", t.mid)
            for codec in t._codecs:  # type: ignore[attr-defined]  # noqa: SLF001
                logging.info("    %r", codec)
        logging.info("DTLS transports:")
        for dtls_transport in self._server_connection._RTCPeerConnection__dtlsTransports:  # type: ignore[attr-defined]  # noqa: SLF001
            logging.info("- %s %s", dtls_transport, dtls_transport.state)
        logging.info(
            "- client connection: %s %s %s",
            self._client_connection.connectionState,
            self._client_connection.iceConnectionState,
            self._client_connection.iceGatheringState,
        )
        for t in self._client_connection.getTransceivers():
            dtls_transport = t._transport  # type: ignore[attr-defined]  # noqa: SLF001
            ice_transport = dtls_transport.transport
            logging.info("  - %s %s", dtls_transport.state, t.currentDirection)

            logging.info(
                "    %s %s",
                ice_transport.iceGatherer.getLocalCandidates(),
                t in self._client_connection._RTCPeerConnection__remoteIce,  # type: ignore[attr-defined]  # noqa: SLF001
            )
            logging.info("    %s", t._offerDirection)  # type: ignore[attr-defined]  # noqa: SLF001
            logging.info("    %s", t.direction)
            logging.info("    %s", t.mid)
            for codec in t._codecs:  # type: ignore[attr-defined]  # noqa: SLF001
                logging.info("    %r", codec)

    async def start_connection(self) -> None:
        """Prepare the connections to the browser and the server."""

        logging.info("Browser configuration:")
        logging.info(self._browser_connection.configuration)

        configuration = self._browser_connection.configuration.to_aiortc_configuration()
        configuration = RTCConfiguration([])  # Omit ICE servers to force direct server connection.

        self._server_connection = aiortc.RTCPeerConnection(configuration)
        self._client_connection = aiortc.RTCPeerConnection()

        self._log_task = asyncio.create_task(self.log_task())

        if not self._hooks_installed:
            raise ValueError

        self._client_connection.on("track", self._on_client_track)
        self._server_connection.on("track", self._on_server_track)

        self._client_connection.on("icecandidate", self._on_mach_client_ice_candidate)
        self._server_connection.on("icecandidate", self._on_mach_server_ice_candidate)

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
        await self._client_connection.close()
        await self._server_connection.close()

    async def _register_hooks(self, _pc: RTCPeerConnection) -> None:
        """Register the necessary hooks on the browser's connection instance."""
        self._browser_connection.ice_candidate_hook_browser = self._ice_candidate_hook_browser
        self._browser_connection.ice_candidate_hook_server = self._ice_candidate_hook_server

        self._browser_connection.offer_hook = self._offer_hook
        self._browser_connection.answer_hook = self._answer_hook

        self._browser_connection.local_description_hook = self._local_description_hook
        self._browser_connection.remote_description_hook = self._remote_description_hook

        self._browser_connection.data_channel_hook = self._on_create_data_channel

        self._hooks_installed = True

    async def _ice_candidate_hook_browser(self, _pc: RTCPeerConnection, candidate: RTCIceCandidate | None) -> None:
        """Called when the browser reports a new IDE candidate to the client."""
        # Needs to ignore the ice candidate in the client. Instead place it in the "client connection".
        if candidate is not None:
            await self._client_connection.addIceCandidate(candidate)

    async def _ice_candidate_hook_server(self, _pc: RTCPeerConnection, candidate: RTCIceCandidate | None) -> None:
        """Called when the client reports a new IDE candidate from the server to the browser."""
        # Needs to ignore the ice candidate in the browser. Instead place it in the "server connection".
        if candidate is not None:
            await self._server_connection.addIceCandidate(candidate)

        # Update this.localDescription in the browser
        if self._server_connection.localDescription is not None:
            await self._browser_connection.set_client_local_description(self._server_connection.localDescription)

    async def _on_mach_client_ice_candidate(self, candidate: RTCIceCandidate) -> None:
        """Called when aiortc yields a new ICE candidate for the client connection."""
        # This will never fire (aiortc is a half trickle)
        await self._browser_connection.add_ice_candidate_to_server(candidate)

    async def _on_mach_server_ice_candidate(self, candidate: RTCIceCandidate) -> None:
        """Called when aiortc yields a new ICE candidate for the server connection."""
        # This will never fire (aiortc is a half trickle)
        await self._browser_connection.add_ice_candidate_to_browser(candidate)

    async def _on_server_ice_gathering(self) -> None:
        """Called when aiortc changes the ICE gathering state for the server connection."""
        logging.info(
            "server: icegatheringstatechange: %s",
            self._server_connection.iceGatheringState,
        )

    async def _on_client_ice_gathering(self) -> None:
        """Called when aiortc changes the ICE gathering state for the client connection."""
        logging.info(
            "client: icegatheringstatechange: %s",
            self._client_connection.iceGatheringState,
        )

    async def _on_server_connection_state(self) -> None:
        """Called when aiortc changes the connection state for the server connection."""
        logging.info("server: connectionstatechange: %s", self._server_connection.connectionState)
        await self.log_stats()

    async def _on_client_connection_state(self) -> None:
        """Called when aiortc changes the connection state for the client connection."""
        logging.info("client: connectionstatechange: %s", self._client_connection.connectionState)
        await self.log_stats()

    async def _on_server_ice_connection_state(self) -> None:
        """Called when aiortc changes the ICE connection state for the server connection."""
        logging.info(
            "server: iceconnectionstatechange: %s",
            self._server_connection.iceConnectionState,
        )

    async def _on_client_ice_connection_state(self) -> None:
        """Called when aiortc changes the ICE connection state for the client connection."""
        logging.info(
            "client: iceconnectionstatechange: %s",
            self._client_connection.iceConnectionState,
        )

    async def _offer_hook(self, _pc: RTCPeerConnection, options: RTCOfferOptions) -> RTCSessionDescription:
        """Called when the client attempts to create an offer via the browser API."""
        # Needs to return the offer of our "server connection".
        # Prerequesite: Offer of the browser connection, for the list of media tracks.
        logging.info("client called createOffer(%s)", options)
        browser_offer = await self._browser_connection.create_browser_offer(options)
        self._browser_local_description = browser_offer

        # Place the browser offer into the client connection.
        # The client connection answer will be provided to the browser connection in set_remote_description.
        logging.info("browser offer:")
        logging.info("%s", browser_offer.sdp)
        await self._client_connection.setRemoteDescription(browser_offer)
        logging.info("%s", self._client_connection.getTransceivers()[0]._offerDirection)  # type: ignore[attr-defined]  # noqa: SLF001

        # Prepare the state of _server_connection to create the offer.
        await self.ensure_tracks(self._server_connection, SessionDescription.parse(browser_offer.sdp), source="browser")
        to_server_offer = await self._server_connection.createOffer()
        logging.info("To server offer: %s", to_server_offer.sdp)
        return to_server_offer

    async def _answer_hook(self, _pc: RTCPeerConnection) -> RTCSessionDescription:
        """Called when the client attempts to create an answer via the browser API."""
        logging.info("client called createAnswer(...)")
        # Needs to return the answer of our "server connection"
        # Prerequisite: Media server offer saved in the server connection.
        #               (done in _remote_description_hook)
        browser_answer = await self._browser_connection.create_browser_answer()
        self._browser_local_description = browser_answer

        # Place the browser answer into the client connection. All ready for browser <=> client.
        await self._client_connection.setRemoteDescription(browser_answer)

        await self.ensure_tracks(
            self._server_connection, SessionDescription.parse(browser_answer.sdp), source="browser"
        )

        answer = await self._server_connection.createAnswer()
        await self._server_connection.setLocalDescription(answer)
        await self._browser_connection.set_client_local_description(self._server_connection.localDescription)
        return self._server_connection.localDescription

    async def _local_description_hook(
        self, _pc: RTCPeerConnection, sdp: RTCSessionDescription
    ) -> RTCSessionDescription:
        """Called when the client attempts to save its local description via the browser API."""
        logging.info("client called setLocalDescription(...): %s", _pc.mach_id)

        # In the browser, createOffer/createAnswer returned our modified SDP offer/answer from the server connection.
        # Therefore, whatever the client did to it, it should remain compatible with our server connection.

        # Set the browser's value from its own createOffer/createAnswer.
        if self._browser_local_description is None:
            raise ValueError

        async def server_local_description() -> None:
            await self._server_connection.setLocalDescription(sdp)
            await self._browser_connection.set_client_local_description(self._server_connection.localDescription)

        # Only apply the local description if it is an offer. When this is an answer, we already applied it locally in
        # the answer hook.
        if sdp.type == "offer":
            await asyncio.create_task(server_local_description())

        await self._browser_connection.set_local_description(self._browser_local_description)

        return sdp  # self._server_connection.localDescription

    async def _remote_description_hook(self, _pc: RTCPeerConnection, sdp: RTCSessionDescription) -> None:
        """Called when the client attempts to save its remote description via the browser API."""
        logging.info("client called setRemoteDescription(...): %s", _pc.mach_id)

        # SDP received from the media server, destined for our server connection.
        logging.warning(self._server_connection.localDescription)
        logging.warning(sdp.type)
        logging.warning(sdp.sdp)

        _server_remote_description_task = asyncio.create_task(self._server_connection.setRemoteDescription(sdp))  # noqa: RUF006

        if sdp.type == "offer":
            await self.ensure_tracks(self._client_connection, SessionDescription.parse(sdp.sdp), source="server")
            client_sdp = await self._client_connection.createOffer()
        elif sdp.type == "answer":
            await self.ensure_tracks(self._client_connection, SessionDescription.parse(sdp.sdp), source="server")
            client_sdp = await self._client_connection.createAnswer()
        else:
            raise ValueError

        await self._client_connection.setLocalDescription(client_sdp)
        logging.info("Setting remote description in browser: %s", self._client_connection.localDescription.sdp)
        await self._browser_connection.set_remote_description(self._client_connection.localDescription)

    async def ensure_tracks(self, target: aiortc.RTCPeerConnection, sdp: SessionDescription, source: str) -> None:
        """Ensure that all tracks from the given offer are present in the target peer connection.

        This adds placeholder tracks (may be replaced by relay tracks) to the target for all media entries that are
        missing in the target peer connection."""

        msid_map = self._client_msid_map if source == "browser" else self._server_msid_map

        logging.info("ensure_tracks")
        logging.info("client_msid_map: %s", self._client_msid_map)
        logging.info("server_msid_map: %s", self._server_msid_map)
        logging.info("msid_map: %s", msid_map)

        for media in sdp.media:
            direction = media.direction or "sendrecv"

            # We use msid for deduplication and it may be mandated by WebRTC. Therefore, we require it to be present.
            if media.msid is None:
                logging.warning(media)
                logging.warning(sdp)
                continue

            # Also populate if there is no track
            if msid_map.get(media.msid, None) is None:
                # Create a placeholder track to add to the connection.
                track = make_placeholder_loop(kind=media.kind)
                direction = "sendrecv"
                logging.info("Adding new track: %s %s", track, direction)
                target.addTrack(track)

                # Store track for future deduplication
                msid_map[media.msid] = track

    async def _on_server_track(self, track: MediaStreamTrack) -> None:
        """Called aiortc receives a new track on the server connection."""
        recorder = MediaBlackhole(name="from_server")
        recorder.addTrack(track)
        await recorder.start()
        logging.info("Got server track: %s", track)

    async def _on_client_track(self, track: MediaStreamTrack) -> None:
        """Called aiortc receives a new track on the client connection."""
        recorder = MediaBlackhole(name="from_client")
        recorder.addTrack(track)
        await recorder.start()
        logging.info("Got client track: %s", track)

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
            from_channel: RTCDataChannel, to_channel: RTCDataChannel, *, bind_close: bool = True
        ) -> None:
            waiting_queue: list[bytes | str] = []

            @to_channel.listens_to("open")
            def to_channel_ready() -> None:
                for msg in waiting_queue:
                    to_channel.send(msg)

            @from_channel.listens_to("message")
            def on_message(msg: bytes | str) -> None:
                logging.info("%s > %s", from_channel, msg)

                if to_channel.readyState == "open":
                    to_channel.send(msg)
                else:
                    waiting_queue.append(msg)

            if bind_close:
                from_channel.add_listener("close", lambda: to_channel.close())

        self._datachannel_map[client_channel] = server_channel
        self._datachannel_map[server_channel] = client_channel

        bind_channel_with_queue(client_channel, server_channel)
        bind_channel_with_queue(server_channel, client_channel)

    async def _on_server_datachannel(self, server_channel: RTCDataChannel) -> None:
        """Called when the server opens a new data channel."""
        logging.info("Received new data channel from server: %s", server_channel)
        client_channel = self.copy_channel_onto(self._client_connection, server_channel)

        self._add_datachannel_pair(client_channel, server_channel)

    async def _on_client_datachannel(self, client_channel: RTCDataChannel) -> None:
        """Called when the client opens a new data channel."""
        logging.info("Received new data channel from client: %s", client_channel)
        server_channel = self.copy_channel_onto(self._server_connection, client_channel)

        self._add_datachannel_pair(client_channel, server_channel)

    async def _on_create_data_channel(self, label: str, options: RTCDataChannelOptions) -> None:
        """Called when the client attempts to add a data channel in the browser."""
        if not options.negotiated:
            # Non-negotiated data channels are already handled in the transport.
            return

        # TODO: handle pre-negotiated data channels
        logging.info('Client added new out-of-band negotiated data channel "%s"', label)
        raise NotImplementedError
