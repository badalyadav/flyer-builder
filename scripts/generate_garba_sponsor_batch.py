from __future__ import annotations

import argparse
import base64
import json
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from pathlib import Path
import sys
from zipfile import ZipFile, ZIP_DEFLATED

from dotenv import load_dotenv
from openai import OpenAI
from PIL import Image, ImageDraw, ImageFont, ImageOps

ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR))

from flyer_catalog import load_flyer_catalog
from flyer_service import (
    LOGO_PATH,
    MODEL,
    QUALITY,
    TEMPLATE_BACKGROUNDS,
    _build_qr_template,
    _png_stream,
    compile_prompt,
    create_qr_image,
    generate_flyer,
    validate_request,
)
import cv2
import numpy as np
from scripts.generate_navratri_batch import build_payload

BANNER_PATH = ROOT_DIR / "static" / "assets" / "sponsors" / "haven-of-heat-banner.png"
OUTPUT_DIR = ROOT_DIR / "generated-flyers" / "raas-garba-dandiya-night" / "haven-of-heat"
FRESH_OUTPUT_DIR = ROOT_DIR / "generated-flyers" / "raas-garba-dandiya-night" / "fresh-balanced"
SPONSOR_BOX = (382, 1082, 706, 1318)
FOOTER_TOPS = {
    "kumkum-marigold": 988,
    "maroon-gold": 1020,
    "peacock-jewel": 1015,
    "saffron-sunrise": 1008,
    "temple-jade": 1028,
    "evening-aarti": 1000,
}
FINAL_QR_REGIONS = ((36, 1153, 195, 1312), (810, 1153, 969, 1312))
VARIANTS = (
    ("kumkum-marigold", "schedule-first", "A radiant marigold courtyard with swirling embroidered chaniya cholis, warm lanterns, and intricate crimson-and-gold textile borders."),
    ("maroon-gold", "balanced", "A regal deep-maroon palace courtyard, gold arches, glowing diyas, and an energetic circular Garba formation."),
    ("peacock-jewel", "hero-top", "An elegant peacock-teal festival pavilion with jewel-blue accents, vibrant multicolored dancers, and delicate gold filigree."),
    ("saffron-sunrise", "centered", "An inviting ivory-and-saffron illustrated festival with floral torans, sunset light, joyous dandiya pairs, and airy refined panels."),
    ("temple-jade", "balanced", "A lush temple-jade garden celebration with mango leaves, brass bells, warm cream panels, and richly embroidered festive clothing."),
    ("evening-aarti", "hero-top", "A luminous indigo evening celebration under strings of warm lights, restrained vermilion accents, sparkling gold ornament, and expressive dancing figures."),
)
SPONSOR_DIRECTION = (
    "SPONSOR LAYOUT: The supplied canvas already contains a finished black-and-gold "
    "Haven of Heat sponsor card at pixel rectangle (382,1082)-(706,1318). Keep this exact "
    "card in the lower center, between the attendee QR panel on the left and vendor QR "
    "panel on the right, like the layout reference. Leave this rectangle exclusively "
    "for the sponsor; no other copy, contacts, artwork, or QR codes may overlap it. "
    "The sponsor heading is exactly 'Proudly Sponsored By'. Never use the words "
    "'Platinum', 'Platinum Sponsor', or 'Platinum Sponsors'. Do not repeat the sponsor "
    "elsewhere. The sponsor banner is a brand reference only: do not reproduce its QR "
    "code or add a third QR code. Preserve the black background, white house/heat logo, "
    "white brand name, and restrained gold typography of the card. Reserve a separate "
    "readable full-width contact strip ABOVE the bottom three-column registration/"
    "sponsor/vendor row, with all four event contact lines supplied in the copy. "
    "Place the current ticket tiers in the lower-left registration column, and the "
    "vendor invitation in the lower-right column. Keep all six Event Highlights, "
    "including DJ Bhatiya and the exact dandiya sticks price of $5, above that strip. "
    "Keep both protected white QR squares unchanged and isolated by dark gutters. "
)


