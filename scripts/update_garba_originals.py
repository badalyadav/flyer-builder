from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import date
from pathlib import Path
import sys
from zipfile import ZIP_DEFLATED, ZipFile

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps

ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR))

from flyer_catalog import load_flyer_catalog
from flyer_service import LOGO_PATH, _format_time, create_qr_image

SOURCE_DIR = ROOT_DIR / "generated-flyers" / "raas-garba-dandiya-night"
OUTPUT_DIR = SOURCE_DIR / "original-layouts-with-sponsor"
BANNER_PATH = ROOT_DIR / "static" / "assets" / "sponsors" / "haven-of-heat-banner.png"
BRAND_CROP = (88, 140, 865, 243)
EXPECTED_SIZE = (1088, 1360)
Box = tuple[int, int, int, int]
SIMPLIFIED_OUTPUT_DIR = SOURCE_DIR / "warm-simplified"
SPONSOR_PANEL: Box = (36, 900, 1052, 1094)
EVENT_CONTACT_PANEL: Box = (36, 1260, 1052, 1328)
SIMPLIFIED_BRAND_WIDTH = 420
SIMPLIFIED_BRAND_ORIGIN = (334, 967)
SIMPLIFIED_QR_REGIONS: tuple[Box, Box] = ((52, 1106, 196, 1250), (892, 1106, 1036, 1250))
HERO_CROP: Box = (22, 260, 1066, 580)
HERO_PANEL: Box = (26, 220, 1062, 553)
WARM_THEMES = (
    ("saffron-cream", "#fff3da", "#8e241b", "#b37d25"),
    ("kumkum-gold", "#fff1d0", "#8b1825", "#b98c37"),
    ("terracotta", "#fff0df", "#8d3b25", "#b77937"),
    ("marigold", "#fff5dc", "#924015", "#bf8b25"),
    ("rosewood", "#fff0e4", "#7b2930", "#af8151"),
    ("sandalwood", "#fcf0db", "#70422a", "#ac8242"),
)


@dataclass(frozen=True)
class OriginalDesign:
    filename: str
    fees: Box
    sponsor_contacts: Box
    qr_regions: tuple[Box, Box]


DESIGNS = (
    OriginalDesign(
        "2026-10-24-dandiya-dj-bhatiya-01-kumkum-marigold-schedule-first.png",
        (233, 795, 545, 905), (346, 1155, 747, 1288),
        ((45, 1170, 147, 1272), (942, 1170, 1044, 1272)),
    ),
    OriginalDesign(
        "2026-10-24-dandiya-dj-bhatiya-02-maroon-gold-balanced.png",
        (170, 1136, 357, 1244), (384, 1056, 705, 1254),
        ((54, 1136, 159, 1244), (749, 1136, 858, 1243)),
    ),
    OriginalDesign(
        "2026-10-24-dandiya-dj-bhatiya-03-saffron-sunrise-hero-top.png",
        (186, 1129, 356, 1245), (377, 1041, 715, 1257),
        ((58, 1130, 171, 1243), (917, 1130, 1030, 1243)),
    ),
    OriginalDesign(
        "2026-10-24-dandiya-dj-bhatiya-04-navratri-orange-centered.png",
        (174, 1143, 369, 1251), (397, 1073, 691, 1258),
        ((50, 1143, 154, 1248), (936, 1143, 1040, 1248)),
    ),
    OriginalDesign(
        "2026-10-24-dandiya-dj-bhatiya-05-lotus-rose-hero-left.png",
        (559, 707, 798, 825), (225, 1089, 862, 1260),
        ((55, 1132, 173, 1250), (915, 1132, 1033, 1250)),
    ),
    OriginalDesign(
        "2026-10-24-dandiya-dj-bhatiya-06-sandalwood-schedule-first.png",
        (188, 1121, 388, 1252), (409, 1039, 682, 1261),
        ((46, 1128, 166, 1248), (922, 1128, 1042, 1248)),
    ),
)


