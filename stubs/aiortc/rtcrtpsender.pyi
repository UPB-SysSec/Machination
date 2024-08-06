from _typeshed import Incomplete

from . import clock as clock
from . import rtp as rtp
from .codecs import get_capabilities as get_capabilities
from .codecs import get_encoder as get_encoder
from .codecs import is_rtx as is_rtx
from .codecs.base import Encoder as Encoder
from .exceptions import InvalidStateError as InvalidStateError
from .mediastreams import MediaStreamError as MediaStreamError
from .mediastreams import MediaStreamTrack as MediaStreamTrack
from .rtcdtlstransport import RTCDtlsTransport
from .rtcrtpparameters import RTCRtpCapabilities
from .rtcrtpparameters import RTCRtpCodecParameters as RTCRtpCodecParameters
from .rtcrtpparameters import RTCRtpSendParameters as RTCRtpSendParameters
from .rtp import RTCP_PSFB_APP as RTCP_PSFB_APP
from .rtp import RTCP_PSFB_PLI as RTCP_PSFB_PLI
from .rtp import RTCP_RTPFB_NACK as RTCP_RTPFB_NACK
from .rtp import RTP_HISTORY_SIZE as RTP_HISTORY_SIZE
from .rtp import AnyRtcpPacket as AnyRtcpPacket
from .rtp import RtcpByePacket as RtcpByePacket
from .rtp import RtcpPsfbPacket as RtcpPsfbPacket
from .rtp import RtcpRrPacket as RtcpRrPacket
from .rtp import RtcpRtpfbPacket as RtcpRtpfbPacket
from .rtp import RtcpSdesPacket as RtcpSdesPacket
from .rtp import RtcpSenderInfo as RtcpSenderInfo
from .rtp import RtcpSourceInfo as RtcpSourceInfo
from .rtp import RtcpSrPacket as RtcpSrPacket
from .rtp import RtpPacket as RtpPacket
from .rtp import unpack_remb_fci as unpack_remb_fci
from .rtp import wrap_rtx as wrap_rtx
from .stats import RTCOutboundRtpStreamStats as RTCOutboundRtpStreamStats
from .stats import RTCRemoteInboundRtpStreamStats as RTCRemoteInboundRtpStreamStats
from .stats import RTCStatsReport as RTCStatsReport
from .utils import random16 as random16
from .utils import random32 as random32
from .utils import uint16_add as uint16_add
from .utils import uint32_add as uint32_add

logger: Incomplete
RTT_ALPHA: float

class RTCEncodedFrame:
    payloads: Incomplete
    timestamp: Incomplete
    audio_level: Incomplete
    def __init__(self, payloads: list[bytes], timestamp: int, audio_level: int) -> None: ...

class RTCRtpSender:
    def __init__(self, trackOrKind: MediaStreamTrack | str, transport: RTCDtlsTransport) -> None: ...
    @property
    def kind(self) -> str: ...
    @property
    def track(self) -> MediaStreamTrack: ...
    @property
    def transport(self) -> RTCDtlsTransport: ...
    @classmethod
    def getCapabilities(self, kind: str) -> RTCRtpCapabilities: ...
    async def getStats(self) -> RTCStatsReport: ...
    def replaceTrack(self, track: MediaStreamTrack | None) -> None: ...
    def setTransport(self, transport: RTCDtlsTransport) -> None: ...
    async def send(self, parameters: RTCRtpSendParameters) -> None: ...
    async def stop(self) -> None: ...
