import enum
from dataclasses import dataclass
from typing import Any, Iterator

from _typeshed import Incomplete
from pyee.asyncio import AsyncIOEventEmitter

from .exceptions import InvalidStateError as InvalidStateError
from .rtcdatachannel import RTCDataChannel as RTCDataChannel
from .rtcdatachannel import RTCDataChannelParameters as RTCDataChannelParameters
from .rtcdtlstransport import RTCDtlsTransport as RTCDtlsTransport
from .utils import random32 as random32
from .utils import uint16_add as uint16_add
from .utils import uint16_gt as uint16_gt
from .utils import uint32_gt as uint32_gt
from .utils import uint32_gte as uint32_gte

logger: Incomplete
COOKIE_LENGTH: int
COOKIE_LIFETIME: int
MAX_STREAMS: int
USERDATA_MAX_LENGTH: int
SCTP_CAUSE_INVALID_STREAM: int
SCTP_CAUSE_STALE_COOKIE: int
SCTP_DATA_LAST_FRAG: int
SCTP_DATA_FIRST_FRAG: int
SCTP_DATA_UNORDERED: int
SCTP_MAX_ASSOCIATION_RETRANS: int
SCTP_MAX_BURST: int
SCTP_MAX_INIT_RETRANS: int
SCTP_RTO_ALPHA: Incomplete
SCTP_RTO_BETA: Incomplete
SCTP_RTO_INITIAL: float
SCTP_RTO_MIN: int
SCTP_RTO_MAX: int
SCTP_TSN_MODULO: Incomplete
RECONFIG_MAX_STREAMS: int
SCTP_STATE_COOKIE: int
SCTP_STR_RESET_OUT_REQUEST: int
SCTP_STR_RESET_RESPONSE: int
SCTP_STR_RESET_ADD_OUT_STREAMS: int
SCTP_SUPPORTED_CHUNK_EXT: int
SCTP_PRSCTP_SUPPORTED: int
DATA_CHANNEL_ACK: int
DATA_CHANNEL_OPEN: int
DATA_CHANNEL_RELIABLE: int
DATA_CHANNEL_PARTIAL_RELIABLE_REXMIT: int
DATA_CHANNEL_PARTIAL_RELIABLE_TIMED: int
DATA_CHANNEL_RELIABLE_UNORDERED: int
DATA_CHANNEL_PARTIAL_RELIABLE_REXMIT_UNORDERED: int
DATA_CHANNEL_PARTIAL_RELIABLE_TIMED_UNORDERED: int
WEBRTC_DCEP: int
WEBRTC_STRING: int
WEBRTC_BINARY: int
WEBRTC_STRING_EMPTY: int
WEBRTC_BINARY_EMPTY: int

def chunk_type(chunk: Incomplete) -> str: ...
def decode_params(body: bytes) -> list[tuple[int, bytes]]: ...
def encode_params(params: list[tuple[int, bytes]]) -> bytes: ...
def padl(length: int) -> int: ...
def tsn_minus_one(a: int) -> int: ...
def tsn_plus_one(a: int) -> int: ...

class Chunk:
    type: int
    flags: Incomplete
    body: Incomplete
    def __init__(self, flags: int = 0, body: bytes = b"") -> None: ...
    def __bytes__(self) -> bytes: ...

class BaseParamsChunk(Chunk):
    flags: Incomplete
    params: Incomplete
    def __init__(self, flags: int = 0, body: bytes | None = None) -> None: ...
    @property
    def body(self) -> bytes: ...

class AbortChunk(BaseParamsChunk):
    type: int

class CookieAckChunk(Chunk):
    type: int

class CookieEchoChunk(Chunk):
    type: int

class DataChunk(Chunk):
    type: int
    flags: Incomplete
    user_data: Incomplete
    tsn: int
    stream_id: int
    stream_seq: int
    protocol: int
    def __init__(self, flags: int = 0, body: bytes | None = None) -> None: ...
    def __bytes__(self) -> bytes: ...

class ErrorChunk(BaseParamsChunk):
    type: int

class ForwardTsnChunk(Chunk):
    type: int
    flags: Incomplete
    streams: Incomplete
    cumulative_tsn: Incomplete
    def __init__(self, flags: int = 0, body: bytes | None = None) -> None: ...
    @property
    def body(self) -> bytes: ...

