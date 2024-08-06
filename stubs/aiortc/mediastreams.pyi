import fractions
from abc import ABCMeta, abstractmethod

from _typeshed import Incomplete
from av.frame import Frame as Frame
from av.packet import Packet as Packet
from pyee.asyncio import AsyncIOEventEmitter

AUDIO_PTIME: float
VIDEO_CLOCK_RATE: int
VIDEO_PTIME: Incomplete
VIDEO_TIME_BASE: Incomplete

def convert_timebase(pts: int, from_base: fractions.Fraction, to_base: fractions.Fraction) -> int: ...

class MediaStreamError(Exception): ...

class MediaStreamTrack(AsyncIOEventEmitter, metaclass=ABCMeta):
    kind: str
    def __init__(self) -> None: ...
    @property
    def id(self) -> str: ...
    @property
    def readyState(self) -> str: ...
    @abstractmethod
    async def recv(self) -> Frame | Packet: ...
    def stop(self) -> None: ...

class AudioStreamTrack(MediaStreamTrack):
    kind: str
    async def recv(self) -> Frame: ...

class VideoStreamTrack(MediaStreamTrack):
    kind: str
    async def next_timestamp(self) -> tuple[int, fractions.Fraction]: ...
    async def recv(self) -> Frame: ...
