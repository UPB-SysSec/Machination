from __future__ import annotations

import asyncio
import fractions
import time
from typing import NoReturn

import numpy as np
from aiortc.mediastreams import AUDIO_PTIME, AudioStreamTrack, MediaStreamError, MediaStreamTrack, VideoStreamTrack
from av.audio.frame import AudioFrame
from av.video.frame import VideoFrame


class ColorVideoStreamTrack(VideoStreamTrack):
    """
    A video track that returns an animated color placeholder.
    """

    def __init__(self, height: int = 360, width: int = 480) -> None:
        super().__init__()
        self.counter = 0
        self.num_frames = 30

        self.frames = []
        for k in range(self.num_frames):
            data_bgr = np.zeros((height, width, 3), np.uint8)
            data_bgr[:, :] = (255 * k // (self.num_frames - 1), 0, 255)

            self.frames.append(VideoFrame.from_ndarray(data_bgr, format="bgr24"))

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


class ToneAudioStreamTrack(AudioStreamTrack):
    """
    An audio track with a constant tone.
    """

    _start: float

    def __init__(self, frequency: int = 440, volume: float = 0.1) -> None:
        super().__init__()
        self.frequency = frequency
        self.volume = volume

        self._timestamp: int | None = None

    async def recv(self) -> AudioFrame:
        if self.readyState != "live":
            raise MediaStreamError

        volume = self.volume * 32767

        sample_rate = 8000
        samples = int(AUDIO_PTIME * sample_rate)

        if self._timestamp is None:
            self._timestamp = 0
            self._start = time.time()
        else:
            self._timestamp += samples
            wait = self._start + (self._timestamp / sample_rate) - time.time()
            await asyncio.sleep(wait)

        sample_ctr = np.arange(self._timestamp, self._timestamp + samples).reshape((1, samples))
        frame = AudioFrame.from_ndarray(
            (np.sin(sample_ctr * 2 * np.pi * self.frequency / sample_rate) * volume).astype("int16"),
            format="s16",
            layout="mono",
        )

        frame.pts = self._timestamp
        frame.sample_rate = sample_rate
        frame.time_base = fractions.Fraction(1, sample_rate)
        return frame


class EmptyTrack(MediaStreamTrack):
    """Simple Track implementation that does not yield any frames."""

    def __init__(self, kind: str) -> None:
        if kind not in ("audio", "video"):
            raise ValueError
        super().__init__()
        self.kind = kind

    async def recv(self) -> NoReturn:
        while True:
            await asyncio.sleep(300)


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
