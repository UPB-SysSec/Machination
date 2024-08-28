from __future__ import annotations

import asyncio
import logging
from typing import TYPE_CHECKING, Any

from aiortc.mediastreams import MediaStreamError

if TYPE_CHECKING:
    from aiortc.mediastreams import MediaStreamTrack

logger = logging.getLogger(__name__)


class MediaBlackhole:
    """
    A media sink that consumes and discards all media and periodically logs the number of consumed frames.
    """

    def __init__(self, name: str, log_interval: int = 300) -> None:
        self.__tracks: dict[MediaStreamTrack, Any] = {}
        self._name = name
        self._log_interval = log_interval

    def addTrack(self, track: MediaStreamTrack) -> None:  # noqa: N802
        """
        Add a track whose media should be discarded.

        :param track: A :class:`aiortc.MediaStreamTrack`.
        """
        if track not in self.__tracks:
            self.__tracks[track] = None

    async def start(self) -> None:
        """
        Start discarding media.
        """
        for track, task in self.__tracks.items():
            if task is None:
                self.__tracks[track] = asyncio.ensure_future(self._consume(track))

    async def stop(self) -> None:
        """
        Stop discarding media.
        """
        for task in self.__tracks.values():
            if task is not None:
                task.cancel()
        self.__tracks = {}

    async def _consume(self, track: MediaStreamTrack) -> None:
        i = 0
        while True:
            try:
                await track.recv()
                i += 1
                if i % self._log_interval == 0:
                    self.__log("Received %i frames on %s", i, track)
            except MediaStreamError:
                return

    def __log(self, fmt: str, *args: Any) -> None:
        logger.info("MediaBlackhole(%s): " + fmt, self._name, *args)  # noqa: G003
