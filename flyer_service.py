from __future__ import annotations

import base64
import hashlib
import re
from dataclasses import dataclass
from datetime import date, time
from io import BytesIO
from pathlib import Path
from typing import Any

from openai import OpenAI
from PIL import Image, ImageDraw

MODEL = "gpt-image-2.5-sunburst"
QUALITY = "high"
OUTPUT_SIZES = {
    "standard": (1088, 1360),
    "large": (2112, 2640),
}
SIZE = "1088x1360"
PROMPT_VERSION = "flyer-intent-catalog-v5"
LOGO_PATH = Path(__file__).resolve().parent / "static" / "assets" / "orig-rhtcc-logo.jpg"
SPONSORSHIP_QR_PATH = Path(__file__).resolve().parent / "static" / "assets" / "sponsorship-qr.png"

PALETTE_DIRECTIONS = {
    "maroon-gold": (
        "use a disciplined 60/30/10 hierarchy: deep temple maroon as the dominant background and framing, "
        "warm cream for highly readable text and breathing space, and antique gold only for fine borders, "
        "icons, and ceremonial highlights"
    ),
    "saffron-sunrise": (
        "use a disciplined 60/30/10 hierarchy: warm ivory as the dominant field, burnt vermilion for headings "
        "and structural panels, luminous saffron as a supporting festival color, and ceremonial gold sparingly "
        "for ornament and highlights"
    ),
    "peacock-jewel": (
        "use a disciplined 60/30/10 hierarchy: warm ivory or peacock teal as the dominant field, peacock teal "
        "for borders and structural panels, sapphire blue only for secondary depth, and antique gold sparingly "
        "for ceremonial highlights; keep body text warm ivory on dark areas or deep teal on light areas"
    ),
    "lotus-rose": (
        "use a disciplined 60/30/10 hierarchy: warm ivory as the dominant field, lotus rose for headings and "
        "main decorative forms, dusty rose as a supporting tone, and muted gold only for fine ornament and "
        "ceremonial highlights"
    ),
    "sandalwood": (
        "use a disciplined 60/30/10 hierarchy: warm cream as the dominant field, dark sandalwood for readable "
        "text and framing, terracotta as a restrained supporting tone, and burnished bronze only for borders "
        "and sacred accents"
    ),
    "evening-aarti": (
        "use a disciplined 60/30/10 hierarchy: midnight indigo as the dominant background, warm lamp ivory for "
        "all essential text, restrained vermilion only as a supporting note, and flame gold sparingly for diya "
        "glow, fine borders, and sacred highlights; do not wash the composition in purple"
    ),
    "kumkum-marigold": (
        "use a disciplined 60/30/10 hierarchy: warm ivory as the dominant field, kumkum crimson for headings "
        "and framing, marigold orange as the supporting festival color, and antique gold sparingly for fine "
        "ornament and ceremonial highlights"
    ),
    "temple-jade": (
        "use a disciplined 60/30/10 hierarchy: warm cream as the dominant field, temple jade for headings, "
        "borders, and structural panels, leaf green only as a supporting botanical tone, and antique gold "
        "sparingly for sacred ornament and highlights"
    ),
}

LAYOUT_DIRECTIONS = {
    "balanced": "Use strong visual hierarchy, generous margins, readable typography, and a balanced composition.",
    "hero-top": "Place the primary artwork prominently above clearly separated information sections.",
    "hero-left": "Place the primary artwork on the left and organize information in a clear column on the right.",
    "centered": "Use a symmetrical centered composition with information arranged in a calm vertical rhythm.",
    "schedule-first": "Give the program schedule strong visual priority while keeping the artwork clearly visible.",
}

TEMPLATE_BACKGROUNDS = {
    "maroon-gold": "#5B1520",
    "saffron-sunrise": "#8E3017",
    "peacock-jewel": "#075E62",
    "lotus-rose": "#7E2448",
    "sandalwood": "#5F3C24",
    "evening-aarti": "#22264B",
    "kumkum-marigold": "#9E2635",
    "temple-jade": "#185B4B",
}

