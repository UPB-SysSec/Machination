import enum
from dataclasses import dataclass

from _typeshed import Incomplete

from . import rtp as rtp
from .rtcdtlstransport import RTCDtlsFingerprint as RTCDtlsFingerprint
from .rtcdtlstransport import RTCDtlsParameters as RTCDtlsParameters
from .rtcicetransport import RTCIceCandidate as RTCIceCandidate
from .rtcicetransport import RTCIceParameters as RTCIceParameters
from .rtcrtpparameters import ParametersDict as ParametersDict
from .rtcrtpparameters import RTCRtcpFeedback as RTCRtcpFeedback
from .rtcrtpparameters import RTCRtpCodecParameters as RTCRtpCodecParameters
from .rtcrtpparameters import RTCRtpHeaderExtensionParameters as RTCRtpHeaderExtensionParameters
from .rtcrtpparameters import RTCRtpParameters as RTCRtpParameters
from .rtcsctptransport import RTCSctpCapabilities as RTCSctpCapabilities

DIRECTIONS: list[str]
DTLS_ROLE_SETUP: dict[str, str]
DTLS_SETUP_ROLE: dict[str, str]
FMTP_INT_PARAMETERS: list[str]

class BitPattern:
    def __init__(self, v: str) -> None: ...
    def matches(self, v: int) -> bool: ...

class H264Profile(enum.Enum):
    PROFILE_CONSTRAINED_BASELINE: int
    PROFILE_BASELINE: int
    PROFILE_MAIN: int
    PROFILE_CONSTRAINED_HIGH: int
    PROFILE_HIGH: int
    PROFILE_PREDICTIVE_HIGH_444: int

class H264Level(enum.IntEnum):
    LEVEL1_B: int
    LEVEL1: int
    LEVEL1_1: int
    LEVEL1_2: int
    LEVEL1_3: int
    LEVEL2: int
    LEVEL2_1: int
    LEVEL2_2: int
    LEVEL3: int
    LEVEL3_1: int
    LEVEL3_2: int
    LEVEL4: int
    LEVEL4_1: int
    LEVEL4_2: int
    LEVEL5: int
    LEVEL5_1: int
    LEVEL5_2: int

H264_PROFILE_PATTERNS: list[Incomplete]

def candidate_from_sdp(sdp: str) -> RTCIceCandidate: ...
def candidate_to_sdp(candidate: RTCIceCandidate) -> str: ...
def grouplines(sdp: str) -> tuple[list[str], list[list[str]]]: ...
def ipaddress_from_sdp(sdp: str) -> str: ...
def ipaddress_to_sdp(addr: str) -> str: ...
def parameters_from_sdp(sdp: str) -> ParametersDict: ...
def parameters_to_sdp(parameters: ParametersDict) -> str: ...
def parse_attr(line: str) -> tuple[str, str | None]: ...
def parse_h264_profile_level_id(profile_str: str) -> tuple[H264Profile, H264Level]: ...
@dataclass
class GroupDescription:
    semantic: str
    items: list[int | str]
    def __init__(self, semantic: str, items: list[int | str]) -> None: ...

def parse_group(dest: list[GroupDescription], value: str, type: type = ...) -> None: ...
@dataclass
class SsrcDescription:
    ssrc: int
    cname: str | None = ...
    msid: str | None = ...
    mslabel: str | None = ...
    label: str | None = ...
    def __init__(
        self,
        ssrc: int,
        cname: str | None = ...,
        msid: str | None = ...,
        mslabel: str | None = ...,
        label: str | None = ...,
    ) -> None: ...

SSRC_INFO_ATTRS: list[str]

class MediaDescription:
    kind: str
    port: int
    host: str | None
    profile: str
    direction: str | None
    msid: str | None
    rtcp_port: int | None
    rtcp_host: str | None
    rtcp_mux: bool
    ssrc: list[SsrcDescription]
    ssrc_group: list[GroupDescription]
    fmt: list[Incomplete]
    rtp: RTCRtpParameters
    sctpCapabilities: RTCSctpCapabilities | None
    sctpmap: dict[int, str]
    sctp_port: int | None
    dtls: RTCDtlsParameters
    ice: RTCIceParameters
    ice_candidates: list[RTCIceCandidate]
    ice_candidates_complete: bool
    ice_options: str | None
    def __init__(self, kind: str, port: int, profile: str, fmt: list[Incomplete]) -> None: ...

class SessionDescription:
    version: int
    origin: str | None
    name: str
    time: str
    host: str | None
    group: list[GroupDescription]
    msid_semantic: list[GroupDescription]
    media: list[MediaDescription]
    type: str | None
    def __init__(self) -> None: ...
    @classmethod
    def parse(cls, sdp: str) -> SessionDescription: ...
    def webrtc_track_id(self, media: MediaDescription) -> str | None: ...
