from __future__ import annotations

from math import isclose, sqrt
from typing import TYPE_CHECKING, Any, Sequence, cast

import numpy as np
from av.audio.frame import AudioFrame
from av.video.frame import VideoFrame
from PIL.Image import Image

if TYPE_CHECKING:
    from machination.types import Color


def average_color(frame: VideoFrame | Image) -> Color:
    """Calculate the average color of the given video frame or image."""
    if isinstance(frame, Image):
        if frame.mode != "RGB":
            frame = frame.convert(mode="RGB")
        arr = np.array(frame)
    elif isinstance(frame, VideoFrame):
        arr = frame.to_ndarray(format="rgb24")
    else:
        raise TypeError
    return cast("Color", np.average(arr, axis=(0, 1)))


def color_distance(color1: Color, color2: Color) -> float:
    """Normalized distance between two colors."""
    diff = (np.asarray(color2) - np.asarray(color1)) / 255
    return sqrt(np.dot(diff, diff))


def has_color(frame: VideoFrame | Image, detect_color: Color, base_color: Color) -> bool | None:
    """Return whether the given video frame or image has the given average color."""
    distance_ref = color_distance(base_color, detect_color)

    avg_color = average_color(frame)
    distance_nomark = color_distance(avg_color, base_color)
    distance_mark = color_distance(avg_color, detect_color)

    if distance_mark < 0.25 * distance_ref:
        return True
    if distance_nomark < 0.25 * distance_ref:
        return False

    # The stream does not match either of the marker colors.
    return None


def prepare_tone_frame(
    frequency: float,
    sample_rate: int,
    samples: int,
    volume: float = 1,
    sample_offset: int = 0,
) -> np.ndarray[Any, Any]:
    """Prepare a sine with the given parameters."""
    sample_ctr = np.arange(sample_offset, sample_offset + samples).reshape((1, samples))
    return cast("np.ndarray[Any, Any]", np.sin(sample_ctr * 2 * np.pi * frequency / sample_rate) * volume)


def extract_channels(frame: AudioFrame) -> np.ndarray[Any, Any]:
    """Extract all audio channels from the given frame in planar format."""
    if frame.format.is_planar:
        planes = frame.to_ndarray()
    else:
        # In packed format, the channels are interleaved.
        ch = len(frame.layout.channels)
        plane_data = frame.to_ndarray()[0]
        planes = np.asarray([plane_data[i::ch] for i in range(ch)])
    return planes


def extract_tones(frame: AudioFrame | Sequence[AudioFrame], frequencies: list[float]) -> list[float]:
    """Return the amplitude of the given frequency in the given audio frame or frames."""
    frame = merge_audio_frames(frame)

    arr = extract_channels(frame)[0]
    samples = arr.shape[-1]
    sample_rate = frame.sample_rate
    fft = np.fft.fft(arr)

    cmp_ffts = [
        np.fft.fft(
            prepare_tone_frame(frequency=f, sample_rate=sample_rate, samples=samples, volume=32767).astype("int16")[0]
        )
        for f in frequencies
    ]

    ks = [(freq / sample_rate) * samples for freq in frequencies]
    if any(k >= arr.shape[-1] / 2 for k in ks):
        raise ValueError

    return [abs(complex(fft[round(k)])) / abs(complex(cmp_fft[round(k)])) for k, cmp_fft in zip(ks, cmp_ffts)]


TONE_DETECTION_DIFFERENCE = 0.5


def has_tone(frame: AudioFrame | Sequence[AudioFrame], detect_freq: float, base_freq: float) -> bool | None:
    """Return whether the given frequency is more prominent than the base frequency."""
    amp_detect, amp_base = extract_tones(frame, [detect_freq, base_freq])

    if isclose(amp_detect + amp_base, 0):
        return None
    if abs(amp_detect - amp_base) / (amp_detect + amp_base) < TONE_DETECTION_DIFFERENCE:
        return None
    return amp_detect > amp_base


def merge_audio_frames(frames: AudioFrame | Sequence[AudioFrame]) -> AudioFrame:
    """Merge a list of frames into a single AudioFrame instance."""
    if isinstance(frames, AudioFrame):
        return frames

    if len(frames) == 0:
        raise ValueError

    sample_rate = frames[0].sample_rate
    a_format = frames[0].format
    layout = frames[0].layout

    for frame in frames[1:]:
        if frame.format.name != frames[0].format.name or frame.sample_rate != frames[0].sample_rate:
            raise ValueError

    sample_rate = frames[0].sample_rate
    if any(f.sample_rate != sample_rate for f in frames):
        raise ValueError

    arr = np.concatenate([extract_channels(frame) for frame in frames], axis=-1)

    frame = AudioFrame.from_ndarray(arr, a_format.name, layout.name)
    frame.sample_rate = sample_rate
    return frame


def get_volume(frame: AudioFrame) -> float:
    """Return the volume of the data in an audio frame."""
    channels = extract_channels(frame).astype(float)

    results: list[float] = [(np.mean(np.sqrt(chan * chan))) for chan in channels]
    return max(results)
