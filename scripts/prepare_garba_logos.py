from __future__ import annotations

import argparse
from hashlib import sha256
import json
from pathlib import Path
from shutil import copy2

import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFont, ImageOps


ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "static" / "assets" / "sponsors"
LOGOS = [
    ("haven-of-heat", "Haven of Heat - approved matching-height black card", "haven-of-heat-approved-card.png", None, 0, 0),
    ("personal-touch", "Personal Touch - original dark teal background retained", "personal-touch-original.png", None, 0, 0),
    ("tandoori-bites", "Tandoori Bites", "tandoori-bites.png", "black", 0, 12),
    ("seattle-samosa", "Seattle Samosa", "seattle-samosa.png", "black", 6, 24),
    ("satguru-jewellers", "Satguru Jewellers - lettering, lotus and flourishes",
     "satguru-jewellers-corrected-logo.png", "decorative", 0, 0),
    ("restopros", "RestoPros", "restopros-logo.png", "white", 4, 28),
    ("jewelry-chaniya-choli", "Jewelry | Chaniya Choli - white interior and original tilt",
     "jewelry-chaniya-choli-logo.png", "exterior-white", 20, 42),
    ("rayarc-financial", "RayArc Financial", "rayarc-financial-logo.png", "white", 4, 28),
    ("sanatan-llc", "Sanatan LLC - original artwork and transparency retained", "sanatan-llc-original.png", None, 0, 0),
]


def remove_plain_background(image: Image.Image, background: str, low: int, high: int) -> Image.Image:
    if background not in {"black", "white"} or not 0 <= low < high <= 255:
        raise ValueError("Choose black or white with thresholds 0 <= low < high <= 255.")
    pixels = np.asarray(image.convert("RGBA")).copy()
    rgb = pixels[:, :, :3].astype(np.float32)
    matte = 0 if background == "black" else 255
    distance = np.max(np.abs(rgb - matte), axis=2)
    coverage = np.clip((distance - low) / (high - low), 0, 1)
    partial = (coverage > 0) & (coverage < 1)
    # Remove the old matte from soft edges, not just their alpha, to avoid halos.
    rgb[partial] = (rgb[partial] - matte * (1 - coverage[partial, None])) / coverage[partial, None]
    pixels[:, :, :3] = np.clip(np.rint(rgb), 0, 255).astype(np.uint8)
    pixels[:, :, 3] = np.rint(pixels[:, :, 3] * coverage).astype(np.uint8)
    return Image.fromarray(pixels)


def darken_restopros_blue(image: Image.Image) -> Image.Image:
    pixels = np.array(image.convert("RGBA"))
    rgb = pixels[:, :, :3].astype(np.int16)
    blue = (rgb[:, :, 2] > rgb[:, :, 0] + 16) & (rgb[:, :, 2] > rgb[:, :, 1] + 8)
    pixels[blue, :3] = np.rint(rgb[blue] * .65).astype(np.uint8)
    return Image.fromarray(pixels)


def remove_exterior_white_background(image: Image.Image, low: int, high: int) -> Image.Image:
    prepared = remove_plain_background(image, "white", low, high)
    pixels = np.asarray(prepared).copy()
    contours, _ = cv2.findContours(
        (pixels[:, :, 3] > 100).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE,
    )
    if not contours:
        raise ValueError("No enclosing logo border was found to preserve the white interior.")
    boundary = max(contours, key=cv2.contourArea)
    if cv2.contourArea(boundary) < image.width * image.height * 0.25:
        raise ValueError("The logo border does not enclose a sufficiently large interior.")
    inside = np.zeros((image.height, image.width), dtype=np.uint8)
    cv2.drawContours(inside, [boundary], -1, 255, cv2.FILLED)
    original = np.asarray(image.convert("RGBA"))
    pixels[inside != 0] = original[inside != 0]
    return Image.fromarray(pixels)


def extract_satguru_artwork(image: Image.Image) -> Image.Image:
    if image.size != (381, 214):
        raise ValueError("Satguru extraction is calibrated for the approved 381 x 214 logo source.")
    pixels = np.asarray(image.convert("RGBA")).copy()
    rgb = pixels[:, :, :3].astype(np.float32)
    red, green, blue = rgb[:, :, 0], rgb[:, :, 1], rgb[:, :, 2]
    script = np.clip((red - np.maximum(green, blue) - 25) / 35, 0, 1)
    script *= blue > green
    script[160:] = 0
    # These source-specific regions exclude the photograph and large advertisement frame.
    regions = Image.new("L", image.size, 0)
    draw = ImageDraw.Draw(regions)
    draw.rectangle((147, 0, 263, 74), fill=255)
    draw.polygon([(222, 0), (263, 0), (263, 29)], fill=0)
    draw.rectangle((84, 125, 332, 185), fill=255)
    draw.polygon([(34, 153), (369, 153), (373, 190), (378, 213), (34, 213)], fill=255)
    draw.polygon([(3, 84), (3, 61), (12, 50), (32, 44), (69, 42),
                  (69, 47), (30, 49), (16, 54), (9, 65), (9, 77), (21, 84)], fill=255)
    gold = np.clip((red - blue - 42) / 28, 0, 1)
    gold *= np.asarray(regions) / 255
    coverage = np.maximum(script, gold)
    pixels[:, :, 3] = np.rint(pixels[:, :, 3] * coverage).astype(np.uint8)
    return Image.fromarray(pixels)


