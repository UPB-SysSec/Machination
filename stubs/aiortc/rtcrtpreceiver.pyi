import datetime
from dataclasses import dataclass

from _typeshed import Incomplete
from av.frame import Frame as Frame

from . import clock as clock
from .codecs import depayload as depayload
from .codecs import get_capabilities as get_capabilities
from .codecs import get_decoder as get_decoder
from .codecs import is_rtx as is_rtx
from .exceptions import InvalidStateError as InvalidStateError
from .jitterbuffer import JitterBuffer as JitterBuffer
from .mediastreams import MediaStreamError as MediaStreamError
from .mediastreams import MediaStreamTrack as MediaStreamTrack
from .rate import RemoteBitrateEstimator as RemoteBitrateEstimator
from .rtcdtlstransport import RTCDtlsTransport as RTCDtlsTransport
from .rtcrtpparameters import RTCRtpCapabilities as RTCRtpCapabilities
from .rtcrtpparameters import RTCRtpCodecParameters as RTCRtpCodecParameters
from .rtcrtpparameters import RTCRtpReceiveParameters as RTCRtpReceiveParameters
from .rtp import RTCP_PSFB_APP as RTCP_PSFB_APP
from .rtp import RTCP_PSFB_PLI as RTCP_PSFB_PLI
from .rtp import RTCP_RTPFB_NACK as RTCP_RTPFB_NACK
from .rtp import RTP_HISTORY_SIZE as RTP_HISTORY_SIZE
from .rtp import AnyRtcpPacket as AnyRtcpPacket
from .rtp import RtcpByePacket as RtcpByePacket
from .rtp import RtcpPsfbPacket as RtcpPsfbPacket
from .rtp import RtcpReceiverInfo as RtcpReceiverInfo
from .rtp import RtcpRrPacket as RtcpRrPacket
from .rtp import RtcpRtpfbPacket as RtcpRtpfbPacket
from .rtp import RtcpSrPacket as RtcpSrPacket
from .rtp import RtpPacket as RtpPacket
from .rtp import clamp_packets_lost as clamp_packets_lost
from .rtp import pack_remb_fci as pack_remb_fci
from .rtp import unwrap_rtx as unwrap_rtx
from .stats import RTCInboundRtpStreamStats as RTCInboundRtpStreamStats
from .stats import RTCRemoteOutboundRtpStreamStats as RTCRemoteOutboundRtpStreamStats
from .stats import RTCStatsReport as RTCStatsReport
from .utils import uint16_add as uint16_add
from .utils import uint16_gt as uint16_gt

logger: Incomplete

def decoder_worker(loop: Incomplete, input_q: Incomplete, output_q: Incomplete) -> None: ...

class NackGenerator:
    max_seq: Incomplete
    missing: Incomplete
    def __init__(self) -> None: ...
    def add(self, packet: RtpPacket) -> bool: ...
    def truncate(self) -> None: ...

class StreamStatistics:
    base_seq: Incomplete
    max_seq: Incomplete
    cycles: int
    packets_received: int
    def __init__(self, clockrate: int) -> None: ...
    def add(self, packet: RtpPacket) -> None: ...
    @property
    def fraction_lost(self) -> int: ...
    @property
    def jitter(self) -> int: ...
    @property
    def packets_expected(self) -> int: ...
    @property
    def packets_lost(self) -> int: ...

class RemoteStreamTrack(MediaStreamTrack):
    kind: Incomplete
    def __init__(self, kind: str, id: str | None = None) -> None: ...
    async def recv(self) -> Frame: ...

class TimestampMapper:
    def __init__(self) -> None: ...
    def map(self, timestamp: int) -> int: ...

@dataclass
class RTCRtpContributingSource:
    timestamp: datetime.datetime
    source: int
    def __init__(self, timestamp: datetime.datetime, source: int) -> None: ...

@dataclass
class RTCRtpSynchronizationSource:
    timestamp: datetime.datetime
    source: int
    def __init__(self, timestamp: datetime.datetime, source: int) -> None: ...

class RTCRtpReceiver:
    def __init__(self, kind: str, transport: RTCDtlsTransport) -> None: ...
    @property
    def track(self) -> MediaStreamTrack: ...
    @property
    def transport(self) -> RTCDtlsTransport: ...
    @classmethod
    def getCapabilities(self, kind: str) -> RTCRtpCapabilities | None: ...
    async def getStats(self) -> RTCStatsReport: ...
    def getSynchronizationSources(self) -> list[RTCRtpSynchronizationSource]: ...
    async def receive(self, parameters: RTCRtpReceiveParameters) -> None: ...
    def setTransport(self, transport: RTCDtlsTransport) -> None: ...
    async def stop(self) -> None: ...
