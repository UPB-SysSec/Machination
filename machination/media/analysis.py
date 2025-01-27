from __future__ import annotations

from math import isclose, sqrt
from typing import Sequence, cast

import numpy as np
from av.audio.frame import AudioFrame
from av.video.frame import VideoFrame
from PIL.Image import Image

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
    return cast(Color, np.average(arr, axis=(0, 1)))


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


def extract_tones(frame: AudioFrame | Sequence[AudioFrame], frequencies: list[float]) -> list[float]:
    """Return the amplitude of the given frequeny in the given audio frame or frames."""

    if isinstance(frame, AudioFrame):
        frames: Sequence[AudioFrame] = [frame]
    else:
        frames = frame

    sample_rate = frames[0].sample_rate
    if any(f.sample_rate != sample_rate for f in frames):
        raise ValueError

    arr = np.concatenate([frame.to_ndarray() for frame in frames], axis=1)
    samples = arr.shape[-1]
    fft = np.fft.fft(arr)

    ks = [(freq / sample_rate) * samples for freq in frequencies]
    if any(k >= arr.shape[-1] / 2 for k in ks):
        raise ValueError

    return [abs(complex(fft[0][round(k)])) for k in ks]


TONE_DETECTION_DIFFERENCE = 0.5


def has_tone(frame: AudioFrame | Sequence[AudioFrame], detect_freq: float, base_freq: float) -> bool | None:
    """Return whether the given frequency is more prominent than the base frequency."""
    amp_detect, amp_base = extract_tones(frame, [detect_freq, base_freq])

    if isclose(amp_detect + amp_base, 0):
        return None
    if abs(amp_detect - amp_base) / (amp_detect + amp_base) < TONE_DETECTION_DIFFERENCE:
        return None
    return amp_detect > amp_base
