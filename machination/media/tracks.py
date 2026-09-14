from __future__ import annotations

import asyncio
import fractions
import time
from abc import abstractmethod
from typing import Generic, NoReturn, TypeVar

import numpy as np
from aiortc.mediastreams import AUDIO_PTIME, AudioStreamTrack, MediaStreamError, MediaStreamTrack, VideoStreamTrack
from av.audio.frame import AudioFrame
from av.frame import Frame
from av.packet import Packet
from av.video.frame import VideoFrame

from machination.media.analysis import has_color, has_tone, prepare_tone_frame
from machination.media.markers import color_default, color_marker, tone_default, tone_marker


class AnimatedColorVideoStreamTrack(VideoStreamTrack):
    """
    A video track that returns an animated color placeholder.
    """

    def __init__(self, width: int = 320, height: int = 240) -> None:
        super().__init__()
        self.counter = 0
        self.num_frames = 30

        self.frames = []
        for k in range(self.num_frames):
            data_rgb = np.zeros((height, width, 3), np.uint8)
            data_rgb[:, :] = (255, 0, 255 * k // (self.num_frames - 1))

            self.frames.append(VideoFrame.from_ndarray(data_rgb, format="rgb24"))

    async def recv(self) -> VideoFrame:
        pts, time_base = await self.next_timestamp()

        frame_index = self.counter % (self.num_frames * 2)
        if frame_index >= self.num_frames:
            frame_index = (self.num_frames * 2 - 1) - frame_index

        frame = self.frames[frame_index]
        frame.pts = pts
        frame.time_base = time_base

        self.counter += 1
        return frame


Color = tuple[int, int, int]


class AnimatedVideoStreamTrack(VideoStreamTrack):
    """
    A video track that returns a static color placeholder.
    """

    def __init__(self, width: int = 320, height: int = 240) -> None:
        super().__init__()
        self.width = width
        self.height = height

    @property
    def color(self) -> Color:
        return self._color

    @color.setter
    def color(self, color: Color) -> None:
        self._color = color

        data_rgb = np.zeros((self.height, self.width, 3), np.uint8)
        data_rgb[:, :] = color
        self.frame = VideoFrame.from_ndarray(data_rgb, format="rgb24")

    async def recv(self) -> VideoFrame:
        pts, time_base = await self.next_timestamp()

        data_rgb = np.zeros((self.height, self.width, 3), np.uint8)

        x = np.sin(time.time()) / 2 + 0.5
        data_rgb[:, :] = (255 * x, 255 * (1 - x), 0)
        self.frame = VideoFrame.from_ndarray(data_rgb, format="rgb24")

        frame = self.frame
        frame.pts = pts
        frame.time_base = time_base
        return frame


class ColorVideoStreamTrack(VideoStreamTrack):
    """
    A video track that returns a static color placeholder.
    """

    def __init__(self, color: Color = (255, 255, 255), width: int = 320, height: int = 240) -> None:
        super().__init__()
        self.width = width
        self.height = height
        self.color = color

    @property
    def color(self) -> Color:
        return self._color

    @color.setter
    def color(self, color: Color) -> None:
        self._color = color

        data_rgb = np.zeros((self.height, self.width, 3), np.uint8)
        data_rgb[:, :] = color
        self.frame = VideoFrame.from_ndarray(data_rgb, format="rgb24")

    async def recv(self) -> VideoFrame:
        pts, time_base = await self.next_timestamp()

        frame = self.frame
        frame.pts = pts
        frame.time_base = time_base
        return frame


T = TypeVar("T", bound=Frame | Packet)


class MarkableTrack(MediaStreamTrack, Generic[T]):
    @abstractmethod
    async def recv(self) -> T: ...

    @abstractmethod
    def mark(self) -> None:
        """Mark this stream."""

    @abstractmethod
    def unmark(self) -> None:
        """Revert the marker on this stream."""

    @staticmethod
    @abstractmethod
    def is_marked(frame: T) -> bool | None:
        """Return whether the given frame contained a marker according to this type's rules.

        May return None when there is neither a positive nor a negative marker."""


class MarkableVideoStreamTrack(ColorVideoStreamTrack, MarkableTrack[VideoFrame]):
    """Solid color video stream with color change as a marker."""

    def __init__(self) -> None:
        super().__init__(color_default)

    async def recv(self) -> VideoFrame:
        return await super().recv()

    def mark(self) -> None:
        """Mark this video stream by changing its color to the marker color."""
        self.color = color_marker

    def unmark(self) -> None:
        """Revert the marker on this video stream."""
        self.color = color_default

    @staticmethod
    def is_marked(frame: VideoFrame) -> bool | None:
        """Return whether the given frame contained a marker according to this type's rules.

        May return None when neither a positive nor a negative marker can be detected."""
        return has_color(frame, color_marker, color_default)


class ToneAudioStreamTrack(AudioStreamTrack):
    """An audio track with a constant tone."""

    _start: float

    def __init__(self, frequency: float = 440, volume: float = 0.75) -> None:
        super().__init__()
        self.frequency = frequency
        self.volume = volume

        self._timestamp: int | None = None

    async def recv(self) -> AudioFrame:
        if self.readyState != "live":
            raise MediaStreamError

        sample_rate = 8000
        samples = int(AUDIO_PTIME * sample_rate)

        if self._timestamp is None:
            self._timestamp = 0
            self._start = time.time()
        else:
            self._timestamp += samples
            wait = self._start + (self._timestamp / sample_rate) - time.time()
            await asyncio.sleep(wait)

        frame = AudioFrame.from_ndarray(
            prepare_tone_frame(
                frequency=self.frequency,
                sample_rate=sample_rate,
                samples=samples,
                volume=self.volume * 32767,
                sample_offset=self._timestamp,
            ).astype("int16"),
            format="s16",
            layout="mono",
        )

        frame.pts = self._timestamp
        frame.sample_rate = sample_rate
        frame.time_base = fractions.Fraction(1, sample_rate)
        return frame


class MarkableAudioStreamTrack(ToneAudioStreamTrack, MarkableTrack[AudioFrame]):
    """Pure tone audio track with frequency change as a marker."""

    def __init__(self) -> None:
        super().__init__(frequency=tone_default)

    async def recv(self) -> AudioFrame:
        return await super().recv()

    def mark(self) -> None:
        """Mark this audio track by changing its frequency to the marker frequency."""
        self.frequency = tone_marker

    def unmark(self) -> None:
        """Revert the marker on this audio track."""
        self.frequency = tone_default

    @staticmethod
    def is_marked(frame: AudioFrame | list[AudioFrame]) -> bool | None:
        return has_tone(frame, tone_marker, tone_default)


def is_marked(frame: Frame | Packet) -> bool | None:
    """Return whether the given frame is marked."""
    if isinstance(frame, AudioFrame):
        return MarkableAudioStreamTrack.is_marked(frame)
    if isinstance(frame, VideoFrame):
        return MarkableVideoStreamTrack.is_marked(frame)
    raise TypeError


class EmptyTrack(MediaStreamTrack):
    """Simple Track implementation that does not yield any frames."""

    def __init__(self, kind: str) -> None:
        if kind not in ("audio", "video"):
            raise ValueError
        super().__init__()
        self.kind = kind

    async def recv(self) -> NoReturn:
        while True:
            await asyncio.Event().wait()


def make_placeholder_empty(kind: str) -> MediaStreamTrack:
    """Create a placeholder track that does not yield any frames."""
    return EmptyTrack(kind)


def make_placeholder_loop(kind: str) -> MediaStreamTrack:
    """Create a placeholder media stream."""
    if kind == "audio":
        return ToneAudioStreamTrack()
    if kind == "video":
        return ColorVideoStreamTrack()
    raise ValueError