def make_sponsor_card() -> Image.Image:
    left, top, right, bottom = SPONSOR_BOX
    card = Image.new("RGB", (right - left, bottom - top), "#050505")
    draw = ImageDraw.Draw(card)
    draw.rounded_rectangle((1, 1, card.width - 2, card.height - 2), radius=12, outline="#d4ad68", width=3)
    draw.rounded_rectangle((6, 6, card.width - 7, card.height - 7), radius=9, outline="#866c41", width=1)
    font_path = Path(r"C:\Windows\Fonts\arial.ttf")
    bold_path = Path(r"C:\Windows\Fonts\arialbd.ttf")
    if not font_path.is_file() or not bold_path.is_file():
        raise FileNotFoundError("Arial regular and bold fonts are required for the sponsor card.")

    def text(y: int, value: str, size: int, color: str, *, bold: bool = False) -> None:
        font = ImageFont.truetype(str(bold_path if bold else font_path), size)
        draw.text((card.width / 2, y), value, font=font, fill=color, anchor="mt")

    text(15, "PROUDLY SPONSORED BY", 16, "#e8c990", bold=True)
    draw.line((48, 40, card.width - 48, 40), fill="#866c41", width=1)
    with Image.open(BANNER_PATH) as banner:
        if banner.size != (1600, 500):
            raise ValueError(f"Expected the supplied 1600x500 sponsor banner, got {banner.size}.")
        # Preserve both the supplied mark and its lettering without redrawing either.
        mark = banner.convert("RGB").crop((88, 140, 193, 242))
        wordmark = banner.convert("RGB").crop((214, 174, 851, 243))
    mark.thumbnail((54, 54), Image.Resampling.LANCZOS)
    card.paste(mark, ((card.width - mark.width) // 2, 49))
    wordmark.thumbnail((268, 38), Image.Resampling.LANCZOS)
    card.paste(wordmark, ((card.width - wordmark.width) // 2, 111))
    text(150, "America's trusted sauna and", 13, "#e8c990")
    text(168, "cold plunge partner", 13, "#e8c990")
    text(193, "havenofheat.com", 17, "#ffffff", bold=True)
    text(216, "(360) 233-2867", 13, "#e8c990")
    return card


def make_template(payload: dict) -> tuple[BytesIO, BytesIO]:
    template_stream, mask_stream = _build_qr_template(validate_request(payload))
    with Image.open(template_stream) as source:
        template = source.convert("RGBA")
    with Image.open(mask_stream) as source:
        mask = source.convert("RGBA")
    template.paste(make_sponsor_card(), SPONSOR_BOX[:2])
    left, top, right, bottom = SPONSOR_BOX
    ImageDraw.Draw(mask).rectangle((left, top, right - 1, bottom - 1), fill=(255, 255, 255, 255))
    return _png_stream(template, "garba-sponsor-template.png"), _png_stream(mask, "garba-sponsor-mask.png")


def finish_flyer(image_bytes: bytes, payload: dict) -> bytes:
    request = validate_request(payload)
    with Image.open(BytesIO(image_bytes)) as source:
        if source.size != (1088, 1360):
            raise RuntimeError(f"Expected 1088x1360 artwork, got {source.size}.")
        image = source.convert("RGB")
    draw = ImageDraw.Draw(image)
    background = TEMPLATE_BACKGROUNDS[request.palette]
    top = FOOTER_TOPS[request.palette]
    draw.rectangle((20, top, 1067, 1343), fill=background)
    draw.rounded_rectangle((22, top + 2, 1065, 1078), radius=10, fill=background, outline="#d4ad68", width=2)

    def text(x: int, y: int, value: str, size: int, *, bold: bool = False, center: bool = False, color: str = "#fff3d0") -> None:
        path = r"C:\Windows\Fonts\arialbd.ttf" if bold else r"C:\Windows\Fonts\arial.ttf"
        font = ImageFont.truetype(path, size)
        draw.text((x, y), value, font=font, fill=color, anchor="mt" if center else "lt")

    contact_y = top + max(1, (1078 - top - 48) // 2)
    contacts = request.content["contacts"]
    text(544, contact_y, f"Phone: {contacts[0]['value']}   |   Email: {contacts[3]['value']}", 16, center=True, bold=True)
    for offset, contact in enumerate(contacts[1:3], 1):
        text(544, contact_y + offset * 16, f"{contact['label']}: {contact['value']}", 16, center=True)
    for box in ((22, 1082, 376, 1318), (712, 1082, 1065, 1318)):
        draw.rounded_rectangle(box, radius=10, fill=background, outline="#d4ad68", width=2)
    text(199, 1093, "Registration is open.", 22, bold=True, center=True)
    text(199, 1121, "Scan to register attendees", 16, center=True)
    text(199, 1135, "and purchase entry tickets.", 16, center=True)
    for index, fee in enumerate(request.content["registrationFees"]):
        y = 1166 + index * 36
        text(205, y, fee["name"], 14)
        price = " ".join(part for part in (fee["price"], fee["details"]) if part)
        text(205, y + 16, price, 14, bold=True)
    text(889, 1093, "Diwali Bazaar vendors", 22, bold=True, center=True)
    text(889, 1121, "Showcase your products and services.", 15, center=True)
    text(889, 1135, "Scan to reserve a stall and join us.", 15, center=True)
    qr_urls = (request.content["registration"]["url"], request.content["vendorRegistration"]["url"])
    for url, region in zip(qr_urls, FINAL_QR_REGIONS, strict=True):
        left, qr_top, right, _ = region
        image.paste(create_qr_image(url, right - left), (left, qr_top))
        decoded, _, _ = cv2.QRCodeDetector().detectAndDecode(np.asarray(image.crop(region)))
        if decoded != url:
            raise RuntimeError(f"The final registration QR code could not be verified: {url}")
    image.paste(make_sponsor_card(), SPONSOR_BOX[:2])
    draw.line((25, 1323, 1063, 1323), fill="#d4ad68", width=2)
    text(544, 1329, request.content["footer"], 17, center=True, bold=True)
    return _png_stream(image, "sponsored-garba.png").getvalue()


def generate_variant(index: int, preset: dict, organization: dict, output_dir: Path, reference: Path | None) -> Path:
    palette, layout, direction = VARIANTS[index]
    payload = build_payload(preset, organization)
    payload.update(palette=palette, layout=layout)
    payload["visualSubject"] += "\n" + SPONSOR_DIRECTION + "\nDistinct design direction: " + direction
    prompt = compile_prompt(payload)["prompt"]
    if reference:
        prompt += (
            "\nThe final reference image demonstrates the desired lower-center sponsor "
            "placement only. Use the current VISIBLE COPY, including DJ Bhatiya, both "
            "priest contacts, all six highlights, and $5 dandiya sticks; do not copy "
            "outdated wording, prices, or absent details from the layout reference."
        )
    destination = output_dir / f"garba-haven-of-heat-{index + 1:02d}-{palette}.png"
    if destination.is_file():
        destination.write_bytes(finish_flyer(destination.read_bytes(), payload))
        print(f"Reused artwork and verified final panels: {destination}", flush=True)
        return destination
    print(f"Generating {index + 1}/6: {palette} / {layout}", flush=True)
    client = OpenAI(timeout=1800)
    for attempt in range(2):
        template, mask = make_template(payload)
        with LOGO_PATH.open("rb") as logo, BANNER_PATH.open("rb") as banner:
            images = [template, logo, banner]
            if reference:
                with reference.open("rb") as layout_image:
                    response = client.images.edit(
                        model=MODEL, image=[*images, layout_image], mask=mask,
                        prompt=prompt, size="1088x1360", quality=QUALITY, output_format="png", n=1,
                    )
            else:
                response = client.images.edit(
                    model=MODEL, image=images, mask=mask,
                    prompt=prompt, size="1088x1360", quality=QUALITY, output_format="png", n=1,
                )
        encoded = response.data[0].b64_json if response.data else None
        if not encoded:
            raise RuntimeError(f"No artwork returned for design {index + 1}.")
        raw_artwork = base64.b64decode(encoded, validate=True)
        raw_dir = ROOT_DIR / ".generated_cache" / "garba-sponsor-artwork"
        raw_dir.mkdir(parents=True, exist_ok=True)
        (raw_dir / destination.name).write_bytes(raw_artwork)
        try:
            finished = finish_flyer(raw_artwork, payload)
        except RuntimeError as error:
            print(f"Design {index + 1}, attempt {attempt + 1}: validation failed: {error}", flush=True)
            if attempt:
                raise
            continue
        destination.write_bytes(finished)
        print(f"Saved and QR-verified: {destination}", flush=True)
        return destination
    raise RuntimeError(f"Design {index + 1} did not pass validation.")


def package_flyers(paths: list[Path], output_dir: Path, labels: list[str] | None = None) -> None:
    sheet = Image.new("RGB", (1088 * 3, 1408 * 2), "#f6efdf")
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.truetype(r"C:\Windows\Fonts\arialbd.ttf", 25)
    for index, path in enumerate(paths):
        x, y = (index % 3) * 1088, (index // 3) * 1408
        with Image.open(path) as image:
            sheet.paste(ImageOps.contain(image, (1088, 1360)), (x, y))
        label = labels[index] if labels is not None else VARIANTS[index][0]
        draw.text((x + 544, y + 1376), f"Option {index + 1} - {label}", fill="#352019", font=font, anchor="mt")
    sheet.save(output_dir / "six-design-preview.jpg", quality=92)
    with ZipFile(output_dir / "garba-haven-of-heat-six-flyers.zip", "w", ZIP_DEFLATED) as archive:
        for path in paths:
            archive.write(path, arcname=path.name)


def generate_fresh_variant(index: int, preset: dict, organization: dict, output_dir: Path) -> tuple[Path, dict]:
    sample = preset["generationSamples"][index]
    payload = build_payload(preset, organization)
    payload.update(sample)
    for attempt in range(3):
        print(f"Fresh design {index + 1}/6: {sample['palette']} / {sample['layout']} (attempt {attempt + 1})", flush=True)
        try:
            result = generate_flyer(
                payload, OpenAI(timeout=1800), ROOT_DIR / ".generated_cache", force=True,
            )
        except RuntimeError as error:
            print(f"Fresh design {index + 1}: artwork validation failed: {error}", flush=True)
            if attempt == 2:
                raise
            continue
        destination = output_dir / f"garba-fresh-{index + 1:02d}-{sample['palette']}-{sample['layout']}.png"
        destination.write_bytes(base64.b64decode(result["imageDataUrl"].split(",", 1)[1], validate=True))
        print(f"Saved new artwork with exact sponsor asset and verified QR codes: {destination}", flush=True)
        return destination, {
            **sample, "file": destination.name, "promptHash": result["promptHash"],
            "cached": result["cached"], "model": result["model"], "prompt": result["prompt"],
        }
    raise RuntimeError(f"Fresh design {index + 1} did not pass validation.")


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate six new Garba designs with the exact Haven of Heat sponsor card.")
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--layout-reference", type=Path)
    parser.add_argument("--fresh-from-preset", action="store_true", help="Make six fresh API requests using the current JSON content and generationSamples; do not edit or reuse previous flyers.")
    args = parser.parse_args()
    if args.layout_reference and not args.layout_reference.is_file():
        parser.error("--layout-reference must point to an existing image")
    if args.fresh_from_preset and args.layout_reference:
        parser.error("--fresh-from-preset does not accept an existing flyer reference")
    load_dotenv(ROOT_DIR / ".env")
    catalog = load_flyer_catalog()
    preset = next(preset for preset in catalog["presets"] if preset["id"] == "raas-garba-dandiya-night")
    output_dir = args.output_dir or (FRESH_OUTPUT_DIR if args.fresh_from_preset else OUTPUT_DIR)
    output_dir.mkdir(parents=True, exist_ok=True)
    if args.fresh_from_preset:
        if len(preset.get("generationSamples", [])) != 6:
            parser.error("the preset must specify six generationSamples")
        with ThreadPoolExecutor(max_workers=2) as executor:
            futures = [
                executor.submit(generate_fresh_variant, index, preset, catalog["organization"], output_dir)
                for index in range(6)
            ]
            results = [future.result() for future in futures]
        paths = [path for path, _ in results]
        labels = [f"{sample['palette']} / {sample['layout']}" for sample in preset["generationSamples"]]
        package_flyers(paths, output_dir, labels)
        (output_dir / "generation-manifest.json").write_text(
            json.dumps({"preset": preset, "samples": [result for _, result in results]}, indent=2),
            encoding="utf-8",
        )
        print(f"Completed six freshly generated flyers, preview, ZIP and generation manifest in {output_dir}", flush=True)
        return 0
    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = [
            executor.submit(generate_variant, index, preset, catalog["organization"], output_dir, args.layout_reference)
            for index in range(len(VARIANTS))
        ]
        paths = [future.result() for future in futures]
    package_flyers(paths, output_dir)
    print(f"Completed six new flyers, preview sheet, and ZIP in {output_dir}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
