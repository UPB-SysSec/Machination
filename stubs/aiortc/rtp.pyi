from dataclasses import dataclass
from typing import Any

import typing_extensions
from _typeshed import Incomplete
from av import AudioFrame as AudioFrame

from .rtcrtpparameters import RTCRtpParameters as RTCRtpParameters

RTP_HISTORY_SIZE: int
FORBIDDEN_PAYLOAD_TYPES: Incomplete
DYNAMIC_PAYLOAD_TYPES: Incomplete
RTP_HEADER_LENGTH: int
RTCP_HEADER_LENGTH: int
PACKETS_LOST_MIN: Incomplete
PACKETS_LOST_MAX: Incomplete
RTCP_SR: int
RTCP_RR: int
RTCP_SDES: int
RTCP_BYE: int
RTCP_RTPFB: int
RTCP_PSFB: int
RTCP_RTPFB_NACK: int
RTCP_PSFB_PLI: int
RTCP_PSFB_SLI: int
RTCP_PSFB_RPSI: int
RTCP_PSFB_APP: int

@dataclass
class HeaderExtensions:
    abs_send_time: int | None = ...
    audio_level: Any = ...
    mid: Any = ...
    repaired_rtp_stream_id: Any = ...
    rtp_stream_id: Any = ...
    transmission_offset: int | None = ...
    transport_sequence_number: int | None = ...
    def __init__(
        self,
        abs_send_time: int | None = ...,
        audio_level: Any = ...,
        mid: Any = ...,
        repaired_rtp_stream_id: Any = ...,
        rtp_stream_id: Any = ...,
        transmission_offset: int | None = ...,
        transport_sequence_number: int | None = ...,
    ) -> None: ...

class HeaderExtensionsMap:
    def __init__(self) -> None: ...
    def configure(self, parameters: RTCRtpParameters) -> None: ...
    def get(self, extension_profile: int, extension_value: bytes) -> HeaderExtensions: ...
    def set(self, values: HeaderExtensions) -> tuple[int, bytes]: ...

def clamp_packets_lost(count: int) -> int: ...
def pack_packets_lost(count: int) -> bytes: ...
def unpack_packets_lost(d: bytes) -> int: ...
def pack_rtcp_packet(packet_type: int, count: int, payload: bytes) -> bytes: ...
def pack_remb_fci(bitrate: int, ssrcs: list[int]) -> bytes: ...
def unpack_remb_fci(data: bytes) -> tuple[int, list[int]]: ...
def is_rtcp(msg: bytes) -> bool: ...
def padl(length: int) -> int: ...
def unpack_header_extensions(extension_profile: int, extension_value: bytes) -> list[tuple[int, bytes]]: ...
def pack_header_extensions(
    extensions: list[tuple[int, bytes]],
) -> tuple[int, bytes]: ...
def compute_audio_level_dbov(frame: AudioFrame) -> int: ...
@dataclass
class RtcpReceiverInfo:
    ssrc: int
    fraction_lost: int
    packets_lost: int
    highest_sequence: int
    jitter: int
    lsr: int
    dlsr: int
    def __bytes__(self) -> bytes: ...
    @classmethod
    def parse(cls, data: bytes) -> RtcpReceiverInfo: ...
    def __init__(
        self,
        ssrc: int,
        fraction_lost: int,
        packets_lost: int,
        highest_sequence: int,
        jitter: int,
        lsr: int,
        dlsr: int,
    ) -> None: ...

@dataclass
class RtcpSenderInfo:
    ntp_timestamp: int
    rtp_timestamp: int
    packet_count: int
    octet_count: int
    def __bytes__(self) -> bytes: ...
    @classmethod
    def parse(cls: Incomplete, data: bytes) -> RtcpSenderInfo: ...
    def __init__(
        self,
        ntp_timestamp: int,
        rtp_timestamp: int,
        packet_count: int,
        octet_count: int,
    ) -> None: ...

