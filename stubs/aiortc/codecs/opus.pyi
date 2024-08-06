from _typeshed import Incomplete
from av.frame import Frame as Frame
from av.packet import Packet as Packet

from ..jitterbuffer import JitterFrame as JitterFrame
from ..mediastreams import convert_timebase as convert_timebase
from .base import Decoder as Decoder
from .base import Encoder as Encoder

CHANNELS: int
SAMPLE_RATE: int
SAMPLE_WIDTH: int
SAMPLES_PER_FRAME: int
TIME_BASE: Incomplete

class OpusDecoder(Decoder):
    decoder: Incomplete
    def __init__(self) -> None: ...
    def __del__(self) -> None: ...
    def decode(self, encoded_frame: JitterFrame) -> list[Frame]: ...

class OpusEncoder(Encoder):
    encoder: Incomplete
    cdata: Incomplete
    buffer: Incomplete
    resampler: Incomplete
    def __init__(self) -> None: ...
    def __del__(self) -> None: ...
    def encode(self, frame: Frame, force_keyframe: bool = False) -> tuple[list[bytes], int]: ...
    def pack(self, packet: Packet) -> tuple[list[bytes], int]: ...
