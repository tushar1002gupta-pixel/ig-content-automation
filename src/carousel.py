"""
Renders simple text-slide carousel images with Pillow (free, no API
key). Matches the "bold hook slide, one idea per slide, save-this
closing slide" format from the content strategy.
"""

import os
import textwrap
from PIL import Image, ImageDraw, ImageFont

WIDTH, HEIGHT = 1080, 1350  # 4:5, Instagram's tallest standard feed ratio

PALETTE = {
    "bg": (18, 20, 24),
    "accent": (90, 200, 160),
    "text": (240, 240, 240),
}

_FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
]


def _font(size: int) -> ImageFont.FreeTypeFont:
    for path in _FONT_CANDIDATES:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def _render_slide(text: str, index: int, total: int, out_path: str):
    img = Image.new("RGB", (WIDTH, HEIGHT), PALETTE["bg"])
    draw = ImageDraw.Draw(img)

    is_hook = index == 0
    is_last = index == total - 1
    font_size = 90 if is_hook else 64
    font = _font(font_size)

    wrapped = textwrap.fill(text, width=18 if is_hook else 24)
    bbox = draw.multiline_textbbox((0, 0), wrapped, font=font, spacing=14)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    x = (WIDTH - tw) / 2
    y = (HEIGHT - th) / 2
    draw.multiline_text((x, y), wrapped, font=font, fill=PALETTE["text"],
                         align="center", spacing=14)

    # accent bar
    draw.rectangle([(0, HEIGHT - 16), (WIDTH, HEIGHT)], fill=PALETTE["accent"])

    # slide counter
    counter_font = _font(32)
    draw.text((40, 40), f"{index + 1}/{total}", font=counter_font, fill=PALETTE["accent"])

    img.save(out_path, quality=92)


def build_carousel(slides: list, out_dir: str) -> list:
    os.makedirs(out_dir, exist_ok=True)
    paths = []
    for i, text in enumerate(slides):
        dest = os.path.join(out_dir, f"slide_{i}.jpg")
        _render_slide(text, i, len(slides), dest)
        paths.append(dest)
    return paths


def build_single_image(headline: str, out_dir: str) -> str:
    dest = os.path.join(out_dir, "single.jpg")
    _render_slide(headline, 0, 1, dest)
    return dest