FLYER_TYPE_DIRECTIONS = {
    "event": "This is a calendar-backed event or festival flyer. Give the event and date clear visual hierarchy; show a program only when one is supplied.",
    "recurring": "This is a recurring-program flyer. Emphasize the recurrence and the repeatable program.",
    "multi-day": (
        "This is a multi-day program announcement. Give the complete date range clear visual hierarchy, "
        "distinguish ceremonies repeated every day from special dated ceremonies, and associate each "
        "ceremony with its supplied devotion or deity when present. When day-by-day details are supplied, "
        "present them as a compact, highly legible sequence or table without crowding the daily program."
    ),
}


class ValidationError(ValueError):
    pass


@dataclass(frozen=True)
class FlyerRequest:
    content: dict[str, Any]
    flyer_type: str
    visual_subject: str
    palette: str
    layout: str
    output_size: str
    include_logo: bool


def _text(value: Any, name: str, maximum: int | None, *, required: bool = False) -> str:
    if value is None:
        value = ""
    if not isinstance(value, str):
        raise ValidationError(f"{name} must be text.")
    cleaned = " ".join(value.split())
    if required and not cleaned:
        raise ValidationError(f"{name} is required.")
    if maximum is not None and len(cleaned) > maximum:
        raise ValidationError(f"{name} must be {maximum} characters or fewer.")
    return cleaned


