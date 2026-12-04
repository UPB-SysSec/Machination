from __future__ import annotations

import asyncio
import logging
import time
from collections import deque
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Literal, Sequence, TypeVar, cast

import av.container
from aiortc.mediastreams import MediaStreamError, MediaStreamTrack
from av.audio.frame import AudioFrame
from av.error import FFmpegError
from av.video import VideoStream
from av.video.frame import VideoFrame
from PIL import ImageDraw
from pyee.asyncio import AsyncIOEventEmitter

if TYPE_CHECKING:
    from av.audio import AudioStream
    from av.container import OutputContainer
    from av.frame import Frame
    from av.packet import Packet


logger = logging.getLogger(__name__)


@dataclass
class BufferItem:
    timestamp: float
    frame: Frame | Packet


class BufferedMediaBlackhole:
    """Variant of MediaBlackhole that keeps a ringbuffer of recent frames available."""

    def __init__(
        self, track: MediaStreamTrack, name: str, buffer_length: int = 10, *, record_dir: str | None = None
    ) -> None:
        """Create a new buffered consumer for the given track."""
        self._name = name

        self._track = track
        self._buffer: deque[BufferItem] = deque(maxlen=buffer_length)
        self._task: asyncio.Future[None] | None = None

        self._total_frames = 0
        self._first_frame_event = asyncio.Event()

        self._recording_started = False
        self._total_recorded_frames = 0

        if record_dir is not None:
            self._record_stream: AudioStream | VideoStream

            if len(record_dir) >= 1 and record_dir[-1] != "/":
                record_dir += "/"

            extension = "mp3" if track.kind == "audio" else "mp4"
            timestamp = datetime.now(timezone.utc).astimezone().strftime("%Y%m%d_%H%M%S_%f_")
            self._record_container: OutputContainer = av.container.open(
                file=f"{record_dir}mach_{timestamp}_{track.id}_{name}.{extension}", mode="w"
            )

            if track.kind == "audio":
                self._record_stream = self._record_container.add_stream("mp3")
            else:
                stream = cast("VideoStream", self._record_container.add_stream("libx264", rate=30))
                stream.pix_fmt = "yuv420p"
                self._record_stream = stream

    async def _consume(self) -> None:
        while True:
            try:
                frame = await self._track.recv()
                now = time.time()
                self._buffer.append(BufferItem(now, frame))

                self._total_frames += 1
                self._first_frame_event.set()

                if isinstance(frame, (AudioFrame, VideoFrame)) and self._recording_started:
                    self._record_frame(frame)
            except MediaStreamError:
                self._stop_recording()
                return
            except FFmpegError as e:
                logging.exception("Error while receiving frames", exc_info=e)

    def _record_frame(self, frame: AudioFrame | VideoFrame) -> None:
        if isinstance(frame, VideoFrame):
            buf = frame.to_image()
            draw = ImageDraw.Draw(buf)
            timestamp = datetime.now(timezone.utc).astimezone().strftime("%Y%m%d_%H%M%S")
            draw.text((0, 0), f"{timestamp}", font_size=20)

            new_frame = VideoFrame.from_image(buf)
            # Optionally set presentation time for real-time playback
            # new_frame.pts = frame.pts
            # new_frame.time_base = frame.time_base
            frame = new_frame

        if (
            not self._recording_started
            and isinstance(self._record_stream, VideoStream)
            and isinstance(frame, VideoFrame)
        ):
            self._record_stream.width = frame.width
            self._record_stream.height = frame.height
            self._recording_started = True
            self._recording_ended = False

        self._total_recorded_frames += 1
        if frame is None:
            raise ValueError

        for packet in self._record_stream.encode(frame):  # type: ignore
            self._record_container.mux_one(packet)

    def _stop_recording(self) -> None:
        if self._record_container is not None and self._recording_started and not self._recording_ended:
            self._recording_ended = True
            logger.info("Stopping %s %s after %s frames", self.kind, self._name, self._total_recorded_frames)
            try:
                for packet in self._record_stream.encode():
                    self._record_container.mux(packet)
            except FFmpegError as e:
                logger.warning("Error while closing output stream", exc_info=e)
            self._record_container.close()

    @property
    def track(self) -> MediaStreamTrack:
        """Return the track that this receiver is consuming."""
        return self._track

    @property
    def kind(self) -> str:
        """Return the media kind this receiver is consuming."""
        return self._track.kind

    @property
    def buffer(self) -> Sequence[Frame | Packet]:
        """The buffer of frames stored in this consumer."""
        return [i.frame for i in self._buffer]

    @property
    def _last_entry(self) -> BufferItem:
        """The most recent item received by this consumer."""
        if len(self._buffer) == 0:
            msg = "This receiver has not received any frames yet."
            raise ValueError(msg)
        return self._buffer[-1]

    @property
    def last_frame(self) -> Frame | Packet:
        """The most recent frame received by this consumer."""
        return self._last_entry.frame

    @property
    def last_audio_frame(self) -> AudioFrame:
        """The most recent frame, if it is an audio frame.

        Raises TypeError if the frame does not contain audio data."""
        frame = self.last_frame
        if isinstance(frame, AudioFrame):
            return frame
        raise TypeError

    @property
    def last_video_frame(self) -> VideoFrame:
        """The most recent frame, if it is a video frame.

        Raises TypeError if the frame does not contain video data."""
        frame = self.last_frame
        if isinstance(frame, VideoFrame):
            return frame
        raise TypeError

    def recently_received_frames(self, *, timeout: float = 1) -> bool:
        """Determine whether the connection recently received a frame."""
        if len(self.buffer) == 0:
            # No frames received at all
            return False

        time_since_frame = time.time() - self._last_entry.timestamp
        return time_since_frame < timeout

    async def wait_for_frame(self) -> None:
        """Wait for this recorder to receive its first frame."""
        await self._first_frame_event.wait()

    async def start(self) -> None:
        """Start consuming frames."""
        self._task = asyncio.ensure_future(self._consume())

    async def stop(self) -> None:
        """Stop consuming frames."""
        if self._task is not None:
            self._task.cancel()
        if self._recording_started:
            self._stop_recording()