@dataclass
class RtcpSourceInfo:
    ssrc: int
    items: list[tuple[Any, bytes]]
    def __init__(self, ssrc: int, items: list[tuple[Any, bytes]]) -> None: ...

@dataclass
class RtcpByePacket:
    sources: list[int]
    def __bytes__(self) -> bytes: ...
    @classmethod
    def parse(cls, data: bytes, count: int) -> RtcpByePacket: ...
    def __init__(self, sources: list[int]) -> None: ...

@dataclass
class RtcpPsfbPacket:
    fmt: int
    ssrc: int
    media_ssrc: int
    fci: bytes = ...
    def __bytes__(self) -> bytes: ...
    @classmethod
    def parse(cls, data: bytes, fmt: int) -> RtcpPsfbPacket: ...
    def __init__(self, fmt: int, ssrc: int, media_ssrc: int, fci: bytes = ...) -> None: ...

@dataclass
class RtcpRrPacket:
    ssrc: int
    reports: list[RtcpReceiverInfo] = ...
    def __bytes__(self) -> bytes: ...
    @classmethod
    def parse(cls, data: bytes, count: int) -> RtcpRrPacket: ...
    def __init__(self, ssrc: int, reports: list[RtcpReceiverInfo] = ...) -> None: ...

@dataclass
class RtcpRtpfbPacket:
    fmt: int
    ssrc: int
    media_ssrc: int
    lost: list[int] = ...
    def __bytes__(self) -> bytes: ...
    @classmethod
    def parse(cls, data: bytes, fmt: int) -> RtcpRtpfbPacket: ...
    def __init__(self, fmt: int, ssrc: int, media_ssrc: int, lost: list[int] = ...) -> None: ...

@dataclass
class RtcpSdesPacket:
    chunks: list[RtcpSourceInfo] = ...
    def __bytes__(self) -> bytes: ...
    @classmethod
    def parse(cls, data: bytes, count: int) -> RtcpSdesPacket: ...
    def __init__(self, chunks: list[RtcpSourceInfo] = ...) -> None: ...

@dataclass
class RtcpSrPacket:
    ssrc: int
    sender_info: RtcpSenderInfo
    reports: list[RtcpReceiverInfo] = ...
    def __bytes__(self) -> bytes: ...
    @classmethod
    def parse(cls, data: bytes, count: int) -> RtcpSrPacket: ...
    def __init__(self, ssrc: int, sender_info: RtcpSenderInfo, reports: list[RtcpReceiverInfo] = ...) -> None: ...

AnyRtcpPacket: typing_extensions.TypeAlias = (
    RtcpByePacket | RtcpPsfbPacket | RtcpRrPacket | RtcpRtpfbPacket | RtcpSdesPacket | RtcpSrPacket
)

class RtcpPacket:
    @classmethod
    def parse(cls, data: bytes) -> list[AnyRtcpPacket]: ...

class RtpPacket:
    version: int
    marker: Incomplete
    payload_type: Incomplete
    sequence_number: Incomplete
    timestamp: Incomplete
    ssrc: Incomplete
    csrc: Incomplete
    extensions: Incomplete
    payload: Incomplete
    padding_size: int
    def __init__(
        self,
        payload_type: int = 0,
        marker: int = 0,
        sequence_number: int = 0,
        timestamp: int = 0,
        ssrc: int = 0,
        payload: bytes = b"",
    ) -> None: ...
    @classmethod
    def parse(cls, data: bytes, extensions_map: Incomplete = ...) -> RtpPacket: ...
    def serialize(self, extensions_map: Incomplete = ...) -> bytes: ...

def unwrap_rtx(rtx: RtpPacket, payload_type: int, ssrc: int) -> RtpPacket: ...
def wrap_rtx(packet: RtpPacket, payload_type: int, sequence_number: int, ssrc: int) -> RtpPacket: ...