class HeartbeatChunk(BaseParamsChunk):
    type: int

class HeartbeatAckChunk(BaseParamsChunk):
    type: int

class BaseInitChunk(Chunk):
    flags: Incomplete
    params: Incomplete
    initiate_tag: int
    advertised_rwnd: int
    outbound_streams: int
    inbound_streams: int
    initial_tsn: int
    def __init__(self, flags: int = 0, body: bytes | None = None) -> None: ...
    @property
    def body(self) -> bytes: ...

class InitChunk(BaseInitChunk):
    type: int

class InitAckChunk(BaseInitChunk):
    type: int

class ReconfigChunk(BaseParamsChunk):
    type: int

class SackChunk(Chunk):
    type: int
    flags: Incomplete
    gaps: Incomplete
    duplicates: Incomplete
    cumulative_tsn: int
    advertised_rwnd: int
    def __init__(self, flags: int = 0, body: Incomplete | None = None) -> None: ...
    def __bytes__(self) -> bytes: ...

class ShutdownChunk(Chunk):
    type: int
    flags: Incomplete
    cumulative_tsn: Incomplete
    def __init__(self, flags: int = 0, body: Incomplete | None = None) -> None: ...
    @property
    def body(self) -> bytes: ...

class ShutdownAckChunk(Chunk):
    type: int

class ShutdownCompleteChunk(Chunk):
    type: int

CHUNK_CLASSES: Incomplete
CHUNK_TYPES: Incomplete

def parse_packet(data: bytes) -> tuple[int, int, int, list[Any]]: ...
def serialize_packet(source_port: int, destination_port: int, verification_tag: int, chunk: Chunk) -> bytes: ...
@dataclass
class StreamResetOutgoingParam:
    request_sequence: int
    response_sequence: int
    last_tsn: int
    streams: list[bytes] = ...
    def __bytes__(self) -> bytes: ...
    @classmethod
    def parse(cls, data: bytes) -> StreamResetOutgoingParam: ...
    def __init__(
        self, request_sequence: int, response_sequence: int, last_tsn: int, streams: list[bytes] = ...
    ) -> None: ...

@dataclass
class StreamAddOutgoingParam:
    request_sequence: int
    new_streams: int
    def __bytes__(self) -> bytes: ...
    @classmethod
    def parse(cls, data: bytes) -> StreamAddOutgoingParam: ...
    def __init__(self, request_sequence: int, new_streams: int) -> None: ...

@dataclass
class StreamResetResponseParam:
    response_sequence: int
    result: int
    def __bytes__(self) -> bytes: ...
    @classmethod
    def parse(cls, data: bytes) -> StreamResetResponseParam: ...
    def __init__(self, response_sequence: int, result: int) -> None: ...

RECONFIG_PARAM_TYPES: Incomplete

class InboundStream:
    reassembly: Incomplete
    sequence_number: int
    def __init__(self) -> None: ...
    def add_chunk(self, chunk: DataChunk) -> None: ...
    def pop_messages(self) -> Iterator[tuple[int, int, bytes]]: ...
    def prune_chunks(self, tsn: int) -> int: ...

@dataclass
class RTCSctpCapabilities:
    maxMessageSize: int
    def __init__(self, maxMessageSize: int) -> None: ...

class RTCSctpTransport(AsyncIOEventEmitter):
    mid: Incomplete
    def __init__(self, transport: RTCDtlsTransport, port: int = 5000) -> None: ...
    @property
    def is_server(self) -> bool: ...
    @property
    def maxChannels(self) -> int | None: ...
    @property
    def port(self) -> int: ...
    @property
    def state(self) -> str: ...
    @property
    def transport(self) -> RTCDtlsTransport: ...
    @classmethod
    def getCapabilities(cls) -> RTCSctpCapabilities: ...
    def setTransport(self, transport: RTCDtlsTransport) -> None: ...
    async def start(self, remoteCaps: RTCSctpCapabilities, remotePort: int) -> None: ...
    async def stop(self) -> None: ...
    class State(enum.Enum):
        CLOSED: int
        COOKIE_WAIT: int
        COOKIE_ECHOED: int
        ESTABLISHED: int
        SHUTDOWN_PENDING: int
        SHUTDOWN_SENT: int
        SHUTDOWN_RECEIVED: int
        SHUTDOWN_ACK_SENT: int
