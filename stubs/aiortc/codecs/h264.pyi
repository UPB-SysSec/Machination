from typing import Iterator, Sequence, TypeVar

import av
from _typeshed import Incomplete
from av.frame import Frame as Frame
from av.packet import Packet as Packet

from ..jitterbuffer import JitterFrame as JitterFrame
from ..mediastreams import VIDEO_TIME_BASE as VIDEO_TIME_BASE
from ..mediastreams import convert_timebase as convert_timebase
from .base import Decoder as Decoder
from .base import Encoder as Encoder

logger: Incomplete
DEFAULT_BITRATE: int
MIN_BITRATE: int
MAX_BITRATE: int
MAX_FRAME_RATE: int
PACKET_MAX: int
NAL_TYPE_FU_A: int
NAL_TYPE_STAP_A: int
NAL_HEADER_SIZE: int
FU_A_HEADER_SIZE: int
LENGTH_FIELD_SIZE: int
STAP_A_HEADER_SIZE: Incomplete
DESCRIPTOR_T = TypeVar("DESCRIPTOR_T", bound=H264PayloadDescriptor)
T = TypeVar("T")

def pairwise(iterable: Sequence[T]) -> Iterator[tuple[T, T]]: ...

class H264PayloadDescriptor:
    first_fragment: Incomplete
    def __init__(self, first_fragment: Incomplete) -> None: ...
    @classmethod
    def parse(cls, data: bytes) -> tuple[DESCRIPTOR_T, bytes]: ...

class H264Decoder(Decoder):
    codec: Incomplete
    def __init__(self) -> None: ...
    def decode(self, encoded_frame: JitterFrame) -> list[Frame]: ...

def create_encoder_context(codec_name: str, width: int, height: int, bitrate: int) -> tuple[av.CodecContext, bool]: ...

class H264Encoder(Encoder):
    buffer_data: bytes
    buffer_pts: Incomplete
    codec: Incomplete
    codec_buffering: bool
    def __init__(self) -> None: ...
    def encode(self, frame: Frame, force_keyframe: bool = False) -> tuple[list[bytes], int]: ...
    def pack(self, packet: Packet) -> tuple[list[bytes], int]: ...
    @property
    def target_bitrate(self) -> int: ...
    @target_bitrate.setter
    def target_bitrate(self, bitrate: int) -> None: ...

def h264_depayload(payload: bytes) -> bytes: ...
