from __future__ import annotations

import asyncio
from typing import NoReturn

import numpy as np
from aiortc.contrib.media import MediaPlayer
from aiortc.mediastreams import MediaStreamTrack, VideoStreamTrack
from av.video.frame import VideoFrame


class ColorVideoStreamTrack(VideoStreamTrack):
    """
    A video track that returns an animated color placeholder.
    """

    def __init__(self) -> None:
        super().__init__()
        self.counter = 0
        self.num_frames = 30
        height, width = 480, 640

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
    if kind == "audio":
        player = MediaPlayer("media/Local Forecast.mp3", loop=True)
        return player.audio
    if kind == "video":
        return ColorVideoStreamTrack()
    raise ValueError
