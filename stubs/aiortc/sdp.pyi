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
    PROFILE_CONSTRAINED_BASELINE = 0
    PROFILE_BASELINE = 1
    PROFILE_MAIN = 2
    PROFILE_CONSTRAINED_HIGH = 3
    PROFILE_HIGH = 4
    PROFILE_PREDICTIVE_HIGH_444 = 5

class H264Level(enum.IntEnum):
    LEVEL1_B = -1
    LEVEL1 = 10
    LEVEL1_1 = 11
    LEVEL1_2 = 12
    LEVEL1_3 = 13
    LEVEL2 = 20
    LEVEL2_1 = 21
    LEVEL2_2 = 22
    LEVEL3 = 30
    LEVEL3_1 = 31
    LEVEL3_2 = 32
    LEVEL4 = 40
    LEVEL4_1 = 41
    LEVEL4_2 = 42
    LEVEL5 = 50
    LEVEL5_1 = 51
    LEVEL5_2 = 52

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
