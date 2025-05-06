import asyncio

import pytest
from aiortc.mediastreams import MediaStreamTrack

from machination.media.analysis import has_color, has_tone
from machination.media.receiver import BufferedMediaBlackhole, TrackRegistry
from machination.media.tracks import (
    ColorVideoStreamTrack,
    MarkableAudioStreamTrack,
    MarkableVideoStreamTrack,
    ToneAudioStreamTrack,
)
from machination.misc.async_tools import run_async


@run_async
async def test_tone_analysis() -> None:
    """Test whether analysis correctly detects tones."""
    base_freq = 440
    marker_freq = base_freq * 2.5

    track1 = ToneAudioStreamTrack(frequency=base_freq)
    track2 = ToneAudioStreamTrack(frequency=marker_freq)

    frame1 = await track1.recv()
    frame2 = await track2.recv()

    assert has_tone([frame1], base_freq, marker_freq) is True
    assert has_tone([frame1], marker_freq, base_freq) is False

    assert has_tone([frame2], marker_freq, base_freq) is True
    assert has_tone([frame2], base_freq, marker_freq) is False

    frames1 = [await track1.recv() for _ in range(10)]
    frames2 = [await track2.recv() for _ in range(10)]

    assert has_tone(frames1, base_freq, marker_freq) is True
    assert has_tone(frames1, marker_freq, base_freq) is False

    assert has_tone(frames2, marker_freq, base_freq) is True
    assert has_tone(frames2, base_freq, marker_freq) is False


@run_async
async def test_tone_analysis_inconclusive() -> None:
    """Test whether analysis correctly rejects inconclusive tones."""
    base_freq = 430
    marker_freq = 450

    track = ToneAudioStreamTrack(frequency=(base_freq + marker_freq) / 2)
    frame = await track.recv()

    assert has_tone([frame], marker_freq, base_freq) is None
    assert has_tone([frame], base_freq, marker_freq) is None

    track.volume = 0
    frame = await track.recv()

    assert has_tone([frame], marker_freq, base_freq) is None
    assert has_tone([frame], base_freq, marker_freq) is None


@run_async
async def test_video_analysis() -> None:
    """Test whether analysis correctly detects colors."""
    base_color = (0, 255, 0)
    marker_color = (255, 0, 0)

    track1 = ColorVideoStreamTrack(base_color)
    track2 = ColorVideoStreamTrack(marker_color)

    frame1 = await track1.recv()
    frame2 = await track2.recv()

    assert has_color(frame1, base_color, marker_color) is True
    assert has_color(frame1, marker_color, base_color) is False

    assert has_color(frame2, marker_color, base_color) is True
    assert has_color(frame2, base_color, marker_color) is False


@run_async
async def test_video_analysis_inconclusive() -> None:
    """Test whether analysis correctly rejects inconclusive colors."""
    base_color = (0, 255, 0)
    marker_color = (255, 0, 0)

    track = ColorVideoStreamTrack((255, 255, 255))
    frame = await track.recv()

    assert has_color(frame, base_color, marker_color) is None
    assert has_color(frame, marker_color, base_color) is None


@run_async
async def test_markable_audio_track() -> None:
    """Test whether marking and detection work for MarkableAudioStreamTrack."""
    track = MarkableAudioStreamTrack()

    assert track.is_marked(await track.recv()) is False
    track.mark()
    assert track.is_marked(await track.recv()) is True
    track.unmark()
    assert track.is_marked(await track.recv()) is False


@run_async
async def test_markable_video_track() -> None:
    """Test whether marking and detection work for MarkableVideoStreamTrack."""
    track = MarkableVideoStreamTrack()

    assert track.is_marked(await track.recv()) is False
    track.mark()
    assert track.is_marked(await track.recv()) is True
    track.unmark()
    assert track.is_marked(await track.recv()) is False


@run_async
async def test_ringbuffer() -> None:
    """Test functionality of BufferedVideoBlackhole."""

    track = MarkableVideoStreamTrack()
    receiver = BufferedMediaBlackhole(track, name="test_track")

    assert len(receiver.buffer) == 0
    assert receiver.track is track

    await receiver.start()
    await asyncio.sleep(0.5)  # 15 frames
    assert len(receiver.buffer) == 10
    assert not track.is_marked(receiver.last_video_frame)

    track.mark()
    await asyncio.sleep(0.1)  # 3 frames
    assert len(receiver.buffer) == 10
    assert track.is_marked(receiver.last_video_frame)

    with pytest.raises(TypeError):
        _ = receiver.last_audio_frame

    await receiver.stop()


@run_async
async def test_track_registry() -> None:
    """Test functionality of BufferedVideoBlackhole."""

    track = MarkableVideoStreamTrack()
    registry = TrackRegistry("test_registry")

    on_track_fired = False

    @registry.listens_to("track")
    def on_track(new_track: MediaStreamTrack) -> None:
        assert new_track is track

        nonlocal on_track_fired
        on_track_fired = True

    registry.add_track(track, "server")
    assert on_track_fired

    track.mark()
    track_entries = registry.get_entries_by_track_id(track.id)
    assert len(track_entries) == 1
    assert track_entries[0].track is track

    assert registry.get_sending_track("server", track_id=track.id) is track

    with pytest.raises(ValueError):  # noqa: PT011
        registry.get_sending_track(side="browser", track_id=track.id)
    with pytest.raises(ValueError):  # noqa: PT011
        registry.get_recorder(side=None, track_id=track.id)