def brand_lockup(width: int) -> Image.Image:
    with Image.open(BANNER_PATH) as banner:
        if banner.size != (1600, 500):
            raise ValueError(f"Expected the supplied 1600x500 banner, got {banner.size}.")
        brand = banner.convert("RGB").crop(BRAND_CROP)
    return ImageOps.contain(brand, (width, 103), Image.Resampling.LANCZOS)


def draw_fitted(
    draw: ImageDraw.ImageDraw,
    value: str,
    box: Box,
    *,
    preferred: int,
    minimum: int,
    fill: str,
    bold: bool = False,
    centered: bool = True,
    serif: bool = False,
) -> None:
    filename = ("georgiab.ttf" if bold else "georgia.ttf") if serif else ("arialbd.ttf" if bold else "arial.ttf")
    left, top, right, bottom = box
    for size in range(preferred, minimum - 1, -1):
        font = ImageFont.truetype(str(Path(r"C:\Windows\Fonts") / filename), size)
        bounds = draw.textbbox((0, 0), value, font=font)
        width, height = bounds[2] - bounds[0], bounds[3] - bounds[1]
        if width <= right - left and height <= bottom - top:
            x = left + ((right - left - width) / 2 if centered else 0)
            y = top + (bottom - top - height) / 2
            draw.text((x - bounds[0], y - bounds[1]), value, font=font, fill=fill)
            return
    raise ValueError(f"Text does not fit its protected panel at minimum size {minimum}: {value}")


def sponsor_contact_panel(size: tuple[int, int], contacts: list[dict[str, str]]) -> tuple[Image.Image, Box]:
    width, height = size
    panel = Image.new("RGB", size, "#050505")
    draw = ImageDraw.Draw(panel)
    draw.rounded_rectangle((1, 1, width - 2, height - 2), radius=10, outline="#c9a35b", width=2)
    compact = height < 150
    wide = width > 500
    brand = brand_lockup(min(width - 28, 380))
    brand_y = 23 if compact else 27
    brand_x = (width - brand.width) // 2
    panel.paste(brand, (brand_x, brand_y))
    logo_box = (brand_x, brand_y, brand_x + brand.width, brand_y + brand.height)
    draw_fitted(
        draw, "Proudly Sponsored By", (10, 5, width - 10, brand_y - 3),
        preferred=15 if not compact else 13, minimum=12, fill="#e8c990", bold=True,
    )
    web_top = brand_y + brand.height + 3
    draw_fitted(
        draw, "havenofheat.com | (360) 233-2867", (10, web_top, width - 10, web_top + 16),
        preferred=13, minimum=11, fill="#e8c990",
    )
    divider = web_top + 19
    draw.line((12, divider, width - 13, divider), fill="#866c41")
    phone = next(contact["value"] for contact in contacts if contact["label"] == "Phone")
    email = next(contact["value"] for contact in contacts if contact["type"] == "Email")
    priests = [contact for contact in contacts if contact["label"].startswith("Acharya")]
    if len(priests) != 2:
        raise ValueError("Both priest contacts are required.")
    if compact or wide:
        lines = [
            f"Phone: {phone} | Email: {email}",
            *[f"{contact['label']}: {contact['value']}" for contact in priests],
        ]
    else:
        lines = [
            f"Phone: {phone}",
            *[value for contact in priests for value in (contact["label"], contact["value"])],
            f"Email: {email}",
        ]
    start = divider + 3
    row_height = (height - start - 5) / len(lines)
    for index, line in enumerate(lines):
        draw_fitted(
            draw, line,
            (10, round(start + index * row_height), width - 10, round(start + (index + 1) * row_height)),
            preferred=15 if wide else 13, minimum=10 if compact else 11,
            fill="#fff3d0",
        )
    return panel, logo_box


