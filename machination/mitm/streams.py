from __future__ import annotations

import logging
from typing import TYPE_CHECKING, cast

from aiortc import RTCPeerConnection, RTCRtpSender, RTCRtpTransceiver
from aiortc.codecs import is_rtx
from aiortc.mediastreams import MediaStreamTrack
from aiortc.rtcpeerconnection import CODECS, find_common_codecs

from machination.media.placeholder import make_placeholder_loop
from machination.misc.data import zip_right
from machination.mitm.sdp import direction_sending, extract_msid, random_msid, sdp_parse

if TYPE_CHECKING:
    from aiortc.sdp import MediaDescription, SessionDescription


def set_track_id(track_or_sender: MediaStreamTrack | RTCRtpSender, track_id: str) -> MediaStreamTrack:
    """Overwrite the track id of the given track or sender."""
    if isinstance(track_or_sender, MediaStreamTrack):
        track = track_or_sender
    elif isinstance(track_or_sender, RTCRtpSender):
        track_or_sender._track_id = track_id  # type: ignore[attr-defined] # noqa: SLF001
        track = track_or_sender.track

    track._id = track_id  # type: ignore[attr-defined] # noqa: SLF001
    return track


def set_stream_id(sender: RTCRtpSender, stream_id: str) -> RTCRtpSender:
    """Overwrite the stream id of the given sender."""

    sender._stream_id = stream_id  # type: ignore[attr-defined] # noqa: SLF001
    return sender


def get_track_id(track: MediaStreamTrack) -> str:
    """Returns the track id of the given track."""
    return cast(str, track._id)  # type: ignore[attr-defined] # noqa: SLF001


def get_stream_id(sender: RTCRtpSender) -> str:
    """Returns the stream id of the given RTCRtpSender."""
    return cast(str, sender._stream_id)  # type: ignore[attr-defined] # noqa: SLF001


def get_sending_msid(sender: RTCRtpSender) -> str:
    """Returns the msid associated with the sending side of the given RTCRtpSender."""
    return get_stream_id(sender) + " " + get_track_id(sender.track)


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

    if msid_appdata is not None:
        set_track_id(track, msid_appdata)

    logging.info('Adding new track (with modified msid): %s, "%s"', track, msid)
    sender = pc.addTrack(track)
    set_stream_id(sender, msid_id)

    return track


def add_transciever_with_msid(
    pc: RTCPeerConnection,
    direction: str,
    kind: str | None = None,
    msid: str | None = None,
    track: MediaStreamTrack | None = None,
) -> RTCRtpTransceiver:
    """Add a new transciever to the given peer connection, overwriting its msid as specified.

    In contrast to RTCPeerConnection.addTrack, this also adds a new transciever entry if there is a recvonly stream that could accomodate this media type. If the given msid is None, generate a random new msid to assign to the track."""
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
        if direction not in ("sendrecv", "sendonly"):
            raise ValueError

        if msid_appdata is not None:
            set_track_id(track, msid_appdata)

    logging.info('Adding new transciever (with modified msid): %s, "%s"', track, msid)
    transceiver: RTCRtpTransceiver = pc._RTCPeerConnection__createTransceiver(  # type: ignore[attr-defined] # noqa: SLF001
        direction=direction, kind=kind, sender_track=track
    )
    if transceiver.direction is None:
        raise ValueError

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
    if msid is None:
        if t.sender.track is not None:
            msid = get_sending_msid(t.sender)
        else:
            logging.info("Track without msid, generating a random msid.")
            msid = random_msid()

    msid_id, msid_appdata = split_msid(msid)

    logging.info('Replacing transciever\'s sending track (with modified msid): %s, %s, "%s"', t, track, msid)
    t.sender.replaceTrack(track)

    if track is None:
        # Keep aiortc from randomizing the sending msid, in case there are future replacements.
        t.sender._track_id = msid_appdata  # type: ignore[attr-defined] # noqa: SLF001
    elif msid_appdata is not None:
        set_track_id(track, msid_appdata)
    set_stream_id(t.sender, msid_id)


def ensure_sctp_transport(pc: RTCPeerConnection) -> None:
    """Ensure that the given peer connection has an SCTP transport and will offer to transfer application data."""
    if pc._RTCPeerConnection__sctp is None:  # type: ignore[attr-defined] # noqa: SLF001
        pc._RTCPeerConnection__createSctpTransport()  # type: ignore[attr-defined] # noqa: SLF001


def copy_ssrc(target: RTCRtpTransceiver, ssrc_media: MediaDescription) -> None:
    """Copy the SSRC form the given media entry onto the target transciever."""
    if not direction_sending(ssrc_media.direction or "sendrecv"):
        logging.warning("Not copying SSRC for non-sending stream")
        return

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


