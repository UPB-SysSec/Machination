from _typeshed import Incomplete
from av.audio.codeccontext import AudioCodecContext as AudioCodecContext
from av.frame import Frame as Frame
from av.packet import Packet

from ..jitterbuffer import JitterFrame as JitterFrame
from ..mediastreams import convert_timebase as convert_timebase
from .base import Decoder as Decoder
from .base import Encoder as Encoder

SAMPLE_RATE: int
SAMPLE_WIDTH: int
SAMPLES_PER_FRAME: int
TIME_BASE: Incomplete

class PcmDecoder(Decoder):
    codec: Incomplete
    def __init__(self, codec_name: str) -> None: ...
    def decode(self, encoded_frame: JitterFrame) -> list[Frame]: ...

class PcmEncoder(Encoder):
    codec: Incomplete
    resampler: Incomplete
    def __init__(self, codec_name: str) -> None: ...
    def encode(self, frame: Frame, force_keyframe: bool = False) -> tuple[list[bytes], int]: ...
    def pack(self, packet: Packet) -> tuple[list[bytes], int]: ...

class PcmaDecoder(PcmDecoder):
    def __init__(self) -> None: ...

class PcmaEncoder(PcmEncoder):
    def __init__(self) -> None: ...

class PcmuDecoder(PcmDecoder):
    def __init__(self) -> None: ...

class PcmuEncoder(PcmEncoder):
    def __init__(self) -> None: ...
