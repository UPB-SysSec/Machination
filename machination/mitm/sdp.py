from __future__ import annotations

import logging
import uuid
from typing import TYPE_CHECKING, TypeVar

from aiortc.sdp import SessionDescription

if TYPE_CHECKING:
    from aiortc.rtcpeerconnection import RTCSessionDescription


def random_msid() -> str:
    """Generate a random valid msid that does not collide with existing streams."""
    return f"{uuid.uuid4()} {uuid.uuid4()}"


DIRECTIONS = ["inactive", "sendonly", "recvonly", "sendrecv"]

OPPOSITE_DIRECTION = {"inactive": "inactive", "sendrecv": "sendrecv", "recvonly": "sendonly", "sendonly": "recvonly"}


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
    # check the number of media section matches; from the sanity check in RTCPeerConnection.__validate_description()
    offer_media = [(media.kind, media.rtp.muxId) for media in offer.media]
    answer_media = [(media.kind, media.rtp.muxId) for media in answer.media]
    if answer_media != offer_media:
        msg = "Media sections in answer do not match offer"
        raise ValueError(msg)


def check_sdp_consistency(left: SessionDescription | str, right: SessionDescription | str) -> None:
    """Check whether the media in the given SDP descriptions are consistent."""

    T = TypeVar("T", bound=int | str | None)

    def fail_neq(msg: str, a: T, b: T, extra_info: str | None = None) -> None:
        if a != b:
            msg = f"{msg}: {a!r} != {b!r}"
            if extra_info is not None:
                msg += f" ({extra_info})"
            raise ValueError(msg)

    if isinstance(left, str):
        left = SessionDescription.parse(left)
    if isinstance(right, str):
        right = SessionDescription.parse(right)

    def media_info(sdp: SessionDescription) -> str:
        return str([(m.kind, m.direction) for m in sdp.media])

    logging.info("%s, %s", media_info(left), media_info(right))
    fail_neq("Inconsistent media count", len(left.media), len(right.media))

    for i, (m_l, m_r) in enumerate(zip(left.media, right.media)):
        fail_neq(f"Inconsistent media kinds at index {i}", m_l.kind, m_r.kind)
        # fail_neq(f"Inconsistent media direction at index {i}", m_l.direction, m_r.direction)

        fail_neq(f"Inconsistent media muxId at index {i}", m_l.rtp.muxId, m_r.rtp.muxId)
        # Should msid values be identical in all cases?
        # fail_neq(f"Inconsistent msid at index {i}", m_l.msid, m_r.rtp.msid)
