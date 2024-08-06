import datetime
import enum
from dataclasses import dataclass
from typing import Any, TypeVar

from _typeshed import Incomplete
from cryptography import x509
from cryptography.hazmat.primitives.asymmetric import ec
from OpenSSL import crypto
from pyee.asyncio import AsyncIOEventEmitter

from . import clock as clock
from . import rtp as rtp
from .rtcicetransport import RTCIceTransport as RTCIceTransport
from .rtcrtpparameters import RTCRtpReceiveParameters as RTCRtpReceiveParameters
from .rtcrtpparameters import RTCRtpSendParameters as RTCRtpSendParameters
from .rtp import AnyRtcpPacket as AnyRtcpPacket
from .rtp import RtcpByePacket as RtcpByePacket
from .rtp import RtcpPacket as RtcpPacket
from .rtp import RtcpPsfbPacket as RtcpPsfbPacket
from .rtp import RtcpRrPacket as RtcpRrPacket
from .rtp import RtcpRtpfbPacket as RtcpRtpfbPacket
from .rtp import RtcpSrPacket as RtcpSrPacket
from .rtp import RtpPacket as RtpPacket
from .rtp import is_rtcp as is_rtcp
from .stats import RTCStatsReport as RTCStatsReport
from .stats import RTCTransportStats as RTCTransportStats

CERTIFICATE_T = TypeVar("CERTIFICATE_T", bound=RTCCertificate)
logger: Incomplete

@dataclass(frozen=True)
class SRTPProtectionProfile:
    libsrtp_profile: int
    openssl_profile: bytes
    key_length: int
    salt_length: int
    def get_key_and_salt(self, src: bytes, idx: int) -> bytes: ...
    def __init__(self, libsrtp_profile: int, openssl_profile: bytes, key_length: int, salt_length: int) -> None: ...

SRTP_AEAD_AES_256_GCM: Incomplete
SRTP_AEAD_AES_128_GCM: Incomplete
SRTP_AES128_CM_SHA1_80: Incomplete
SRTP_PROFILES: list[SRTPProtectionProfile]

def certificate_digest(x509: crypto.X509) -> str: ...
def generate_certificate(key: ec.EllipticCurvePrivateKey) -> x509.Certificate: ...

class State(enum.Enum):
    NEW: int
    CONNECTING: int
    CONNECTED: int
    CLOSED: int
    FAILED: int

@dataclass
class RTCDtlsFingerprint:
    algorithm: str
    value: str
    def __init__(self, algorithm: str, value: str) -> None: ...

class RTCCertificate:
    def __init__(self, key: crypto.PKey, cert: crypto.X509) -> None: ...
    @property
    def expires(self) -> datetime.datetime: ...
    def getFingerprints(self) -> list[RTCDtlsFingerprint]: ...
    @classmethod
    def generateCertificate(cls: type[CERTIFICATE_T]) -> CERTIFICATE_T: ...

@dataclass
class RTCDtlsParameters:
    fingerprints: list[RTCDtlsFingerprint] = ...
    role: str = ...
    def __init__(self, fingerprints: list[RTCDtlsFingerprint] = ..., role: str = ...) -> None: ...

class RtpRouter:
    receivers: Incomplete
    senders: Incomplete
    mid_table: Incomplete
    ssrc_table: Incomplete
    payload_type_table: Incomplete
    def __init__(self) -> None: ...
    def register_receiver(
        self, receiver: Incomplete, ssrcs: list[int], payload_types: list[int], mid: str | None = None
    ) -> None: ...
    def register_sender(self, sender: Incomplete, ssrc: int) -> None: ...
    def route_rtcp(self, packet: AnyRtcpPacket) -> set[Incomplete]: ...
    def route_rtp(self, packet: RtpPacket) -> Any | None: ...
    def unregister_receiver(self, receiver: Incomplete) -> None: ...
    def unregister_sender(self, sender: Incomplete) -> None: ...

class RTCDtlsTransport(AsyncIOEventEmitter):
    encrypted: bool
    def __init__(self, transport: RTCIceTransport, certificates: list[RTCCertificate]) -> None: ...
    @property
    def state(self) -> str: ...
    @property
    def transport(self) -> RTCIceTransport: ...
    def getLocalParameters(self) -> RTCDtlsParameters: ...
    async def start(self, remoteParameters: RTCDtlsParameters) -> None: ...
    async def stop(self) -> None: ...
