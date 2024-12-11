from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from aiortc import RTCPeerConnection

from machination.media.placeholder import make_placeholder_loop
from machination.misc.data import zip_right
from machination.mitm.sdp import random_msid, sdp_parse

if TYPE_CHECKING:
    from aiortc import RTCPeerConnection, RTCRtpSender
    from aiortc.mediastreams import MediaStreamTrack
    from aiortc.sdp import SessionDescription


def set_track_id(track: MediaStreamTrack, track_id: str) -> MediaStreamTrack:
    """Overwrite the track id of the given track."""

    track._id = track_id  # type: ignore[attr-defined] # noqa: SLF001
    return track


def set_stream_id(sender: RTCRtpSender, stream_id: str) -> RTCRtpSender:
    """Overwrite the stream id of the given sender."""

    sender._stream_id = stream_id  # type: ignore[attr-defined] # noqa: SLF001
    return sender


def split_msid(msid: str) -> tuple[str, str | None]:
    """Split the given msid into its constituents."""
    msid_parts = msid.split()
    if len(msid_parts) not in (1, 2):
        raise ValueError

    msid_id = msid_parts[0]
    msid_appdata = msid_parts[1] if len(msid_parts) == 2 else None  # noqa: PLR2004

    return msid_id, msid_appdata


def add_track_with_msid(pc: RTCPeerConnection, track: MediaStreamTrack, msid: str | None) -> MediaStreamTrack:
    """Add a new track to the given peer connection, overwriting its msid as specified.

    If the given msid is None, generate a random new msid to assign to the track."""
    if msid is None:
        logging.info("Track without msid, generating a random msid.")
        msid = random_msid()
    msid_id, msid_appdata = split_msid(msid)
    if msid_appdata is None:
        raise ValueError

    set_track_id(track, msid_appdata)

    logging.info("Adding new track (with modified msid): %s", track)
    sender = pc.addTrack(track)
    set_stream_id(sender, msid_id)

    return track


def ensure_sctp_transport(pc: RTCPeerConnection) -> None:
    """Ensure that the given peer connection has an SCTP transport and will offer to transfer application data."""
    if pc._RTCPeerConnection__sctp is None:  # type: ignore[attr-defined] # noqa: SLF001
        pc._RTCPeerConnection__createSctpTransport()  # type: ignore[attr-defined] # noqa: SLF001


async def ensure_tracks(target: RTCPeerConnection, sdp: SessionDescription) -> None:
    """Ensure that all tracks from the given offer or answer are present in the target peer connection.

    This adds placeholder tracks (may be replaced by relay tracks) to the target for all media entries that are
    missing in the target peer connection."""

    if sdp.type is None:
        raise ValueError
    if sdp.type not in ("offer", "answer"):
        raise NotImplementedError

    if target.localDescription is not None:
        local_sdp = sdp_parse(target.localDescription)
        local_media_list = local_sdp.media
    else:
        local_media_list = []

    if len(local_media_list) > len(sdp.media):
        raise ValueError
    for i, (local_media, media) in enumerate(zip_right(local_media_list, sdp.media)):
        if media.rtp.muxId is None or media.rtp.muxId == "":
            raise ValueError

        if media.kind not in ("audio", "video", "application"):
            raise ValueError(media.kind)

        if media.kind == "application":
            # TODO: Only supports adding sctp transports to the end of the description.
            ensure_sctp_transport(target)
            continue

        if media.direction is None:
            media.direction = "sendrecv"

        if local_media is not None:
            # We already have a local media entry; update its transciever if necessary.

            if local_media.kind != media.kind:
                msg = "Got inconsistent media description"
                raise ValueError(msg)

            if local_media.direction != media.direction:
                raise NotImplementedError

        elif media.direction in ("sendonly", "sendrecv"):
            # There is no local media entry; add a new track for it.

            track = make_placeholder_loop(kind=media.kind)
            track = add_track_with_msid(target, track, media.msid)

            if media.msid is None:
                logging.info("Processed media stream without msid")

        elif media.direction == "recvonly":
            # No local media entry, add a recvonly stream.

            t = target.addTransceiver(trackOrKind=media.kind, direction=media.direction)
            t._offerDirection = media.direction  # type: ignore[attr-defined] # noqa: SLF001

            t._set_mid(media.rtp.muxId)  # type: ignore[attr-defined] # noqa: SLF001
            t._set_mline_index(i)  # type: ignore[attr-defined] # noqa: SLF001
