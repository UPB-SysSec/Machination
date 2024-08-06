from _typeshed import Incomplete
from av.frame import Frame
from av.packet import Packet

from ..mediastreams import AUDIO_PTIME as AUDIO_PTIME
from ..mediastreams import MediaStreamError as MediaStreamError
from ..mediastreams import MediaStreamTrack as MediaStreamTrack

logger: Incomplete
REAL_TIME_FORMATS: Incomplete

async def blackhole_consume(track: MediaStreamTrack) -> None: ...

class MediaBlackhole:
    def __init__(self) -> None: ...
    def addTrack(self, track: MediaStreamTrack) -> None: ...
    async def start(self) -> None: ...
    async def stop(self) -> None: ...

def player_worker_decode(
    loop: Incomplete,
    container: Incomplete,
    streams: Incomplete,
    audio_track: Incomplete,
    video_track: Incomplete,
    quit_event: Incomplete,
    throttle_playback: bool,
    loop_playback: bool,
) -> None: ...
def player_worker_demux(
    loop: Incomplete,
    container: Incomplete,
    streams: Incomplete,
    audio_track: Incomplete,
    video_track: Incomplete,
    quit_event: Incomplete,
    throttle_playback: bool,
    loop_playback: bool,
) -> None: ...

class PlayerStreamTrack(MediaStreamTrack):
    kind: str
    def __init__(self, player: MediaPlayer, kind: str) -> None: ...
    async def recv(self) -> Frame | Packet: ...
    def stop(self) -> None: ...

class MediaPlayer:
    def __init__(
        self,
        file: str | Incomplete,
        format: Incomplete | None = None,
        options: Incomplete | None = None,
        timeout: Incomplete | None = None,
        loop: bool = False,
        decode: bool = True,
    ) -> None: ...
    @property
    def audio(self) -> MediaStreamTrack: ...
    @property
    def video(self) -> MediaStreamTrack: ...

class MediaRecorderContext:
    started: bool
    stream: Incomplete
    task: Incomplete
    def __init__(self, stream: Incomplete) -> None: ...

class MediaRecorder:
    def __init__(
        self, file: str | Incomplete, format: Incomplete | None = None, options: Incomplete | None = None
    ) -> None: ...
    def addTrack(self, track: MediaStreamTrack) -> None: ...
    async def start(self) -> None: ...
    async def stop(self) -> None: ...

class RelayStreamTrack(MediaStreamTrack):
    kind: Incomplete
    def __init__(self, relay: MediaRelay, source: MediaStreamTrack, buffered: bool) -> None: ...
    async def recv(self) -> Frame | Packet: ...
    def stop(self) -> None: ...

class MediaRelay:
    def __init__(self) -> None: ...
    def subscribe(self, track: MediaStreamTrack, buffered: bool = True) -> MediaStreamTrack: ...
