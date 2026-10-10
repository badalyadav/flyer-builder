from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT_DIR = Path(__file__).resolve().parents[1]
DEFAULT_SOURCE = (
    ROOT_DIR
    / "generated-flyers"
    / "mata-ka-jagran"
    / "mata-ka-jagran-kumkum-marigold.png"
)
DEFAULT_OUTPUT_DIR = ROOT_DIR / "generated-flyers" / "mata-ka-jagran" / "family-variants"
EXPECTED_SIZE = (1088, 1360)
HEADER_BOX = (407, 1096, 681, 1131)
SPONSOR_BOX = (113, 1124, 975, 1219)


@dataclass(frozen=True)
class FamilyVariant:
    slug: str
    lines: tuple[str, ...]


FAMILY_VARIANTS = (
    FamilyVariant("mahajan-family", ("Sudha Mahajan • Rahul Gupta",)),
    FamilyVariant(
        "seth-family",
        ("Vinod Seth • Rohit Seth • Sumi Seth", "Shagun Seth • Shubh Seth"),
    ),
    FamilyVariant(
        "raj-family",
        ("Rohit Raj • Manisha Raj", "Ishaani Raj • Ishika Raj"),
    ),
    FamilyVariant(
        "bansal-sugandha-family",
        ("Deepak Bansal • Sugandha Bansal", "Ishan Bansal • Ishita Bansal"),
    ),
    FamilyVariant(
        "bansal-garima-family",
        ("Deepak Bansal • Garima Bansal", "Dhruv Bansal • Aryan Bansal"),
    ),
)
MASTER_GROUPS = (
    ("Sudha Mahajan", "Rahul Gupta"),
    ("Vinod Seth", "Rohit Seth", "Sumi Seth", "Shagun Seth", "Shubh Seth"),
    ("Rohit Raj", "Manisha Raj", "Ishaani Raj", "Ishika Raj"),
    ("Deepak Bansal", "Sugandha Bansal", "Ishan Bansal", "Ishita Bansal"),
    ("Deepak Bansal", "Garima Bansal", "Dhruv Bansal", "Aryan Bansal"),
)


def _font(size: int) -> ImageFont.FreeTypeFont:
    candidates = (
        Path(r"C:\Windows\Fonts\georgiab.ttf"),
        Path(r"C:\Windows\Fonts\cambria.ttc"),
    )
    for candidate in candidates:
        if candidate.is_file():
            return ImageFont.truetype(str(candidate), size)
    raise FileNotFoundError("A supported Windows serif font was not found.")


def _centered_text(
    draw: ImageDraw.ImageDraw,
    box: tuple[int, int, int, int],
    lines: tuple[str, ...],
    font: ImageFont.FreeTypeFont,
    fill: str,
    spacing: int,
) -> None:
    left, top, right, bottom = box
    line_boxes = [draw.textbbox((0, 0), line, font=font) for line in lines]
    heights = [line_box[3] - line_box[1] for line_box in line_boxes]
    total_height = sum(heights) + spacing * (len(lines) - 1)
    y = top + (bottom - top - total_height) / 2

    for line, line_box, height in zip(lines, line_boxes, heights, strict=True):
        width = line_box[2] - line_box[0]
        x = left + (right - left - width) / 2
        draw.text((x, y - line_box[1]), line, font=font, fill=fill)
        y += height + spacing


def _paint_sponsor_panel(draw: ImageDraw.ImageDraw) -> None:
    left, top, right, bottom = SPONSOR_BOX
    for y in range(top, bottom + 1):
        ratio = (y - top) / (bottom - top)
        red = round(255 - 5 * ratio)
        green = round(246 - 8 * ratio)
        blue = round(216 - 14 * ratio)
        draw.line((left, y, right, y), fill=(red, green, blue))


def create_corrected_master(source: Image.Image) -> Image.Image:
    image = source.copy()
    draw = ImageDraw.Draw(image)
    _paint_sponsor_panel(draw)

    group_boxes = (
        (120, 1135, 284, 1216),
        (291, 1135, 455, 1216),
        (462, 1135, 626, 1216),
        (633, 1135, 797, 1216),
        (804, 1135, 968, 1216),
    )
    for box, lines in zip(group_boxes, MASTER_GROUPS, strict=True):
        _centered_text(draw, box, lines, _font(11), "#971515", spacing=2)
    for x in (287, 458, 629, 800):
        draw.line((x, 1140, x, 1211), fill="#d8911b", width=1)

    draw.rounded_rectangle(HEADER_BOX, radius=8, fill="#a90909")
    _centered_text(
        draw,
        HEADER_BOX,
        ("Sponsored equally by",),
        _font(19),
        "#ffe6a0",
        spacing=0,
    )
    return image


def create_variant(source: Image.Image, variant: FamilyVariant) -> Image.Image:
    image = source.copy()
    draw = ImageDraw.Draw(image)
    _paint_sponsor_panel(draw)

    left, top, right, bottom = SPONSOR_BOX
    font_size = 25 if len(variant.lines) == 1 else 23
    _centered_text(
        draw,
        (left + 25, top + 8, right - 25, bottom - 8),
        variant.lines,
        _font(font_size),
        "#971515",
        spacing=5,
    )

    draw.rounded_rectangle(HEADER_BOX, radius=8, fill="#a90909")
    _centered_text(
        draw,
        HEADER_BOX,
        ("Sponsored by",),
        _font(22),
        "#ffe6a0",
        spacing=0,
    )
    return image


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Create family-specific variants from the approved Mata Ka Jagran flyer."
    )
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    args = parser.parse_args()

    with Image.open(args.source) as opened_source:
        source = opened_source.convert("RGB")
    if source.size != EXPECTED_SIZE:
        parser.error(
            f"source must be {EXPECTED_SIZE[0]}x{EXPECTED_SIZE[1]}, got "
            f"{source.width}x{source.height}"
        )

    args.output_dir.mkdir(parents=True, exist_ok=True)
    source = create_corrected_master(source)
    source.save(args.source, format="PNG", optimize=True)
    print(args.source)
    for variant in FAMILY_VARIANTS:
        destination = args.output_dir / f"mata-ka-jagran-{variant.slug}.png"
        create_variant(source, variant).save(destination, format="PNG", optimize=True)
        print(destination)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