def preview_font(size: int) -> ImageFont.FreeTypeFont:
    for filename in ("arial.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(filename, size)
        except OSError:
            continue
    raise RuntimeError("Arial or DejaVu Sans is required for logo review previews.")


def preview(name: str, original: Image.Image, prepared: Image.Image) -> Image.Image:
    sheet = Image.new("RGB", (1800, 400), "#ece9e3")
    draw = ImageDraw.Draw(sheet)
    font = preview_font(23)
    draw.text((20, 8), name, fill="#292929", font=font)
    for index, (label, background, source) in enumerate((
        ("Original", "#ffffff", original),
        ("Prepared - transparency checkerboard", None, prepared),
        ("Prepared - dark background", "#35242c", prepared),
    )):
        x = index * 600
        draw.text((x + 15, 45), label, fill="#292929", font=preview_font(19))
        cell = Image.new("RGBA", (580, 310), background or "#ffffff")
        if background is None:
            checker = ImageDraw.Draw(cell)
            for y in range(0, 310, 16):
                for left in range(0, 580, 16):
                    if (left // 16 + y // 16) % 2:
                        checker.rectangle((left, y, left + 15, y + 15), fill="#d4d4d4")
        fitted = ImageOps.contain(source.convert("RGBA"), (540, 280), Image.Resampling.LANCZOS)
        cell.alpha_composite(fitted, ((580 - fitted.width) // 2, (310 - fitted.height) // 2))
        sheet.paste(cell.convert("RGB"), (x + 10, 78))
    return sheet


def prepare_pack(output: Path) -> None:
    for directory in ("originals", "prepared", "previews"):
        (output / directory).mkdir(parents=True, exist_ok=True)
    records = []
    rows = []
    for slug, name, filename, background, low, high in LOGOS:
        source = ASSETS / filename
        original_bytes = source.read_bytes()
        with Image.open(source) as opened:
            original = opened.convert("RGBA")
        if background == "exterior-white":
            prepared = remove_exterior_white_background(original, low, high)
            note = "Exterior matte removed; original white interior, tilt and border retained."
        elif background == "decorative":
            prepared = extract_satguru_artwork(original)
            note = "Original script, gold lettering, lotus, heart and flourishes extracted from decorative background."
        elif background:
            prepared = remove_plain_background(original, background, low, high)
            note = "Plain matte removed; no crop, rotation, resizing or AI redraw."
        else:
            prepared = original.copy()
            note = (
                "Approved 1024x682 review card retained byte-for-byte, with primary slogan and enlarged "
                "website, phone and email. Original extraction provenance is in review-two-main-sponsors/manifest.json."
                if slug == "haven-of-heat" else
                "Complete original image, background and existing transparency retained byte-for-byte."
            )
        if slug == "restopros":
            prepared = darken_restopros_blue(prepared)
            note += " Blue lettering and outline darkened 35%; orange flame, dimensions and alpha retained."
        if prepared.size != original.size:
            raise RuntimeError(f"Logo dimensions changed: {name}")
        original_path = output / "originals" / f"{slug}.png"
        copy2(source, original_path)
        if original_path.read_bytes() != original_bytes or source.read_bytes() != original_bytes:
            raise RuntimeError(f"Original logo changed: {name}")
        target = output / "prepared" / f"{slug}.png"
        if background is None:
            copy2(source, target)
        else:
            prepared.save(target)
        row = preview(name, original, prepared)
        row.save(output / "previews" / f"{slug}.jpg", quality=94)
        rows.append(row)
        alpha = np.asarray(prepared.getchannel("A"))
        if background and not np.any(alpha == 0):
            raise RuntimeError(f"No transparent background was produced: {name}")
        records.append({
            "name": name, "file": f"prepared/{slug}.png",
            "original": f"originals/{slug}.png", "sourceAsset": filename,
            "width": prepared.width, "height": prepared.height,
            "backgroundRemoved": background,
            "transparentPixels": int(np.count_nonzero(alpha == 0)),
            "partialAlphaPixels": int(np.count_nonzero((alpha > 0) & (alpha < 255))),
            "sourceSha256": sha256(original_bytes).hexdigest(),
            "preparedSha256": sha256(target.read_bytes()).hexdigest(),
            "note": note,
        })
        print(f"Prepared: {name} ({prepared.width} x {prepared.height})", flush=True)
    sheet = Image.new("RGB", (1800, len(rows) * 400), "#ece9e3")
    for index, row in enumerate(rows):
        sheet.paste(row, (0, index * 400))
    sheet.save(output / "logo-review.jpg", quality=94)
    (output / "manifest.json").write_text(json.dumps(records, indent=2) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Prepare individual Garba sponsor logos without changing flyer settings.")
    parser.add_argument("--output", type=Path, default=ROOT / "design-assets" / "raas-garba-logos")
    parser.add_argument("--install", action="store_true", help="Copy prepared PNGs to prepared-* sponsor assets.")
    args = parser.parse_args()
    prepare_pack(args.output)
    if args.install:
        for slug, *_ in LOGOS:
            copy2(args.output / "prepared" / f"{slug}.png", ASSETS / f"prepared-{slug}.png")


if __name__ == "__main__":
    main()
