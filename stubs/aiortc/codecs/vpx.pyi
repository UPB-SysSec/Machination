from typing import TypeVar

from _typeshed import Incomplete
from av.frame import Frame as Frame
from av.packet import Packet as Packet

from ..jitterbuffer import JitterFrame as JitterFrame
from ..mediastreams import VIDEO_CLOCK_RATE as VIDEO_CLOCK_RATE
from ..mediastreams import VIDEO_TIME_BASE as VIDEO_TIME_BASE
from ..mediastreams import convert_timebase as convert_timebase
from .base import Decoder as Decoder
from .base import Encoder as Encoder

DEFAULT_BITRATE: int
MIN_BITRATE: int
MAX_BITRATE: int
MAX_FRAME_RATE: int
PACKET_MAX: int
DESCRIPTOR_T = TypeVar("DESCRIPTOR_T", bound=VpxPayloadDescriptor)

def number_of_threads(pixels: int, cpus: int) -> int: ...

class VpxPayloadDescriptor:
    partition_start: Incomplete
    partition_id: Incomplete
    picture_id: Incomplete
    tl0picidx: Incomplete
    tid: Incomplete
    keyidx: Incomplete
    def __init__(
        self,
        partition_start: Incomplete,
        partition_id: Incomplete,
        picture_id: Incomplete | None = None,
        tl0picidx: Incomplete | None = None,
        tid: Incomplete | None = None,
        keyidx: Incomplete | None = None,
    ) -> None: ...
    def __bytes__(self) -> bytes: ...
    @classmethod
    def parse(cls, data: bytes) -> tuple[DESCRIPTOR_T, bytes]: ...

class Vp8Decoder(Decoder):
    codec: Incomplete
    def __init__(self) -> None: ...
    def __del__(self) -> None: ...
    def decode(self, encoded_frame: JitterFrame) -> list[Frame]: ...

class Vp8Encoder(Encoder):
    cx: Incomplete
    cfg: Incomplete
    buffer: Incomplete
    codec: Incomplete
    picture_id: Incomplete
    timestamp_increment: Incomplete
    def __init__(self) -> None: ...
    def __del__(self) -> None: ...
    image: Incomplete
    def encode(self, frame: Frame, force_keyframe: bool = False) -> tuple[list[bytes], int]: ...
    def pack(self, packet: Packet) -> tuple[list[bytes], int]: ...
    @property
    def target_bitrate(self) -> int: ...
    @target_bitrate.setter
    def target_bitrate(self, bitrate: int) -> None: ...

def vp8_depayload(payload: bytes) -> bytes: ...