def price_panel(size: tuple[int, int], fees: list[dict[str, str]]) -> Image.Image:
    width, height = size
    panel = Image.new("RGB", size, "#fff0cb")
    draw = ImageDraw.Draw(panel)
    lines = []
    concise_labels = {
        "General entry (age 10+)": "General (age 10+)",
        "Group (5-10, age 10+)": "Group 5-10 (age 10+)",
    }
    for fee in fees:
        price = " ".join(part for part in (fee["price"], fee["details"]) if part)
        if width >= 260:
            lines.append(f"{fee['name']} - {price}")
        else:
            name = concise_labels.get(fee["name"], fee["name"])
            if fee["details"]:
                lines.extend((name, price))
            else:
                lines.append(f"{name}: {price}")
    row_height = height / len(lines)
    for index, line in enumerate(lines):
        top, bottom = round(index * row_height), round((index + 1) * row_height)
        draw_fitted(
            draw, line, (5, top + 1, width - 5, bottom - 1),
            preferred=17, minimum=14, fill="#54120f", serif=True, centered=False,
        )
        if index:
            draw.line((4, top, width - 5, top), fill="#d6b276")
    return panel


def update_original(source: Image.Image, design: OriginalDesign, preset: dict) -> Image.Image:
    if source.size != EXPECTED_SIZE:
        raise ValueError(f"Expected original {EXPECTED_SIZE}, got {source.size}.")
    image = source.convert("RGB")
    left, top, right, bottom = design.fees
    image.paste(price_panel((right - left, bottom - top), preset["registrationFees"]), (left, top))
    left, top, right, bottom = design.sponsor_contacts
    panel, _ = sponsor_contact_panel((right - left, bottom - top), preset["contacts"])
    image.paste(panel, (left, top))
    return image


def verify_qr_codes(image: Image.Image, design: OriginalDesign, preset: dict) -> None:
    urls = (preset["registration"]["url"], preset["vendorRegistration"]["url"])
    for box, expected in zip(design.qr_regions, urls, strict=True):
        crop = np.asarray(image.crop(box))
        for scale in (1, 2, 3, 4):
            pixels = cv2.resize(crop, None, fx=scale, fy=scale, interpolation=cv2.INTER_NEAREST)
            decoded, _, _ = cv2.QRCodeDetector().detectAndDecode(pixels)
            if decoded == expected:
                break
        else:
            raise RuntimeError(f"Original QR code failed verification: {design.filename}: {expected}")


def export_batch(output_dir: Path) -> list[Path]:
    catalog = load_flyer_catalog()
    preset = next(preset for preset in catalog["presets"] if preset["id"] == "raas-garba-dandiya-night")
    output_dir.mkdir(parents=True, exist_ok=True)
    sheet = Image.new("RGB", (1088 * 3, 1408 * 2), "#f6efdf")
    sheet_draw = ImageDraw.Draw(sheet)
    paths = []
    for index, design in enumerate(DESIGNS):
        source_path = SOURCE_DIR / design.filename
        destination = output_dir / design.filename.replace("2026-10-24-dandiya-dj-bhatiya", "garba-original-layout")
        if destination.resolve() == source_path.resolve():
            raise ValueError("Updated flyers must not overwrite the approved originals.")
        with Image.open(source_path) as source:
            image = update_original(source, design, preset)
        verify_qr_codes(image, design, preset)
        image.save(destination, format="PNG", optimize=True)
        paths.append(destination)
        x, y = index % 3 * 1088, index // 3 * 1408
        sheet.paste(image, (x, y))
        draw_fitted(
            sheet_draw, f"Option {index + 1} - original layout preserved",
            (x, y + 1365, x + 1088, y + 1400),
            preferred=25, minimum=25, fill="#352019", bold=True,
        )
        print(f"Updated original layout; both original QR codes verified: {destination}", flush=True)
    sheet.save(output_dir / "original-layouts-preview.jpg", quality=92)
    with ZipFile(output_dir / "original-layouts-six-flyers.zip", "w", ZIP_DEFLATED) as archive:
        for path in paths:
            archive.write(path, arcname=path.name)
    return paths


def simplified_prices(preset: dict) -> tuple[str, str]:
    fees = {fee["name"]: fee for fee in preset["registrationFees"]}
    general = fees["General entry (age 10+)"]["price"]
    group = fees["Group (5-10, age 10+)"]["price"]
    children = fees["Children under 10"]["price"]
    seniors = fees["Seniors (age 65+)"]["price"]
    return (
        f"General (10+) {general}  |  Group 5-10 (10+) {group} per person",
        f"Children under 10: {children}  |  Seniors 65+: {seniors}",
    )


