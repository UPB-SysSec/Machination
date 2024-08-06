from dataclasses import dataclass

from .mediastreams import MediaStreamTrack as MediaStreamTrack
from .rtcrtpreceiver import RTCRtpReceiver as RTCRtpReceiver
from .rtcrtptransceiver import RTCRtpTransceiver as RTCRtpTransceiver

@dataclass
class RTCTrackEvent:
    receiver: RTCRtpReceiver
    track: MediaStreamTrack
    transceiver: RTCRtpTransceiver
    def __init__(self, receiver: RTCRtpReceiver, track: MediaStreamTrack, transceiver: RTCRtpTransceiver) -> None: ...
