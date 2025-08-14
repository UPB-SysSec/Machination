from __future__ import annotations

import logging
import uuid
from typing import TYPE_CHECKING, Sequence, TypeVar

from aiortc.codecs import CODECS, is_rtx
from aiortc.sdp import MediaDescription, SessionDescription

if TYPE_CHECKING:
    from aiortc.rtcpeerconnection import RTCSessionDescription


def random_msid() -> str:
    """Generate a random valid msid that does not collide with existing streams."""
    return f"{uuid.uuid4()} {uuid.uuid4()}"


DIRECTIONS = ["inactive", "sendonly", "recvonly", "sendrecv"]

OPPOSITE_DIRECTION = {"inactive": "inactive", "sendrecv": "sendrecv", "recvonly": "sendonly", "sendonly": "recvonly"}

SPLIT_DIRECTIONS = {
    "inactive": (False, False),
    "recvonly": (False, True),
    "sendonly": (True, False),
    "sendrecv": (True, True),
}


def direction_sending(direction: str) -> bool:
    """Returns whether the given direction contains a sending component."""
    return SPLIT_DIRECTIONS[direction][0]


def direction_receiving(direction: str) -> bool:
    """Returns whether the given direction contains a receiving component."""
    return SPLIT_DIRECTIONS[direction][1]


def sdp_parse(sdp: RTCSessionDescription) -> SessionDescription:
    """Parse the given SDP description, adding its kind into the object."""
    sdp_object = SessionDescription.parse(sdp.sdp)
    sdp_object.type = sdp.type
    return sdp_object


def reverse_direction(direction: str) -> str:
    """Safe version of reverse_direction from aiortc.rtcpeerconnection.

    Raises an error when the given direction value is invalid."""

    return OPPOSITE_DIRECTION[direction]


def includes_direction(left: str | None, right: str | None) -> bool:
    """Returns True if the first argument is a broader direction than the second."""
    if right is None or left == "sendrecv":
        return True
    return left == right


def union_direction(left: str | None, right: str | None) -> str:
    """Returns the union of the given directions."""
    return DIRECTIONS[DIRECTIONS.index(left or "inactive") | DIRECTIONS.index(right or "inactive")]


def intersection_direction(left: str | None, right: str | None) -> str:
    """Returns the intersection of the given directions."""
    return DIRECTIONS[DIRECTIONS.index(left or "inactive") & DIRECTIONS.index(right or "inactive")]


def check_description_consistency(left: RTCSessionDescription, right: RTCSessionDescription) -> None:
    """Check whether the media in the given SDP descriptions are consistent."""

    if left.type != right.type:
        raise ValueError
    check_sdp_consistency(left.sdp, right.sdp)


def check_aiortc_answer_consistency(offer: SessionDescription, answer: SessionDescription) -> None:
    """Check whether the media in the given SDP descriptions are consistent."""
    # check the number of media section matches; from the sanity check in RTCPeerConnection.__validate_description()
    offer_media = [(media.kind, media.rtp.muxId) for media in offer.media]
    answer_media = [(media.kind, media.rtp.muxId) for media in answer.media]
    if answer_media != offer_media:
        msg = "Media sections in answer do not match offer"
        raise ValueError(msg)


def extract_msid(media: MediaDescription) -> str | None:
    """Extract a media msid from its msid parameter or SSRC parameters."""
    if media.msid:
        return media.msid
    for ssrc in media.ssrc:
        if ssrc.msid:
            return ssrc.msid
    return None


def media_info(sdp: SessionDescription) -> str:
    """Return a brief description of the media in the given description."""
    return str([(m.kind, m.direction) for m in sdp.media])


def check_sdp_consistency(left: SessionDescription | str, right: SessionDescription | str) -> None:
    """Check whether the media in the given SDP descriptions are consistent."""

    supported_codecs = [c.mimeType for cs in CODECS.values() for c in cs]

    T = TypeVar("T", bound=int | str | Sequence[int | str | None] | None)

    def fail_neq(msg: str, a: T, b: T, extra_info: str | None = None, *, warn_only: bool = False) -> None:
        if a != b:
            msg = f"{msg}: {a!r} != {b!r}"
            if extra_info is not None:
                msg += f" ({extra_info})"
            if warn_only:
                logging.warning(msg)
            else:
                raise ValueError(msg)

    if isinstance(left, str):
        left = SessionDescription.parse(left)
    if isinstance(right, str):
        right = SessionDescription.parse(right)

    logging.info("%s, %s", media_info(left), media_info(right))
    fail_neq("Inconsistent media count", len(left.media), len(right.media))

    for i, (m_l, m_r) in enumerate(zip(left.media, right.media)):
        fail_neq(f"Inconsistent media kinds at index {i}", m_l.kind, m_r.kind)
        fail_neq(f"Inconsistent media direction at index {i}", m_l.direction or "sendrecv", m_r.direction or "sendrecv")

        fail_neq(f"Inconsistent media muxId at index {i}", m_l.rtp.muxId, m_r.rtp.muxId)

        fail_neq(
            "Inconsistent msid (lax)",
            m_l.msid or m_r.msid,
            m_r.msid or m_l.msid,
            warn_only=not direction_sending(m_l.direction or "sendrecv"),
        )
        fail_neq("Inconsistent msid (strict)", m_l.msid, m_r.msid, warn_only=True)

        codecs_l = {c.payloadType: c for c in m_l.rtp.codecs}
        codecs_r = {c.payloadType: c for c in m_r.rtp.codecs}
        if m_l.kind != "application":
            if len(codecs_l) == 0:
                msg = "Need at least one media codec"
                raise ValueError(msg)
            if len(codecs_r) == 0:
                msg = "Need at least one media codec"
                raise ValueError(msg)

            codecs_common = set(codecs_l.keys()).intersection(codecs_r.keys())
            if len(codecs_common) == 0:
                msg = "No common codecs"
                raise ValueError(msg)
            for c in codecs_common:
                fail_neq("Inconsistent codec", codecs_l[c].mimeType, codecs_r[c].mimeType)

        for codec in codecs_r.values():
            if codec.mimeType not in supported_codecs:
                msg = f"offered unsupported codec: {codec.mimeType}"
                raise ValueError(msg)

        fail_neq("payload rtx sanity check", any(map(is_rtx, m_l.rtp.codecs)), any(map(is_rtx, m_r.rtp.codecs)))

        left_ssrc = [ssrc.ssrc for ssrc in m_l.ssrc]
        right_ssrc = [ssrc.ssrc for ssrc in m_r.ssrc]
        # Allow our offers to contain rtx even if the remote does not offer it.
        if len(left_ssrc) == 1:
            right_ssrc = right_ssrc[:1]
        if left_ssrc and right_ssrc:
            fail_neq("Inconsistent ssrc (lax)", left_ssrc, right_ssrc)
