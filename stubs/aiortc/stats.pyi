import datetime
from dataclasses import dataclass

@dataclass
class RTCStats:
    timestamp: datetime.datetime
    type: str
    id: str
    def __init__(self, timestamp: datetime.datetime, type: str, id: str) -> None: ...

@dataclass
class RTCRtpStreamStats(RTCStats):
    ssrc: int
    kind: str
    transportId: str
    def __init__(
        self, timestamp: datetime.datetime, type: str, id: str, ssrc: int, kind: str, transportId: str
    ) -> None: ...

@dataclass
class RTCReceivedRtpStreamStats(RTCRtpStreamStats):
    packetsReceived: int
    packetsLost: int
    jitter: int
    def __init__(
        self,
        timestamp: datetime.datetime,
        type: str,
        id: str,
        ssrc: int,
        kind: str,
        transportId: str,
        packetsReceived: int,
        packetsLost: int,
        jitter: int,
    ) -> None: ...

@dataclass
class RTCSentRtpStreamStats(RTCRtpStreamStats):
    packetsSent: int
    bytesSent: int
    def __init__(
        self,
        timestamp: datetime.datetime,
        type: str,
        id: str,
        ssrc: int,
        kind: str,
        transportId: str,
        packetsSent: int,
        bytesSent: int,
    ) -> None: ...

@dataclass
class RTCInboundRtpStreamStats(RTCReceivedRtpStreamStats):
    def __init__(
        self,
        timestamp: datetime.datetime,
        type: str,
        id: str,
        ssrc: int,
        kind: str,
        transportId: str,
        packetsReceived: int,
        packetsLost: int,
        jitter: int,
    ) -> None: ...

@dataclass
class RTCRemoteInboundRtpStreamStats(RTCReceivedRtpStreamStats):
    roundTripTime: float
    fractionLost: float
    def __init__(
        self,
        timestamp: datetime.datetime,
        type: str,
        id: str,
        ssrc: int,
        kind: str,
        transportId: str,
        packetsReceived: int,
        packetsLost: int,
        jitter: int,
        roundTripTime: float,
        fractionLost: float,
    ) -> None: ...

@dataclass
class RTCOutboundRtpStreamStats(RTCSentRtpStreamStats):
    trackId: str
    def __init__(
        self,
        timestamp: datetime.datetime,
        type: str,
        id: str,
        ssrc: int,
        kind: str,
        transportId: str,
        packetsSent: int,
        bytesSent: int,
        trackId: str,
    ) -> None: ...

@dataclass
class RTCRemoteOutboundRtpStreamStats(RTCSentRtpStreamStats):
    remoteTimestamp: datetime.datetime | None = ...
    def __init__(
        self,
        timestamp: datetime.datetime,
        type: str,
        id: str,
        ssrc: int,
        kind: str,
        transportId: str,
        packetsSent: int,
        bytesSent: int,
        remoteTimestamp: datetime.datetime | None = ...,
    ) -> None: ...

@dataclass
class RTCTransportStats(RTCStats):
    packetsSent: int
    packetsReceived: int
    bytesSent: int
    bytesReceived: int
    iceRole: str
    dtlsState: str
    def __init__(
        self,
        timestamp: datetime.datetime,
        type: str,
        id: str,
        packetsSent: int,
        packetsReceived: int,
        bytesSent: int,
        bytesReceived: int,
        iceRole: str,
        dtlsState: str,
    ) -> None: ...

class RTCStatsReport(dict[str, RTCStats]):
    def add(self, stats: RTCStats) -> None: ...