def ensure_transceiver_match(transceiver: RTCRtpTransceiver, media: MediaDescription) -> None:
    """Ensure that the given transceiver matches the given media description.

    This adjusts the transceiver's msid, codecs, and direction as needed and may add sending tracks to it."""

    if media.msid is not None:
        msid_id, msid_appdata = split_msid(media.msid)
        set_stream_id(transceiver.sender, msid_id)

        track = transceiver.sender.track
        if track is not None and msid_appdata is not None:
            set_track_id(track, msid_appdata)
            transceiver.sender._track_id = msid_appdata  # type: ignore[attr-defined] # noqa: SLF001
    else:
        msid_id, msid_appdata = None, None

    # find_common_codecs takes the payload type from the "remote" codec, making it consistent with the desired media.
    transceiver._codecs = find_common_codecs(CODECS[media.kind], media.rtp.codecs)  # type: ignore[attr-defined] # noqa: SLF001
    transceiver._pin_codecs = True  # type: ignore[attr-defined] # noqa: SLF001
    transceiver._pin_extensions = True  # type: ignore[attr-defined] # noqa: SLF001

    copy_ssrc(transceiver, media)

    transceiver._offerDirection = media.direction  # type: ignore[attr-defined] # noqa: SLF001

    if direction_sending(media.direction or "sendrecv") and not transceiver.sender.track:
        track = make_placeholder_loop(kind=media.kind)
        if msid_appdata is not None:
            set_track_id(track, msid_appdata)

        logging.info('Replacing transciever sending track: %s, %s, "%s"', transceiver, track, media.msid)
        transceiver.sender.replaceTrack(track)

    if not direction_sending(media.direction or "sendrecv") and transceiver.sender.track:
        # Remove the track, keeping the previous msid.
        track_id = transceiver.sender._track_id  # type: ignore[attr-defined] # noqa: SLF001
        transceiver.sender.replaceTrack(None)
        transceiver.sender._track_id = track_id  # type: ignore[attr-defined] # noqa: SLF001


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

        if not media.msid:
            # Try extracting the msid from SSRC entries
            media.msid = extract_msid(media)

        if local_media is not None:
            # We already have a local media entry; update its transciever if necessary.

            if local_media.kind != media.kind:
                msg = "Got inconsistent media description"
                raise ValueError(msg)

            if local_media.direction == media.direction:
                logging.info("Media entries look identical, continuing with next entry")
                continue

            t = find_transciever(target, i)
            # This takes the payload type from the "remote" codec, making it consistent with the desired media.
            t._codecs = find_common_codecs(CODECS[media.kind], media.rtp.codecs)  # type: ignore[attr-defined] # noqa: SLF001
            t._pin_codecs = True  # type: ignore[attr-defined] # noqa: SLF001
            t._pin_extensions = True  # type: ignore[attr-defined] # noqa: SLF001

            copy_ssrc(t, media)

            t._offerDirection = media.direction  # type: ignore[attr-defined] # noqa: SLF001

            logging.info("Switching existing media direction (%s -> %s):", local_media.direction, media.direction)

            local_sending = direction_sending(local_media.direction or "sendrecv")
            remote_sending = direction_sending(media.direction)
            if local_sending and not remote_sending:
                track_id = t.sender._track_id  # type: ignore[attr-defined] # noqa: SLF001

                t.sender.replaceTrack(None)
                t.sender._track_id = track_id  # type: ignore[attr-defined] # noqa: SLF001
            if not local_sending and remote_sending:
                track = make_placeholder_loop(kind=media.kind)
                replace_track_with_msid(t, track, msid=media.msid)

            # Always update transciever direction
            t.direction = media.direction

        elif media.direction in ("sendonly", "sendrecv"):
            # There is no local media entry; add a new track for it.
            if sdp.type == "answer":
                # The transciever already exists, we only need to adjust its parameters
                t = find_transciever(target, i)
                ensure_transceiver_match(t, media)
                t._set_mid(media.rtp.muxId)  # type: ignore[attr-defined] # noqa: SLF001
                t._set_mline_index(i)  # type: ignore[attr-defined] # noqa: SLF001
                t._offerDirection = media.direction  # type: ignore[attr-defined] # noqa: SLF001
                continue

            track = make_placeholder_loop(kind=media.kind)
            t = add_transciever_with_msid(target, media.direction, msid=media.msid, track=track)
            t._codecs = find_common_codecs(CODECS[media.kind], media.rtp.codecs)  # type: ignore[attr-defined] # noqa: SLF001
            t._pin_codecs = True  # type: ignore[attr-defined] # noqa: SLF001
            t._pin_extensions = True  # type: ignore[attr-defined] # noqa: SLF001
            copy_ssrc(t, media)

            t._offerDirection = media.direction  # type: ignore[attr-defined] # noqa: SLF001

        elif media.direction == "recvonly":
            # No local media entry, add a recvonly stream.

            if media.msid is not None:
                raise NotImplementedError

            if sdp.type == "answer":
                # The transciever already exists, we only need to adjust its parameters
                t = find_transciever(target, i)
                ensure_transceiver_match(t, media)
                t._set_mid(media.rtp.muxId)  # type: ignore[attr-defined] # noqa: SLF001
                t._set_mline_index(i)  # type: ignore[attr-defined] # noqa: SLF001
                t._offerDirection = media.direction  # type: ignore[attr-defined] # noqa: SLF001
                t._set_mid(media.rtp.muxId)  # type: ignore[attr-defined] # noqa: SLF001
                t._set_mline_index(i)  # type: ignore[attr-defined] # noqa: SLF001
                continue

            t = target.addTransceiver(trackOrKind=media.kind, direction=media.direction)
            t._codecs = find_common_codecs(CODECS[media.kind], media.rtp.codecs)  # type: ignore[attr-defined] # noqa: SLF001
            t._pin_codecs = True  # type: ignore[attr-defined] # noqa: SLF001
            t._pin_extensions = True  # type: ignore[attr-defined] # noqa: SLF001
            copy_ssrc(t, media)

            t._offerDirection = media.direction  # type: ignore[attr-defined] # noqa: SLF001

        elif media.direction == "inactive":
            raise NotImplementedError
        else:
            raise ValueError
