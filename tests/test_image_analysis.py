from PIL import Image

from machination.media.analysis import has_color
from machination.misc.async_tools import run_async


@run_async
async def test_video_analysis() -> None:
    """Test whether analysis correctly detects colors for PIL images."""
    base_color = (0, 255, 0)
    marker_color = (255, 0, 0)
    other_color = (255, 255, 255)

    image1 = Image.new("RGB", size=(360, 240), color=base_color)
    image2 = Image.new("RGBA", size=(360, 240), color=marker_color)

    assert has_color(image1, base_color, marker_color) is True
    assert has_color(image1, marker_color, base_color) is False

    assert has_color(image2, marker_color, base_color) is True
    assert has_color(image2, base_color, marker_color) is False

    assert has_color(image1, marker_color, other_color) is None
    assert has_color(image2, base_color, other_color) is None
