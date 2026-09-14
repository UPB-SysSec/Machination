from __future__ import annotations

import logging
from typing import Callable, cast

from aiortc import RTCPeerConnection, RTCRtpSender, RTCRtpTransceiver
from aiortc.codecs import is_rtx
from aiortc.mediastreams import MediaStreamTrack
from aiortc.rtcpeerconnection import CODECS, find_common_codecs
from aiortc.sdp import MediaDescription, SessionDescription

from machination.media.tracks import AnimatedColorVideoStreamTrack, MarkableAudioStreamTrack, MarkableVideoStreamTrack
from machination.misc.data import zip_right
from machination.mitm.sdp import direction_sending, extract_msid, sdp_parse

SdpModification = Callable[[SessionDescription], SessionDescription]
TrackProvider = Callable[[MediaDescription], MediaStreamTrack]

continue_sending_on_renegotiation = True
pin_extensions = True


def interactive_track_provider(media: MediaDescription) -> MediaStreamTrack:
    """Create an media stream of the appropriate kind for manual checks."""
    if media.kind == "audio":
        return MarkableAudioStreamTrack()
    if media.kind == "video":
        return AnimatedColorVideoStreamTrack()
    raise ValueError


def markable_track_provider(media: MediaDescription) -> MediaStreamTrack:
    """Create a markable media stream of the appropriate kind."""
    if media.kind == "audio":
        return MarkableAudioStreamTrack()
    if media.kind == "video":
        return MarkableVideoStreamTrack()
    raise ValueError


def set_track_id(track_or_sender: MediaStreamTrack | RTCRtpSender, track_id: str) -> None:
    """Overwrite the track id of the given track or sender."""
    if isinstance(track_or_sender, MediaStreamTrack):
        track = track_or_sender
        track._id = track_id  # type: ignore[attr-defined] # noqa: SLF001
    elif isinstance(track_or_sender, RTCRtpSender):
        track_or_sender._track_id = track_id  # type: ignore[attr-defined] # noqa: SLF001

        track = track_or_sender.track
        if track is not None:
            track._id = track_id  # type: ignore[attr-defined] # noqa: SLF001


def set_stream_id(sender: RTCRtpSender, stream_id: str) -> RTCRtpSender:
    """Overwrite the stream id of the given sender."""

    sender._stream_id = stream_id  # type: ignore[attr-defined] # noqa: SLF001
    return sender


def get_track_id(sender: RTCRtpSender) -> str:
    """Returns the track id of the given sender."""
    return cast("str", sender._track_id)  # type: ignore[attr-defined] # noqa: SLF001


def get_stream_id(sender: RTCRtpSender) -> str:
    """Returns the stream id of the given RTCRtpSender."""
    return cast("str", sender._stream_id)  # type: ignore[attr-defined] # noqa: SLF001


def split_msid(msid: str) -> tuple[str, str | None]:
    """Split the given msid into its constituents."""
    msid_parts = msid.split()
    if len(msid_parts) not in (1, 2):
        raise ValueError

    msid_id = msid_parts[0]
    msid_appdata = msid_parts[1] if len(msid_parts) == 2 else None  # noqa: PLR2004

    return msid_id, msid_appdata


def add_transciever_with_msid(
    pc: RTCPeerConnection,
    direction: str,
    kind: str | None = None,
    msid: str | None = None,
    track: MediaStreamTrack | None = None,
) -> RTCRtpTransceiver:
    """Add a new transciever to the given peer connection, overwriting its msid as specified.

    In contrast to RTCPeerConnection.addTrack, this also adds a new transciever entry if there is a recvonly stream that could accomodate this media type. If the given msid is None, try keeping the current msid intact."""
    if msid is None:
        logging.info("Track without msid, keeping msid.")
        msid_id, msid_appdata = None, None
    else:
        msid_id, msid_appdata = split_msid(msid)

    if kind is None and track is not None:
        kind = track.kind
    if kind not in ("audio", "video"):
        raise ValueError

    if track is not None:
        if track.kind != kind:
            raise ValueError
        if not direction_sending(direction):
            raise ValueError

        if msid_appdata is not None:
            set_track_id(track, msid_appdata)

    logging.info('Adding new transciever (with modified msid): %s, "%s"', track, msid)
    transceiver: RTCRtpTransceiver = pc._RTCPeerConnection__createTransceiver(  # type: ignore[attr-defined] # noqa: SLF001
        direction=direction, kind=kind, sender_track=track
    )

    if track is not None and msid_id is not None:
        set_stream_id(transceiver.sender, msid_id)

    return transceiver


def find_transciever(pc: RTCPeerConnection, mline: int) -> RTCRtpTransceiver:
    """Return the transciever at the given mline index."""
    transciever: RTCRtpTransceiver | None = pc._RTCPeerConnection__getTransceiverByMLineIndex(mline)  # type: ignore[attr-defined] # noqa: SLF001

    if transciever is None:
        raise ValueError
    return transciever


def replace_track_with_msid(t: RTCRtpTransceiver, track: MediaStreamTrack | None, msid: str | None) -> None:
    """Replace the transciever's track, overwriting its msid as specified.

    If the given msid is None, keep the msid of the previous track."""

    if msid is not None:
        msid_id, msid_appdata = split_msid(msid)
    elif t.sender.track is not None:
        msid_id, msid_appdata = get_stream_id(t.sender), get_track_id(t.sender)
    else:
        msid_id, msid_appdata = None, None

    logging.info('Replacing transciever sending track (with modified msid): %s, %s, "%s"', t, track, msid)
    t.sender.replaceTrack(track)

    if msid_appdata is not None:
        # Also keeps aiortc from randomizing the sending msid when the track is removed.
        set_track_id(t.sender, msid_appdata)
    if msid_id is not None:
        set_stream_id(t.sender, msid_id)