T = TypeVar("T")


@dataclass
class RegistryEntry:
    track: MediaStreamTrack
    recorder: BufferedMediaBlackhole | None

    side: Literal["server", "browser"]


class TrackRegistry(AsyncIOEventEmitter):
    """Collection of media stream tracks in a specific context."""

    def __init__(self, name: str):
        """Create a new, empty, track registry."""
        super().__init__()
        self._name = name

        self._entries: list[RegistryEntry] = []

    def add_track(
        self, track_or_receiver: MediaStreamTrack | BufferedMediaBlackhole, side: Literal["server", "browser"]
    ) -> None:
        """Add a track to the registry.

        When adding an outgoing track, pass the track object; for incoming tracks, add the receiver instance."""

        receiver: BufferedMediaBlackhole | None = None
        if isinstance(track_or_receiver, BufferedMediaBlackhole):
            receiver = track_or_receiver
            track = receiver.track
        elif isinstance(track_or_receiver, MediaStreamTrack):
            track = track_or_receiver

        if track.readyState != "live":
            msg = "Cannot add non-live track to track registry."
            raise ValueError(msg)

        self._entries.append(RegistryEntry(track, receiver, side))

        @track.once("ended")
        def track_ended() -> None:
            self.emit("ended", track)

        self.emit("track", track)

    @property
    def tracks(self) -> Sequence[MediaStreamTrack]:
        return [i.track for i in self._entries]

    @property
    def running_tracks(self) -> Sequence[MediaStreamTrack]:
        """Return a list of all currently running tracks."""
        return [t for t in self.tracks if t.readyState == "live"]

    def get_tracks_by_kind(self, kind: str) -> Sequence[MediaStreamTrack]:
        """Return a list of all (running?) tracks of the given kind."""
        return [t for t in self.tracks if t.kind == kind]

    def get_entries_by_track_id(
        self, track_id: str, side: Literal["server", "browser"] | None = None
    ) -> list[RegistryEntry]:
        """Return the track associated to the given track id."""
        return [i for i in self._entries if i.track.id == track_id and (side is None or i.side == side)]

    def get_all_sending_tracks(self, side: Literal["server", "browser"] | None) -> list[MediaStreamTrack]:
        """Get all sending tracks from this registry."""
        candidates = [i for i in self._entries if i.side == side]
        return [i.track for i in candidates if i.recorder is None]

    def get_sending_track(self, side: Literal["server", "browser"] | None, *, track_id: str) -> MediaStreamTrack:
        """Get a sending track from this registry.

        Raises ValueError if there is no recorder or if there are multiple candidates."""
        candidates = self.get_entries_by_track_id(track_id, side)
        candidates = [i for i in candidates if i.recorder is None]
        if len(candidates) != 1:
            raise ValueError
        return candidates[0].track

    def get_all_recorders(self, side: Literal["server", "browser", "both"] | None) -> list[BufferedMediaBlackhole]:
        """Get all recorders from this registry."""
        candidates = self._entries if side == "both" else [i for i in self._entries if i.side == side]
        return [i.recorder for i in candidates if i.recorder is not None]

    def get_recorder(self, side: Literal["server", "browser"] | None, *, track_id: str) -> BufferedMediaBlackhole:
        """Get a recorder from this registry.

        Raises ValueError if there is no recorder or if there are multiple candidates."""
        candidates = self.get_entries_by_track_id(track_id, side)
        recorders = [i.recorder for i in candidates if i.recorder is not None]
        if len(recorders) != 1:
            raise ValueError
        return recorders[0]