def _object(value: Any, name: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ValidationError(f"{name} must be an object.")
    return value


def _boolean(value: Any, name: str, *, default: bool) -> bool:
    if value is None:
        return default
    if not isinstance(value, bool):
        raise ValidationError(f"{name} must be true or false.")
    return value


def _list(value: Any, name: str, maximum: int) -> list[Any]:
    if not isinstance(value, list):
        raise ValidationError(f"{name} must be a list.")
    if len(value) > maximum:
        raise ValidationError(f"{name} may contain at most {maximum} entries.")
    return value


def _date(value: Any, name: str) -> str:
    cleaned = _text(value, name, 10)
    if cleaned:
        try:
            date.fromisoformat(cleaned)
        except ValueError as error:
            raise ValidationError(f"{name} must be a valid date.") from error
    return cleaned


def _time(value: Any, name: str) -> str:
    cleaned = _text(value, name, 5)
    if cleaned:
        try:
            time.fromisoformat(cleaned)
        except ValueError as error:
            raise ValidationError(f"{name} must be a valid time.") from error
    return cleaned


def _validate_organizers(value: Any) -> list[dict[str, str]]:
    organizers = []
    for index, item in enumerate(_list(value, "Organizers", 5), 1):
        item = _object(item, f"Organizer {index}")
        organizers.append(
            {
                "name": _text(item.get("name"), f"Organizer {index} name", 100, required=index == 1),
            }
        )
    if not organizers:
        raise ValidationError("At least one organizer is required.")
    return organizers


def _validate_schedule(value: Any, *, required: bool) -> list[dict[str, str]]:
    schedule = []
    for index, item in enumerate(_list(value, "Schedule", 20), 1):
        item = _object(item, f"Schedule item {index}")
        schedule.append(
            {
                "date": _date(item.get("date"), "Schedule date"),
                "startTime": _time(item.get("startTime"), "Schedule start time"),
                "endTime": _time(item.get("endTime"), "Schedule end time"),
                "title": _text(item.get("title"), "Schedule title", 100, required=True),
                "section": _text(item.get("section"), "Schedule section", 80),
                "devotion": _text(item.get("devotion"), "Schedule devotion or deity", 100),
                "description": _text(item.get("description"), "Schedule description", 180),
            }
        )
    if required and not schedule:
        raise ValidationError("At least one schedule item is required.")
    return schedule


def _validate_day_details(value: Any) -> list[dict[str, str]]:
    rows = []
    for index, item in enumerate(_list(value, "Day-by-day details", 12), 1):
        item = _object(item, f"Day-by-day detail {index}")
        rows.append(
            {
                "day": _text(item.get("day"), "Day label", 40, required=True),
                "divineForm": _text(item.get("divineForm"), "Divine form", 100),
                "significance": _text(item.get("significance"), "Spiritual significance", 180),
                "observance": _text(item.get("observance"), "Important observance", 180),
            }
        )
    return rows


def _validate_simple_rows(value: Any, name: str, maximum: int, fields: dict[str, int]) -> list[dict[str, str]]:
    rows = []
    for index, item in enumerate(_list(value, name, maximum), 1):
        item = _object(item, f"{name} item {index}")
        rows.append({key: _text(item.get(key), f"{name} {key}", limit) for key, limit in fields.items()})
    return rows


def _validate_content(value: Any, *, flyer_type: str) -> dict[str, Any]:
    content = _object(value, "Content")
    event = _object(content.get("event"), "Event")
    occurrence = _object(content.get("occurrence"), "Date and time")
    venue = _object(content.get("venue"), "Venue")
    sponsorship = _object(content.get("sponsorship", {"mode": "none"}), "Sponsorship")
    sponsorship_mode = _text(sponsorship.get("mode"), "Sponsorship mode", 10) or "none"
    if sponsorship_mode not in {"none", "open", "named"}:
        raise ValidationError("The sponsorship mode is not supported.")
    start_date = _date(occurrence.get("startDate"), "Start date")
    end_date = _date(occurrence.get("endDate"), "End date")
    schedule = _validate_schedule(content.get("schedule", []), required=flyer_type == "recurring")
    if flyer_type == "multi-day":
        if not start_date or not end_date:
            raise ValidationError("Multi-day flyers require both a start date and an end date.")
        first_day = date.fromisoformat(start_date)
        last_day = date.fromisoformat(end_date)
        if last_day < first_day:
            raise ValidationError("The multi-day end date must be on or after the start date.")
        for item in schedule:
            if item["date"] and not first_day <= date.fromisoformat(item["date"]) <= last_day:
                raise ValidationError("Special ceremony dates must fall within the multi-day date range.")
    return {
        "organizers": _validate_organizers(content.get("organizers")),
        "event": {
            "title": _text(event.get("title"), "Event title", 100, required=True),
            "subtitle": _text(event.get("subtitle"), "Event subtitle", 140),
            "category": _text(event.get("category"), "Event category", 60),
            "description": _text(event.get("description"), "Event description", 500),
        },
        "occurrence": {
            "dayLabel": _text(occurrence.get("dayLabel"), "Day label", 40),
            "startDate": start_date,
            "endDate": end_date,
            "startTime": _time(occurrence.get("startTime"), "Start time"),
            "endTime": _time(occurrence.get("endTime"), "End time"),
            "recurrence": _text(occurrence.get("recurrence"), "Recurrence", 80),
        },
        "venue": {
            "name": _text(venue.get("name"), "Venue name", 120, required=True),
            "address": _text(venue.get("address"), "Venue address", 240),
            "room": _text(venue.get("room"), "Venue room", 80),
            "accessibility": _text(venue.get("accessibility"), "Accessibility note", 180),
        },
        "schedule": schedule,
        "dayDetails": _validate_day_details(content.get("dayDetails", [])),
        "highlights": _validate_simple_rows(content.get("highlights", []), "Highlights", 8, {"label": 60, "value": 180}),
        "sponsorship": {
            "mode": sponsorship_mode,
            "heading": _text(sponsorship.get("heading"), "Sponsor heading", 80) or "Sponsored by",
            "phone": _text(sponsorship.get("phone"), "Sponsorship phone", 40, required=sponsorship_mode == "open"),
            "qrUrl": _text(sponsorship.get("qrUrl"), "Sponsorship QR destination", 240, required=sponsorship_mode == "open"),
        },
        "sponsors": _validate_simple_rows(content.get("sponsors", []), "Sponsors", 12, {"name": 100}),
        "contacts": _validate_simple_rows(content.get("contacts", []), "Contacts", 8, {"type": 30, "label": 60, "value": 180}),
        "callsToAction": _validate_simple_rows(
            content.get("callsToAction", []),
            "Calls to action",
            6,
            {"label": 80, "value": 180, "note": 180},
        ),
        "footer": _text(content.get("footer"), "Footer", 240),
        "includeDetailsInFooter": _boolean(
            content.get("includeDetailsInFooter"),
            "Place details in footer",
            default=False,
        ),
    }


def validate_request(payload: Any) -> FlyerRequest:
    if not isinstance(payload, dict):
        raise ValidationError("A JSON object is required.")
    flyer_type = _text(payload.get("flyerType"), "Flyer type", 30) or "event"
    if flyer_type not in FLYER_TYPE_DIRECTIONS:
        raise ValidationError("The selected flyer type is not supported.")
    palette = _text(payload.get("palette"), "Palette", 40, required=True)
    if palette not in PALETTE_DIRECTIONS:
        raise ValidationError("The selected palette is not supported.")
    layout = _text(payload.get("layout"), "Layout", 40, required=True)
    if layout not in LAYOUT_DIRECTIONS:
        raise ValidationError("The selected layout is not supported.")
    output_size = _text(payload.get("outputSize"), "Output size", 20) or "standard"
    if output_size not in OUTPUT_SIZES:
        raise ValidationError("The selected output size is not supported.")
    return FlyerRequest(
        content=_validate_content(payload.get("content"), flyer_type=flyer_type),
        flyer_type=flyer_type,
        visual_subject=_text(payload.get("visualSubject"), "Visual subject", None, required=True),
        palette=palette,
        layout=layout,
        output_size=output_size,
        include_logo=_boolean(payload.get("includeLogo"), "Include logo", default=True),
    )


def _format_date(value: str) -> str:
    parsed = date.fromisoformat(value)
    return f"{parsed:%A, %B} {parsed.day}, {parsed.year}"


def _format_time(value: str) -> str:
    return time.fromisoformat(value).strftime("%I:%M %p").lstrip("0")


def _section(label: str, lines: list[str]) -> str | None:
    visible = [line for line in lines if line]
    return f"[{label}]\n" + "\n".join(visible) if visible else None


def _is_phone_contact(row: dict[str, str], sponsorship_phone: str) -> bool:
    descriptor = f"{row['type']} {row['label']}".casefold()
    contact_digits = re.sub(r"\D", "", row["value"])
    sponsorship_digits = re.sub(r"\D", "", sponsorship_phone)
    return "phone" in descriptor or bool(
        contact_digits and sponsorship_digits and contact_digits == sponsorship_digits
    )


def _format_content(content: dict[str, Any], flyer_type: str) -> str:
    sections: list[str | None] = []
    sections.append(
        _section(
            "Organizer",
            [organizer["name"] for organizer in content["organizers"]],
        )
    )
    event = content["event"]
    sections.append(
        _section(
            "Event",
            [
                event["title"],
                event["subtitle"],
                event["description"],
            ],
        )
    )
    occurrence = content["occurrence"]
    date_range = ""
    if occurrence["startDate"]:
        date_range = _format_date(occurrence["startDate"])
        if occurrence["endDate"] and occurrence["endDate"] != occurrence["startDate"]:
            date_range += f" through {_format_date(occurrence['endDate'])}"
    time_range = ""
    if occurrence["startTime"]:
        time_range = _format_time(occurrence["startTime"])
        if occurrence["endTime"]:
            time_range += f" – {_format_time(occurrence['endTime'])}"
    sections.append(
        _section(
            "When",
            [
                occurrence["dayLabel"] if occurrence["dayLabel"] and not date_range else "",
                date_range,
                time_range,
                occurrence["recurrence"],
            ],
        )
    )
    venue = content["venue"]
    sections.append(
        _section(
            "Where",
            [
                " · ".join(part for part in (venue["name"], venue["room"]) if part),
                venue["address"],
                venue["accessibility"],
            ],
        )
    )
    schedule_groups: dict[str, list[str]] = {}
    for item in content["schedule"]:
        timing = _format_time(item["startTime"]) if item["startTime"] else ""
        if item["endTime"]:
            timing += f" – {_format_time(item['endTime'])}"
        if item["date"]:
            prefix = f"Special on {_format_date(item['date'])} | " if flyer_type == "multi-day" else f"{_format_date(item['date'])} | "
        else:
            prefix = "Every day | " if flyer_type == "multi-day" else ""
        line = f"{prefix}{timing} — {item['title']}" if timing else f"{prefix}{item['title']}"
        if item["devotion"]:
            line += f" | Devotion: {item['devotion']}"
        if item["description"]:
            line += f" ({item['description']})"
        schedule_groups.setdefault(item["section"] or "Program", []).append(line)
    for heading, lines in schedule_groups.items():
        sections.append(_section(heading, lines))
    if flyer_type == "multi-day":
        sections.append(
            _section(
                "Day-by-day observances",
                [
                    " | ".join(
                        part
                        for part in (
                            row["day"],
                            f"Divine form: {row['divineForm']}" if row["divineForm"] else "",
                            f"Significance: {row['significance']}" if row["significance"] else "",
                            f"Observance: {row['observance']}" if row["observance"] else "",
                        )
                        if part
                    )
                    for row in content["dayDetails"]
                ],
            )
        )
    sections.append(
        _section(
            "Highlights",
            [" — ".join(part for part in (row["label"], row["value"]) if part) for row in content["highlights"] if row["label"] or row["value"]],
        )
    )
    sponsorship = content["sponsorship"]
    sponsorship_lines: list[str] = []
    if sponsorship["mode"] == "open":
        sponsorship_lines = ["Become a sponsor", "Scan to donate", f"Call {sponsorship['phone']}"]
    elif sponsorship["mode"] == "named":
        sponsorship_lines = [sponsorship["heading"]] + [
            row["name"]
            for row in content["sponsors"]
            if row["name"]
        ]
    contact_lines = [
        f"{row['label'] or row['type']}: {row['value']}"
        for row in content["contacts"]
        if row["label"] or row["type"] or row["value"]
        if not (
            sponsorship["mode"] == "open"
            and _is_phone_contact(row, sponsorship["phone"])
        )
    ]
    action_lines = [
        " | ".join(part for part in (row["label"], row["value"], row["note"]) if part)
        for row in content["callsToAction"]
        if row["label"] or row["value"] or row["note"]
    ]
    if content["includeDetailsInFooter"]:
        sections.append(
            _section(
                "Footer",
                [content["footer"], *sponsorship_lines, *contact_lines, *action_lines],
            )
        )
    else:
        sections.append(_section("Sponsorship" if sponsorship["mode"] == "open" else "Sponsors", sponsorship_lines))
        sections.append(_section("Contact", contact_lines))
        sections.append(_section("Action", action_lines))
        sections.append(_section("Footer", [content["footer"]]))
    return "\n\n".join(section for section in sections if section)


def build_prompt(request: FlyerRequest) -> str:
    category = request.content["event"]["category"]
    category_direction = f"\nTone: {category}." if category else ""
    sponsorship_direction = ""
    if request.content["sponsorship"]["mode"] == "open":
        sponsorship_placement = (
            "Build a visually integrated footer around it with the sponsorship, contact, and action details "
            "supplied in the Footer section. "
            if request.content["includeDetailsInFooter"]
            else
            "Build one visually integrated call-for-sponsors section around it, placing 'Become a sponsor', "
            "'Scan to donate', and the supplied phone number immediately to its left. Blend this section into the "
            "flyer's composition, ornamentation, and spacing; do not make it look like a detached footer bar. "
        )
        sponsorship_direction = (
            "An exact QR code is already protected near the lower-right of the supplied canvas. "
            f"{sponsorship_placement}"
            "Do not draw, replace, duplicate, or write over the protected QR code. "
        )
    logo_direction = (
        "Use the supplied official logo exactly once as an unchanged, high-fidelity visual asset. "
        "Keep the logo exactly as supplied: preserve its original proportions, geometry, colors, gradients, "
        "lettering, language scripts, Om symbol, borders, and every fine detail. Do not redraw, regenerate, "
        "reinterpret, restyle, simplify, crop, distort, recolor, replace, or add anything to the logo. "
        "Render the complete logo as a compact supporting mark near a top corner, roughly 8-10% of the canvas "
        "width. It must remain visually secondary to the event title and central artwork. "
        if request.include_logo
        else "Do not include or invent an organizer logo. "
    )
    return (
        "Create a clean portrait Indian cultural event flyer.\n"
        "Render only the event text below and any exact artwork captions explicitly requested in the Subject; "
        "bracketed group names are layout instructions, not visible copy. "
        "Preserve the wording and do not add or repeat text.\n\n"
        "VISIBLE COPY:\n"
        f"{_format_content(request.content, request.flyer_type)}\n\n"
        f"STYLE:\nPalette: {PALETTE_DIRECTIONS[request.palette]}.{category_direction}\n"
        f"Flyer intent: {FLYER_TYPE_DIRECTIONS[request.flyer_type]}\n"
        f"Subject: {request.visual_subject}.\n{LAYOUT_DIRECTIONS[request.layout]} "
        f"{logo_direction}"
        f"{sponsorship_direction}"
        "Use the entire supplied 4:5 canvas; keep every text line, logo, QR code, and meaningful artwork fully visible. "
        "Show the complete central subject without cutting off its head, hands, body, ornaments, or pedestal. "
        "Keep the decorative border visible on all four sides with a clear inset margin. Do not zoom into or crop "
        "the composition, and do not place content beyond the canvas. "
        "Prioritize whitespace, clear hierarchy, and phone-size readability."
    )


def prompt_fingerprint(prompt: str, output_size: str) -> str:
    asset_hash = hashlib.sha256(LOGO_PATH.read_bytes() + SPONSORSHIP_QR_PATH.read_bytes()).hexdigest()
    return hashlib.sha256(f"{PROMPT_VERSION}\n{output_size}\n{asset_hash}\n{prompt}".encode("utf-8")).hexdigest()


def compile_prompt(payload: Any) -> dict[str, str]:
    request = validate_request(payload)
    prompt = build_prompt(request)
    return {
        "prompt": prompt,
        "promptHash": prompt_fingerprint(prompt, request.output_size),
        "promptVersion": PROMPT_VERSION,
    }


def _png_stream(image: Image.Image, name: str) -> BytesIO:
    stream = BytesIO()
    image.save(stream, format="PNG")
    stream.name = name
    stream.seek(0)
    return stream


def _sponsorship_geometry(size: tuple[int, int]) -> tuple[int, int, int, int]:
    width, height = size
    qr_size = round(width * 0.13)
    right_margin = round(width * 0.055)
    bottom_margin = round(height * 0.045)
    return (
        width - right_margin - qr_size,
        height - bottom_margin - qr_size,
        width - right_margin,
        height - bottom_margin,
    )


def _build_sponsorship_template(request: FlyerRequest) -> tuple[BytesIO, BytesIO]:
    size = OUTPUT_SIZES[request.output_size]
    qr_left, qr_top, qr_right, qr_bottom = _sponsorship_geometry(size)
    qr_size = qr_right - qr_left
    image = Image.new("RGBA", size, TEMPLATE_BACKGROUNDS[request.palette])
    with Image.open(SPONSORSHIP_QR_PATH) as source_qr:
        qr = source_qr.convert("RGB").resize((qr_size, qr_size), Image.Resampling.NEAREST)
    image.paste(qr, (qr_left, qr_top))

    mask = Image.new("RGBA", size, (255, 255, 255, 0))
    ImageDraw.Draw(mask).rectangle((qr_left, qr_top, qr_right, qr_bottom), fill=(255, 255, 255, 255))
    return _png_stream(image, "sponsorship-template.png"), _png_stream(mask, "sponsorship-mask.png")


def generate_flyer(payload: Any, client: OpenAI, cache_dir: Path) -> dict[str, Any]:
    request = validate_request(payload)
    compiled = compile_prompt(payload)
    sponsorship_mode = request.content["sponsorship"]["mode"]
    requested_size = "x".join(str(value) for value in OUTPUT_SIZES[request.output_size])
    cache_dir.mkdir(parents=True, exist_ok=True)
    cache_path = cache_dir / f"{compiled['promptHash']}.png"
    cached = cache_path.is_file()
    if cached:
        image_data = base64.b64encode(cache_path.read_bytes()).decode("ascii")
    else:
        with LOGO_PATH.open("rb") as logo:
            references = [logo] if request.include_logo else []
            arguments: dict[str, Any] = {
                "image": references,
                "model": MODEL,
                "prompt": compiled["prompt"],
                "size": requested_size,
                "quality": QUALITY,
                "output_format": "png",
                "n": 1,
            }
            if sponsorship_mode == "open":
                template, mask = _build_sponsorship_template(request)
                arguments["image"] = [template, *references]
                arguments["mask"] = mask
                response = client.images.edit(**arguments)
            elif request.include_logo:
                response = client.images.edit(**arguments)
            else:
                arguments.pop("image")
                response = client.images.generate(**arguments)
        image_data = response.data[0].b64_json if response.data else None
        if not image_data:
            raise RuntimeError("OpenAI returned no image data.")
        image_bytes = base64.b64decode(image_data, validate=True)
        temporary_path = cache_path.with_suffix(".tmp")
        temporary_path.write_bytes(image_bytes)
        temporary_path.replace(cache_path)
    return {
        **compiled,
        "imageDataUrl": f"data:image/png;base64,{image_data}",
        "cached": cached,
        "model": MODEL,
        "quality": QUALITY,
        "size": requested_size,
    }