def remove_sending_track(transceiver: RTCRtpTransceiver, track_id: str | None = None) -> None:
    """Remove the given transciever's sending track, keeping the msid intact."""
    orig_track_id = get_track_id(transceiver.sender)
    transceiver.sender.replaceTrack(None)
    set_track_id(transceiver.sender, track_id if track_id is not None else orig_track_id)


def ensure_sctp_transport(pc: RTCPeerConnection) -> None:
    """Ensure that the given peer connection has an SCTP transport and will offer to transfer application data."""
    if pc._RTCPeerConnection__sctp is None:  # type: ignore[attr-defined] # noqa: SLF001
        pc._RTCPeerConnection__createSctpTransport()  # type: ignore[attr-defined] # noqa: SLF001


def copy_ssrc(target: RTCRtpTransceiver, ssrc_media: MediaDescription) -> None:
    """Copy the SSRC form the given media entry onto the target transciever."""

    if len(ssrc_media.ssrc) == 0:
        logging.warning(
            "No original SSRC to copy for transciever: %s, %s, %s", ssrc_media.kind, ssrc_media.direction, target
        )
        return

    target.sender._ssrc = ssrc_media.ssrc[0].ssrc  # type: ignore[attr-defined] # noqa: SLF001

    if len(ssrc_media.ssrc) > 1:
        if not any(map(is_rtx, target._codecs)):  # type: ignore[attr-defined] # noqa: SLF001
            msg = "Multiple SSRC present, but no RTX codecs configured."
            raise ValueError(msg)

        target.sender._rtx_ssrc = ssrc_media.ssrc[1].ssrc  # type: ignore[attr-defined] # noqa: SLF001


def ensure_transceiver_match(
    transceiver: RTCRtpTransceiver, media: MediaDescription, track_provider: TrackProvider
) -> None:
    """Ensure that the given transceiver matches the given media description.

    This adjusts the transceiver's msid, codecs, and direction as needed and may add sending tracks to it."""

    if media.msid is not None:
        msid_id, msid_appdata = split_msid(media.msid)
        set_stream_id(transceiver.sender, msid_id)
        if msid_appdata is not None:
            set_track_id(transceiver.sender, msid_appdata)
    else:
        msid_id, msid_appdata = None, None

    # find_common_codecs takes the payload type from the "remote" codec, making it consistent with the desired media.
    transceiver._codecs = find_common_codecs(CODECS[media.kind], media.rtp.codecs)  # type: ignore[attr-defined] # noqa: SLF001
    transceiver._pin_codecs = True  # type: ignore[attr-defined] # noqa: SLF001
    transceiver._pin_extensions = pin_extensions  # type: ignore[attr-defined] # noqa: SLF001

    copy_ssrc(transceiver, media)

    transceiver._offerDirection = media.direction  # type: ignore[attr-defined] # noqa: SLF001

    should_send = direction_sending(media.direction or "sendrecv")
    current_track = transceiver.sender.track is not None
    if should_send and not current_track:
        track = track_provider(media)

        # The answer option previously did not change the msid_id (stream id) component. After unification, it now does.
        logging.info('Replacing transciever sending track: %s, %s, "%s"', transceiver, track, media.msid)
        replace_track_with_msid(transceiver, track, media.msid)
    if not should_send and current_track and not continue_sending_on_renegotiation:
        remove_sending_track(transceiver, track_id=msid_appdata)
    transceiver.direction = media.direction or "sendrecv"


async def ensure_tracks(target: RTCPeerConnection, sdp: SessionDescription, track_provider: TrackProvider) -> None:
    """Ensure that all tracks from the given offer or answer are present in the target peer connection.

    This adds placeholder tracks (may be replaced by relay tracks) to the target for all media entries that are
    missing in the target peer connection."""

    if sdp.type is None:
        raise ValueError
    if sdp.type not in ("offer", "answer"):
        raise ValueError

    if target.localDescription is not None:
        local_sdp = sdp_parse(target.localDescription)
        local_media_list = local_sdp.media
    else:
        local_media_list = []

    logging.info("Harmonizing target with SDP: %s media entries", len(sdp.media))
    logging.debug(
        "Existing transceivers: %s",
        [(t.kind, t.direction, f"{t.sender._stream_id} {t.sender._track_id}") for t in target.getTransceivers()],  # type: ignore[attr-defined] # noqa: SLF001
    )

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
        if media.direction not in ("sendonly", "sendrecv", "recvonly", "inactive"):
            raise ValueError

        if not media.msid:
            # Try extracting the msid from SSRC entries
            media.msid = extract_msid(media)
        if not direction_sending(media.direction) and media.msid is not None:
            logging.warning("Ignoring msid for non-sending track.")

        if local_media is not None and local_media.kind != media.kind:
            msg = "Got inconsistent media description"
            raise ValueError(msg)

        if local_media is not None and local_media.direction == media.direction:
            logging.info("Media entries look identical, continuing with next entry")
            continue

        if local_media is not None or sdp.type == "answer":
            t = find_transciever(target, i)
        else:
            # Creating an offer with new entries, need to add a new transciever
            t = add_transciever_with_msid(
                target,
                media.direction,
                kind=media.kind,
                msid=media.msid,
                track=track_provider(media) if direction_sending(media.direction) else None,
            )

        ensure_transceiver_match(t, media, track_provider)

        if local_media is None and sdp.type == "answer":
            t._set_mid(media.rtp.muxId)  # type: ignore[attr-defined] # noqa: SLF001
            t._set_mline_index(i)  # type: ignore[attr-defined] # noqa: SLF001
