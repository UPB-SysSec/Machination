from abc import ABCMeta, abstractmethod

from av.frame import Frame as Frame
from av.packet import Packet as Packet

from ..jitterbuffer import JitterFrame as JitterFrame

class Decoder(metaclass=ABCMeta):
    @abstractmethod
    def decode(self, encoded_frame: JitterFrame) -> list[Frame]: ...

class Encoder(metaclass=ABCMeta):
    @abstractmethod
    def encode(self, frame: Frame, force_keyframe: bool = False) -> tuple[list[bytes], int]: ...
    @abstractmethod
    def pack(self, packet: Packet) -> tuple[list[bytes], int]: ...