def render_simplified(source: Image.Image, preset: dict, theme: tuple[str, str, str, str]) -> Image.Image:
    if source.size != EXPECTED_SIZE:
        raise ValueError(f"Expected original {EXPECTED_SIZE}, got {source.size}.")
    _, cream, primary, gold = theme
    image = source.convert("RGB")
    garland = source.crop((0, 0, 1088, 16)).resize((1088, 30), Image.Resampling.LANCZOS)
    image.paste(garland, (0, 0))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((22, 30, 1065, 1330), radius=18, fill=cream, outline=gold, width=2)

    def text(value: str, box: Box, size: int, *, bold: bool = False, serif: bool = False, color: str | None = None) -> None:
        draw_fitted(
            draw, value, box, preferred=size, minimum=size,
            fill=color or primary, bold=bold, serif=serif,
        )

    text("Redmond Hindu Temple & Culture Center", (150, 40, 1030, 68), 21, bold=True, serif=True)
    with Image.open(LOGO_PATH) as organizer:
        logo = ImageOps.contain(organizer.convert("RGB"), (88, 88), Image.Resampling.LANCZOS)
    image.paste(logo, (52, 88))
    text("Raas Garba &", (160, 75, 1030, 130), 54, bold=True, serif=True)
    text("Dandiya Night", (160, 130, 1030, 185), 54, bold=True, serif=True)
    text(preset["event"]["subtitle"], (150, 185, 1030, 213), 21, bold=True)

    left, top, right, bottom = HERO_PANEL
    hero = ImageOps.fit(source.crop(HERO_CROP).convert("RGB"), (right - left, bottom - top), Image.Resampling.LANCZOS)
    image.paste(hero, (left, top))
    draw.line((left, bottom + 1, right, bottom + 1), fill=gold, width=3)

    draw.rounded_rectangle((36, 565, 1052, 623), radius=10, fill=primary)
    occurrence = preset["occurrence"]
    event_date = date.fromisoformat(occurrence["startDate"])
    date_label = f"{event_date:%A, %B} {event_date.day}, {event_date.year}"
    timing = f"{_format_time(occurrence['startTime'])} - {_format_time(occurrence['endTime'])}"
    text(f"{date_label}  |  {timing}", (48, 572, 1040, 615), 26, bold=True, color=cream)
    text(preset["venue"]["name"], (48, 636, 1040, 671), 28, bold=True, serif=True)
    text(preset["venue"]["address"], (48, 674, 1040, 699), 19)

    highlights = (
        ((208, 964, 365, 1073), "Vegetarian food"),
        ((385, 964, 540, 1073), "Diwali Bazaar"),
        ((565, 964, 700, 1073), "Photo booth"),
        ((740, 964, 880, 1073), "Games & prizes"),
        ((910, 964, 1055, 1073), "Dandiya $5"),
    )
    for index, (crop, caption) in enumerate(highlights):
        x = 42 + index * 202
        tile = ImageOps.contain(source.crop(crop).convert("RGB"), (90, 62), Image.Resampling.LANCZOS)
        image.paste(tile, (x + (188 - tile.width) // 2, 715))
        text(caption, (x, 781, x + 188, 806), 17, bold=True)

    draw.rounded_rectangle((36, 818, 1052, 888), radius=10, fill=primary)
    paid, free = simplified_prices(preset)
    text(paid, (48, 824, 1040, 851), 23, bold=True, color=cream)
    text(free, (48, 855, 1040, 882), 20, color=cream)

    draw.rounded_rectangle(SPONSOR_PANEL, radius=14, fill="#000000", outline=gold, width=3)
    text(preset["sponsorship"]["heading"], (60, 917, 1028, 945), 20, bold=True, color="#e8c990")
    image.paste(brand_lockup(SIMPLIFIED_BRAND_WIDTH), SIMPLIFIED_BRAND_ORIGIN)
    text("havenofheat.com  |  (360) 233-2867", (60, 1041, 1028, 1070), 20, color="#e8c990")

    urls = (preset["registration"]["url"], preset["vendorRegistration"]["url"])
    for url, (left, top, right, _) in zip(urls, SIMPLIFIED_QR_REGIONS, strict=True):
        image.paste(create_qr_image(url, right - left), (left, top))
    text("Entry tickets", (214, 1131, 494, 1165), 24, bold=True, serif=True)
    text("Scan to book", (214, 1170, 494, 1198), 19)
    text("Diwali Bazaar vendors", (567, 1131, 874, 1165), 22, bold=True, serif=True)
    text("Scan to reserve a stall", (567, 1170, 874, 1198), 19)

    draw.line((36, EVENT_CONTACT_PANEL[1], 1052, EVENT_CONTACT_PANEL[1]), fill=gold, width=2)
    contacts = preset["contacts"]
    phone = next(contact["value"] for contact in contacts if contact["label"] == "Phone")
    email = next(contact["value"] for contact in contacts if contact["type"] == "Email")
    text(f"EVENT CONTACTS  |  {phone}  |  {email}", (48, 1265, 1040, 1284), 16, bold=True)
    priests = [contact for contact in contacts if contact["label"].startswith("Acharya")]
    if len(priests) != 2:
        raise ValueError("Both priest contacts are required.")
    for index, contact in enumerate(priests):
        y = 1288 + index * 19
        text(f"{contact['label']}: {contact['value']}", (48, y, 1040, y + 18), 16)
    return image


def export_simplified_batch(output_dir: Path) -> list[Path]:
    preset = next(p for p in load_flyer_catalog()["presets"] if p["id"] == "raas-garba-dandiya-night")
    output_dir.mkdir(parents=True, exist_ok=True)
    source_path = SOURCE_DIR / DESIGNS[0].filename
    sheet = Image.new("RGB", (1088 * 3, 1408 * 2), "#fff3da")
    sheet_draw = ImageDraw.Draw(sheet)
    paths = []
    qr_design = OriginalDesign("simplified", (0, 0, 0, 0), SPONSOR_PANEL, SIMPLIFIED_QR_REGIONS)
    with Image.open(source_path) as source:
        for index, theme in enumerate(WARM_THEMES):
            image = render_simplified(source, preset, theme)
            verify_qr_codes(image, qr_design, preset)
            path = output_dir / f"garba-simple-{index + 1:02d}-{theme[0]}.png"
            image.save(path, format="PNG", optimize=True)
            paths.append(path)
            x, y = index % 3 * 1088, index // 3 * 1408
            sheet.paste(image, (x, y))
            draw_fitted(
                sheet_draw, f"Option {index + 1} - {theme[0]}",
                (x, y + 1365, x + 1088, y + 1400),
                preferred=25, minimum=25, fill=theme[2], bold=True,
            )
            print(f"Saved simplified stacked flyer; both QR codes verified: {path}", flush=True)
    sheet.save(output_dir / "warm-simplified-preview.jpg", quality=92)
    with ZipFile(output_dir / "warm-simplified-six-flyers.zip", "w", ZIP_DEFLATED) as archive:
        for path in paths:
            archive.write(path, arcname=path.name)
    return paths


def main() -> int:
    parser = argparse.ArgumentParser(description="Prepare Garba flyers with exact sponsor branding from approved artwork; no image-generation requests.")
    parser.add_argument("--simplified", action="store_true", help="Use the first approved stacked layout, concise copy, a dedicated sponsor panel, and a separate event-contact footer in six warm palettes.")
    parser.add_argument("--output-dir", type=Path)
    args = parser.parse_args()
    if args.simplified:
        paths = export_simplified_batch(args.output_dir or SIMPLIFIED_OUTPUT_DIR)
    else:
        paths = export_batch(args.output_dir or OUTPUT_DIR)
    print(f"Completed {len(paths)} flyers, preview, and ZIP.", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
