from dataclasses import dataclass

@dataclass
class RTCSessionDescription:
    sdp: str
    type: str

#    def __post_init__(self) -> None: ...
#    def __init__(self, sdp, type) -> None: ...
