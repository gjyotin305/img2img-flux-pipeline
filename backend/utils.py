"""
Utility helpers for image encoding / decoding and request validation.
"""

import base64
import io
from typing import Tuple

from PIL import Image


# ---------------------------------------------------------------------------
# Image I/O
# ---------------------------------------------------------------------------

def pil_to_base64(image: Image.Image, fmt: str = "PNG") -> str:
    """Encode a PIL image to a base64 string (data-URI ready)."""
    buffer = io.BytesIO()
    image.save(buffer, format=fmt)
    encoded = base64.b64encode(buffer.getvalue()).decode("utf-8")
    return f"data:image/{fmt.lower()};base64,{encoded}"


def base64_to_pil(data: str) -> Image.Image:
    """
    Decode a base64 string (with or without data-URI header) to a PIL image.
    """
    if "," in data:
        # Strip data-URI prefix: "data:image/png;base64,<payload>"
        data = data.split(",", 1)[1]
    raw = base64.b64decode(data)
    return Image.open(io.BytesIO(raw))


def bytes_to_pil(raw: bytes) -> Image.Image:
    """Decode raw image bytes to a PIL image."""
    return Image.open(io.BytesIO(raw))


# ---------------------------------------------------------------------------
# Dimension helpers
# ---------------------------------------------------------------------------

def snap_to_multiple(value: int, multiple: int = 16) -> int:
    """Round *value* up to the nearest multiple (FLUX requires multiples of 16)."""
    return ((value + multiple - 1) // multiple) * multiple


def fit_dimensions(
    original_width: int,
    original_height: int,
    max_side: int = 1024,
    multiple: int = 16,
) -> Tuple[int, int]:
    """
    Scale the image so that neither side exceeds *max_side*, then snap both
    dimensions to the nearest multiple of *multiple*.
    """
    scale = min(max_side / original_width, max_side / original_height, 1.0)
    new_w = snap_to_multiple(int(original_width * scale), multiple)
    new_h = snap_to_multiple(int(original_height * scale), multiple)
    return new_w, new_h
