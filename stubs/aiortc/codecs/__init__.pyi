from _typeshed import Incomplete

from ..rtcrtpparameters import ParametersDict as ParametersDict
from ..rtcrtpparameters import (
    RTCRtpCapabilities,
    RTCRtpCodecCapability,
    RTCRtpCodecParameters,
    RTCRtpHeaderExtensionParameters,
)
from .base import Decoder as Decoder
from .base import Encoder as Encoder
from .g711 import PcmaDecoder as PcmaDecoder
from .g711 import PcmaEncoder as PcmaEncoder
from .g711 import PcmuDecoder as PcmuDecoder
from .g711 import PcmuEncoder as PcmuEncoder
from .h264 import H264Decoder as H264Decoder
from .h264 import H264Encoder as H264Encoder
from .h264 import h264_depayload as h264_depayload
from .opus import OpusDecoder as OpusDecoder
from .opus import OpusEncoder as OpusEncoder
from .vpx import Vp8Decoder as Vp8Decoder
from .vpx import Vp8Encoder as Vp8Encoder
from .vpx import vp8_depayload as vp8_depayload

PCMU_CODEC: Incomplete
PCMA_CODEC: Incomplete
CODECS: dict[str, list[RTCRtpCodecParameters]]
HEADER_EXTENSIONS: dict[str, list[RTCRtpHeaderExtensionParameters]]

def init_codecs() -> None: ...
def depayload(codec: RTCRtpCodecParameters, payload: bytes) -> bytes: ...
def get_capabilities(kind: str) -> RTCRtpCapabilities: ...
def get_decoder(codec: RTCRtpCodecParameters) -> Decoder: ...
def get_encoder(codec: RTCRtpCodecParameters) -> Encoder: ...
def is_rtx(codec: RTCRtpCodecCapability | RTCRtpCodecParameters) -> bool: ...
