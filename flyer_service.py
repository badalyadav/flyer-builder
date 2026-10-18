from __future__ import annotations

import base64
import hashlib
import re
from dataclasses import dataclass
from datetime import date, time
from io import BytesIO
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import cv2
import numpy as np
from openai import OpenAI
from PIL import Image, ImageDraw, ImageFont, ImageOps
import qrcode

MODEL = "gpt-image-2.5-sunburst"
QUALITY = "high"
OUTPUT_SIZES = {
    "standard": (1088, 1360),
    "large": (2112, 2640),
}
SIZE = "1088x1360"
PROMPT_VERSION = "flyer-intent-catalog-v26"
LOGO_PATH = Path(__file__).resolve().parent / "static" / "assets" / "orig-rhtcc-logo.jpg"
SPONSOR_ASSET_DIR = LOGO_PATH.parent / "sponsors"
MAX_QR_CATEGORIES = 4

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
    "navratri-orange": (
        "use a disciplined 60/30/10 hierarchy with the recognized 2026 Day 1 Navratri color, vivid orange, as the unmistakable dominant tone across "
        "the Goddess's attire, major artwork forms, and structural panels; balance it with warm ivory, use deep "
        "vermilion for highly readable text, and reserve antique gold for sacred highlights"
    ),
    "navratri-white": (
        "use a disciplined 60/30/10 hierarchy with the recognized 2026 Day 2 Navratri color, luminous white, as the unmistakable dominant tone across "
        "the Goddess's attire, open background, flowers, and major artwork forms; use charcoal-brown text and "
        "warm pearl-grey borders for contrast, with antique gold only for sacred highlights"
    ),
    "navratri-red": (
        "use a disciplined 60/30/10 hierarchy with the recognized 2026 Day 3 Navratri color, auspicious red, as the unmistakable dominant tone across "
        "the Goddess's attire, major artwork forms, and structural panels; balance it with warm ivory, keep body "
        "text highly legible, and reserve antique gold for sacred highlights"
    ),
    "navratri-royal-blue": (
        "use a disciplined 60/30/10 hierarchy with the recognized 2026 Day 4 Navratri color, saturated royal blue, as the unmistakable dominant tone "
        "across the Goddess's attire, cosmic field, and structural panels; balance it with lamp-lit ivory and "
        "use antique gold sparingly for stars, borders, and sacred highlights"
    ),
    "navratri-yellow": (
        "use a disciplined 60/30/10 hierarchy with the recognized 2026 Day 5 Navratri color, radiant yellow, as the unmistakable dominant tone across "
        "the Goddess's attire, lotus light, flowers, and major artwork forms; use deep ochre-brown for readable "
        "text, warm ivory for breathing space, and restrained orange and gold for accents"
    ),
    "navratri-green": (
        "use a disciplined 60/30/10 hierarchy with the recognized 2026 Day 6 Navratri color, rich devotional green, as the unmistakable dominant tone "
        "across the Goddess's attire, foliage, and structural panels; balance it with warm ivory, use a deeper "
        "forest green for readable text, and reserve antique gold for sacred highlights"
    ),
    "navratri-grey": (
        "use a disciplined 60/30/10 hierarchy with the recognized 2026 Day 7 Navratri color, dignified silver-grey, as the unmistakable dominant tone "
        "across the Goddess's attire, night atmosphere, and major artwork forms; create clear contrast with warm "
        "ivory and charcoal, and use vermilion and flame gold only as restrained sacred accents"
    ),
    "navratri-purple": (
        "use a disciplined 60/30/10 hierarchy with the recognized 2026 Day 8 Navratri color, rich ceremonial purple, as the unmistakable dominant tone "
        "across the Goddess's attire, lotus forms, and structural panels; balance it with warm ivory and soft "
        "lilac, keeping antique gold restrained to sacred ornament and highlights"
    ),
    "navratri-peacock-green": (
        "use a disciplined 60/30/10 hierarchy with the recognized 2026 Day 9 Navratri color, luminous peacock green, as the unmistakable dominant tone "
        "across the Goddess's attire, lotus mandala, and structural panels; balance it with warm ivory and deep "
        "teal, keeping antique gold restrained to sacred ornament and completion motifs"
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
    "navratri-orange": "#8B2E16",
    "navratri-white": "#6B6258",
    "navratri-red": "#8D1825",
    "navratri-royal-blue": "#183E8F",
    "navratri-yellow": "#7A4E00",
    "navratri-green": "#24652A",
    "navratri-grey": "#5F6368",
    "navratri-purple": "#6A2C91",
    "navratri-peacock-green": "#006D67",
}

FLYER_TYPE_DIRECTIONS = {
    "information": (
        "This is an evergreen temple information notice, not an event invitation. "
        "Make the supplied guidelines the primary focus with warm, respectful wording and generous "
        "reading space. Do not invent a date, time, program, registration, or sponsorship appeal."
    ),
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


def _https_url(value: Any, name: str, *, required: bool = False) -> str:
    cleaned = _text(value, name, 300, required=required)
    if cleaned:
        parsed = urlparse(cleaned)
        if parsed.scheme != "https" or not parsed.netloc:
            raise ValidationError(f"{name} must be a valid HTTPS URL.")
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
    for index, item in enumerate(_list(value, "Day-by-day details", 16), 1):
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
    registration = _object(content.get("registration", {}), "Attendee registration")
    registration_enabled = _boolean(registration.get("enabled"), "Show attendee registration", default=False)
    vendor_registration = _object(content.get("vendorRegistration", {}), "Vendor registration")
    vendor_registration_enabled = _boolean(
        vendor_registration.get("enabled"),
        "Show vendor registration",
        default=False,
    )
    sponsorship_mode = _text(sponsorship.get("mode"), "Sponsorship mode", 10) or "none"
    if sponsorship_mode not in {"none", "open", "named"}:
        raise ValidationError("The sponsorship mode is not supported.")
    sponsor_artwork = _text(sponsorship.get("artwork"), "Sponsor artwork", 100)
    if sponsor_artwork:
        if sponsorship_mode != "named":
            raise ValidationError("Sponsor artwork requires named sponsorship.")
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]*\.png", sponsor_artwork):
            raise ValidationError("Sponsor artwork must be a PNG filename from the sponsor assets folder.")
        if not (SPONSOR_ASSET_DIR / sponsor_artwork).is_file():
            raise ValidationError("The selected sponsor artwork does not exist.")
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
        "eventFeatures": _validate_simple_rows(
            content.get("eventFeatures", []),
            "Event features",
            24,
            {"section": 80, "title": 100, "details": 180},
        ),
        "registration": {
            "enabled": registration_enabled,
            "heading": _text(registration.get("heading"), "Registration heading", 80)
            or "Attendee registration",
            "url": _https_url(
                registration.get("url"),
                "Attendee registration URL",
                required=registration_enabled,
            ),
            "details": _text(registration.get("details"), "Registration details", 240),
        },
        "registrationFees": _validate_simple_rows(
            content.get("registrationFees", []),
            "Registration fees",
            12,
            {"name": 100, "price": 40, "details": 140},
        ),
        "vendorRegistration": {
            "enabled": vendor_registration_enabled,
            "heading": _text(vendor_registration.get("heading"), "Vendor registration heading", 80)
            or "Diwali Bazaar vendors",
            "url": _https_url(
                vendor_registration.get("url"),
                "Vendor registration URL",
                required=vendor_registration_enabled,
            ),
            "details": _text(vendor_registration.get("details"), "Vendor registration details", 240),
        },
        "activities": _validate_simple_rows(
            content.get("activities", []),
            "Activities",
            16,
            {"title": 100, "details": 180},
        ),
        "highlights": _validate_simple_rows(content.get("highlights", []), "Highlights", 8, {"label": 60, "value": 180}),
        "sponsorship": {
            "mode": sponsorship_mode,
            "artwork": sponsor_artwork,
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
        "contactsInFootnote": _boolean(
            content.get("contactsInFootnote"), "Place contacts in footnote", default=False,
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
            "Notice" if flyer_type == "information" else "Event",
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
    feature_groups: dict[str, list[str]] = {}
    for item in content["eventFeatures"]:
        if not item["section"] and not item["title"] and not item["details"]:
            continue
        line = " — ".join(part for part in (item["title"], item["details"]) if part)
        feature_groups.setdefault(item["section"] or "More to enjoy", []).append(line)
    for heading, lines in feature_groups.items():
        sections.append(_section(f"Event features: {heading}", lines))
    registration = content["registration"]
    if registration["enabled"]:
        sections.append(
            _section(
                registration["heading"],
                [
                    registration["details"],
                    *[
                        " — ".join(part for part in (row["name"], row["price"], row["details"]) if part)
                        for row in content["registrationFees"]
                        if row["name"] or row["price"] or row["details"]
                    ],
                ],
            )
        )
    vendor_registration = content["vendorRegistration"]
    if vendor_registration["enabled"]:
        sections.append(
            _section(
                vendor_registration["heading"],
                [
                    vendor_registration["details"],
                ],
            )
        )
    sections.append(
        _section(
            "Activities",
            [
                " — ".join(part for part in (row["title"], row["details"]) if part)
                for row in content["activities"]
                if row["title"] or row["details"]
            ],
        )
    )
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
                [
                    content["footer"], *sponsorship_lines,
                    *([] if content["contactsInFootnote"] else contact_lines), *action_lines,
                ],
            )
        )
    else:
        sections.append(_section("Sponsorship" if sponsorship["mode"] == "open" else "Sponsors", sponsorship_lines))
        if not content["contactsInFootnote"]:
            sections.append(_section("Contact", contact_lines))
        sections.append(_section("Action", action_lines))
        sections.append(_section("Footer", [content["footer"]]))
    if content["contactsInFootnote"]:
        sections.append(_section("Event contact footnote", contact_lines))
    return "\n\n".join(section for section in sections if section)


def build_prompt(request: FlyerRequest) -> str:
    category = request.content["event"]["category"]
    category_direction = f"\nTone: {category}." if category else ""
    flyer_intent = FLYER_TYPE_DIRECTIONS[request.flyer_type]
    if request.flyer_type == "recurring" and request.content["occurrence"]["startDate"]:
        flyer_intent += (
            " This flyer is for one specific occurrence: give its full calendar date clear visual hierarchy "
            "while also retaining the supplied recurrence so viewers understand the ongoing schedule."
        )
    sponsorship_direction = ""
    footnote_direction = ""
    if request.content["contactsInFootnote"]:
        footnote_direction = (
            "Place the Event contact footnote only in the bottom 8% of the canvas, below all sponsor and "
            "registration panels. Preserve every supplied contact name and value exactly once. Keep priest "
            "and temple contacts entirely separate from sponsor branding; never put them alongside or inside "
            "the sponsor card. Use a compact, high-contrast, legible footnote, not a large central contact panel. "
        )
    registration_direction = ""
    feature_direction = ""
    if request.content["eventFeatures"]:
        feature_direction = (
            "Treat the supplied Event features as concurrent attractions, offers, or information groups rather "
            "than a chronological schedule. Give each named feature group a compact, clearly labeled panel and "
            "preserve every supplied price, eligibility rule, invitation, availability note, and prize category. "
        )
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
            f"{sponsorship_placement}"
        )
    artwork = request.content["sponsorship"]["artwork"]
    if artwork:
        region = _sponsor_artwork_region(request)
        artwork_hash = hashlib.sha256((SPONSOR_ASSET_DIR / artwork).read_bytes()).hexdigest()
        sponsorship_direction += (
            f"The supplied canvas contains a protected, finished sponsor card at pixel rectangle {region}. "
            "Reserve that entire rectangle exclusively for the sponsor. Keep its mark, lettering and proportions "
            "unchanged; the server will reapply the exact asset after generation. Do not repeat its heading, "
            "name, website or phone anywhere else, and do not place event contacts or ticket copy in this area. "
            f"Sponsor asset identity: {artwork_hash}. "
        )
    if _has_protected_information_panel(request):
        sponsorship_direction += (
            "The entire lower information band, from y=980/1360 of canvas height to the bottom margin, "
            "is already typeset and protected: attendee tickets on the left, sponsor in the center, vendor "
            "registration on the right, and an independent event-contact footnote underneath. "
            "Preserve its contrasting warm-ivory ticket card, amber vendor card and dark contact footnote; "
            "do not flatten these into one solid-color block. "
            "Do not repeat ANY of that band's copy above it. Finish all five activity illustrations and their "
            "captions above y=970/1360. Preserve the band's exact geometry; no ticket text or footnote may "
            "flow into the sponsor card. Keep decorative artwork and background signs entirely text-free. "
        )
    qr_specs = _qr_specs(request)
    if qr_specs:
        slot_count = len(qr_specs)
        slot_description = (
            "exactly 1 pure-white square QR slot is"
            if slot_count == 1
            else f"exactly {slot_count} pure-white square QR slots are"
        )
        protected_codes = "; ".join(
            f"{index}: {label.replace('-', ' ')}"
            for index, (label, _) in enumerate(qr_specs, 1)
        )
        registration_direction = (
            f"NON-NEGOTIABLE QR-SLOT REQUIREMENT: {slot_description} already "
            "embedded and protected near the bottom of the supplied canvas, and every one must remain separately "
            "detectable in the finished flyer. Returning fewer protected white squares invalidates the artwork. "
            f"From left to right when multiple slots are present, they are {protected_codes}. "
            "The server will replace each white slot with an exact QR code after artwork generation. Compose a "
            "visually integrated matching call-to-action around each protected slot, with its supplied "
            "heading and details close enough that the association is unmistakable. Keep each protected slot pure "
            "white, square, unchanged, and visually isolated on all four sides by a continuous non-white colored "
            "gutter. Never connect or blend a protected slot into a white or near-white panel, card, background, "
            "margin, border, glow, or other light region. Do not draw, replace, move, resize, cover, duplicate, label, "
            "or write inside a protected slot, and do not create any QR code, QR-like pattern, finder squares, scan "
            "box, or additional placeholder square anywhere in the artwork. "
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
    introduction = (
        "Create a clean portrait temple information flyer."
        if request.flyer_type == "information"
        else "Create a clean portrait Indian cultural event flyer."
    )
    return (
        f"{introduction}\n"
        "Render only the event text below and any exact artwork captions explicitly requested in the Subject; "
        "bracketed group names are layout instructions, not visible copy. "
        "Preserve the wording and do not add or repeat text. Do not invent decorative filler copy, side slogans, "
        "mottos, inspirational fragments, cultural taglines, blessings, chants, or untranslated phrases merely to "
        "fill empty space. Leave decorative side areas text-free. If the supplied visible copy or Subject explicitly "
        "requests short devotional phrases, show no more than two such phrases and render each exactly once; "
        "otherwise add none.\n\n"
        "VISIBLE COPY:\n"
        f"{_format_content(request.content, request.flyer_type)}\n\n"
        f"STYLE:\nPalette: {PALETTE_DIRECTIONS[request.palette]}.{category_direction}\n"
        f"Flyer intent: {flyer_intent}\n"
        f"Subject: {request.visual_subject}.\n{LAYOUT_DIRECTIONS[request.layout]} "
        f"{logo_direction}"
        f"{sponsorship_direction}"
        f"{footnote_direction}"
        f"{registration_direction}"
        f"{feature_direction}"
        "Use the entire supplied 4:5 canvas; keep every text line, logo, QR code, and meaningful artwork fully visible. "
        "Show the complete central subject without cutting off its head, hands, body, ornaments, or pedestal. "
        "Keep the decorative border visible on all four sides with a clear inset margin. Do not zoom into or crop "
        "the composition, and do not place content beyond the canvas. "
        "Prioritize whitespace, clear hierarchy, and phone-size readability."
    )


def prompt_fingerprint(prompt: str, output_size: str, qr_urls: list[str]) -> str:
    asset_hash = hashlib.sha256(LOGO_PATH.read_bytes()).hexdigest()
    qr_destinations = "\n".join(qr_urls)
    return hashlib.sha256(
        f"{PROMPT_VERSION}\n{output_size}\n{asset_hash}\n{qr_destinations}\n{prompt}".encode("utf-8")
    ).hexdigest()


def compile_prompt(payload: Any) -> dict[str, str]:
    request = validate_request(payload)
    prompt = build_prompt(request)
    return {
        "prompt": prompt,
        "promptHash": prompt_fingerprint(
            prompt,
            request.output_size,
            [url for _, url in _qr_specs(request)],
        ),
        "promptVersion": PROMPT_VERSION,
    }


def _qr_specs(request: FlyerRequest) -> list[tuple[str, str]]:
    specs: list[tuple[str, str]] = []
    if request.content["registration"]["enabled"]:
        specs.append(("attendee-registration", request.content["registration"]["url"]))
    if request.content["vendorRegistration"]["enabled"]:
        specs.append(("vendor-registration", request.content["vendorRegistration"]["url"]))
    if request.content["sponsorship"]["mode"] == "open":
        specs.append(("sponsorship", request.content["sponsorship"]["qrUrl"]))
    return specs


def create_qr_image(url: str, size: int = 492) -> Image.Image:
    parsed = urlparse(url)
    if parsed.scheme != "https" or not parsed.netloc:
        raise ValidationError("QR destination must be a valid HTTPS URL.")
    code = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=1,
        border=4,
    )
    code.add_data(url)
    code.make(fit=True)
    rendered = code.make_image(fill_color="black", back_color="white").convert("RGB")
    return rendered.resize((size, size), Image.Resampling.NEAREST)


def _png_stream(image: Image.Image, name: str) -> BytesIO:
    stream = BytesIO()
    image.save(stream, format="PNG")
    stream.name = name
    stream.seek(0)
    return stream


def _qr_template_regions(
    image_size: tuple[int, int],
    category_count: int,
    *,
    reserve_footnote: bool = False,
) -> list[tuple[int, int, int, int]]:
    if not 1 <= category_count <= MAX_QR_CATEGORIES:
        raise RuntimeError(f"Between 1 and {MAX_QR_CATEGORIES} QR categories are required.")
    width, height = image_size
    qr_size = round(width * 0.13)
    horizontal_margin = round(width * 0.055)
    bottom_margin = round(height * 0.045)
    if reserve_footnote:
        bottom_margin += round(height * 0.055)
    qr_top = height - bottom_margin - qr_size
    first_left = horizontal_margin
    last_left = width - horizontal_margin - qr_size
    if category_count == 1:
        left_positions = [last_left]
    else:
        left_positions = [
            round(first_left + index * (last_left - first_left) / (category_count - 1))
            for index in range(category_count)
        ]
    return [
        (left, qr_top, left + qr_size, qr_top + qr_size)
        for left in left_positions
    ]


def _sponsor_artwork_region(request: FlyerRequest) -> tuple[int, int, int, int]:
    width, height = OUTPUT_SIZES[request.output_size]
    return (
        round(width * 382 / 1088), round(height * 1000 / 1360),
        round(width * 706 / 1088), round(height * 1236 / 1360),
    )


def _paste_sponsor_artwork(image: Image.Image, request: FlyerRequest) -> None:
    artwork = request.content["sponsorship"]["artwork"]
    if not artwork:
        return
    left, top, right, bottom = _sponsor_artwork_region(request)
    with Image.open(SPONSOR_ASSET_DIR / artwork) as opened:
        asset = opened.convert("RGB")
    fitted = ImageOps.contain(asset, (right - left, bottom - top), Image.Resampling.LANCZOS)
    image.paste("black", (left, top, right, bottom))
    image.paste(fitted, (left + (right - left - fitted.width) // 2, top + (bottom - top - fitted.height) // 2))


def _has_protected_information_panel(request: FlyerRequest) -> bool:
    content = request.content
    return bool(
        content["sponsorship"]["artwork"] and content["contactsInFootnote"]
        and content["registration"]["enabled"] and content["vendorRegistration"]["enabled"]
    )


def _paint_information_panel(image: Image.Image, request: FlyerRequest) -> None:
    sx, sy = image.width / 1088, image.height / 1360
    draw = ImageDraw.Draw(image)
    background = TEMPLATE_BACKGROUNDS[request.palette]
    cream, gold = "#fff3d0", "#d4ad68"
    ink = "#3d2119"
    palette_color = Image.new("RGB", (1, 1), background)
    ticket_color = Image.blend(Image.new("RGB", (1, 1), "#fff9e9"), palette_color, 0.035).getpixel((0, 0))
    vendor_color = Image.blend(Image.new("RGB", (1, 1), "#f6d389"), palette_color, 0.08).getpixel((0, 0))
    footnote_color = Image.blend(palette_color, Image.new("RGB", (1, 1), "black"), 0.65).getpixel((0, 0))

    def box(left: int, top: int, right: int, bottom: int) -> tuple[int, int, int, int]:
        return round(left * sx), round(top * sy), round(right * sx), round(bottom * sy)

    def text(
        value: str, bounds: tuple[int, int, int, int], size: int, *,
        bold: bool = False, color: str = cream, wrap: bool = False,
    ) -> None:
        left, top, right, bottom = box(*bounds)
        for point_size in range(round(size * sy), round(12 * sy) - 1, -1):
            for filename in (("arialbd.ttf", "DejaVuSans-Bold.ttf") if bold else ("arial.ttf", "DejaVuSans.ttf")):
                try:
                    font = ImageFont.truetype(filename, point_size)
                    break
                except OSError:
                    continue
            else:
                raise RuntimeError("A supported font is required to render the protected information panel.")
            rendered = value
            if wrap:
                lines = []
                for paragraph in value.splitlines():
                    line = ""
                    for word in paragraph.split():
                        candidate = f"{line} {word}" if line else word
                        if line and draw.textlength(candidate, font=font) > right - left:
                            lines.append(line)
                            line = word
                        else:
                            line = candidate
                    lines.append(line)
                rendered = "\n".join(lines)
            spacing = max(1, round(4 * sy))
            bbox = draw.multiline_textbbox((0, 0), rendered, font=font, spacing=spacing, align="center")
            width, height = bbox[2] - bbox[0], bbox[3] - bbox[1]
            if width <= right - left and height <= bottom - top:
                painter = draw.multiline_text if wrap else draw.text
                painter(
                    (left + (right - left - width) / 2 - bbox[0], top + (bottom - top - height) / 2 - bbox[1]),
                    rendered, font=font, fill=color, spacing=spacing, align="center",
                )
                return
        raise RuntimeError(f"Protected panel text does not fit: {value}")

    draw.rectangle(box(28, 980, 1060, 1344), fill=background)
    for left, right in ((44, 530), (558, 1044)):
        draw.line(box(left, 990, right, 990), fill=gold, width=max(1, round(sy)))
    draw.polygon(
        [(round(x * sx), round(y * sy)) for x, y in ((544, 984), (550, 990), (544, 996), (538, 990))],
        fill=gold,
    )
    for bounds, fill in (
        ((28, 1000, 374, 1236), ticket_color),
        ((714, 1000, 1060, 1236), vendor_color),
    ):
        draw.rounded_rectangle(box(*bounds), radius=round(10 * sx), fill=fill, outline=gold, width=max(1, round(2 * sx)))
    draw.rounded_rectangle(box(31, 1003, 371, 1042), radius=round(7 * sx), fill=background)
    draw.rectangle(box(28, 1248, 1060, 1344), fill=footnote_color)
    draw.line(box(28, 1248, 1060, 1248), fill=gold, width=max(1, round(sy)))
    for left, top, right, bottom in _qr_template_regions(image.size, 2, reserve_footnote=True):
        inset = max(1, round(5 * sx))
        draw.rounded_rectangle((left - inset, top - inset, right + inset, bottom + inset), radius=inset, fill=background)
    content = request.content
    text(content["registration"]["heading"], (40, 1008, 362, 1038), 22, bold=True)
    text(content["registration"]["details"], (40, 1046, 362, 1072), 16, color=ink)
    fees = content["registrationFees"]
    if not fees:
        raise RuntimeError("The protected ticket panel requires registration fees.")
    row_height = 140 / len(fees)
    for index, fee in enumerate(fees):
        top = round(1082 + index * row_height)
        middle, bottom = round(top + row_height / 2), round(top + row_height)
        text(fee["name"], (208, top, 366, middle), 14, color=ink)
        value = " ".join(part for part in (fee["price"], fee["details"]) if part)
        text(value, (208, middle, 366, bottom), 16, bold=True, color=ink)
    text(content["vendorRegistration"]["heading"], (726, 1008, 1048, 1040), 22, bold=True, color=ink)
    draw.line(box(734, 1052, 1040, 1052), fill=background, width=max(1, round(sy)))
    text(content["vendorRegistration"]["details"], (730, 1070, 872, 1226), 17, color=ink, wrap=True)
    _paste_sponsor_artwork(image, request)
    text("EVENT CONTACTS", (40, 1252, 1048, 1270), 14, bold=True)
    short_contacts, named_contacts = [], []
    for contact in content["contacts"]:
        label = contact["label"] or contact["type"]
        value = f"{label}: {contact['value']}"
        (short_contacts if label in {"Phone", "Email", "Website"} else named_contacts).append(value)
    lines = ([" | ".join(short_contacts)] if short_contacts else []) + named_contacts
    row_height = 66 / max(len(lines), 1)
    for index, line in enumerate(lines):
        text(line, (40, round(1272 + index * row_height), 1048, round(1272 + (index + 1) * row_height)), 15)


def _build_qr_template(request: FlyerRequest) -> tuple[BytesIO, BytesIO]:
    specs = _qr_specs(request)
    size = OUTPUT_SIZES[request.output_size]
    regions = _qr_template_regions(
        size, len(specs), reserve_footnote=request.content["contactsInFootnote"],
    ) if specs else []
    image = Image.new("RGBA", size, TEMPLATE_BACKGROUNDS[request.palette])
    mask = Image.new("RGBA", size, (255, 255, 255, 0))
    mask_draw = ImageDraw.Draw(mask)
    image_draw = ImageDraw.Draw(image)
    if _has_protected_information_panel(request):
        _paint_information_panel(image, request)
        width, height = size
        mask_draw.rectangle(
            (round(width * 28 / 1088), round(height * 980 / 1360), round(width * 1060 / 1088) - 1, round(height * 1344 / 1360) - 1),
            fill=(255, 255, 255, 255),
        )
    for geometry in regions:
        left, top, right, bottom = geometry
        image_draw.rectangle((left, top, right - 1, bottom - 1), fill=(255, 255, 255, 255))
        mask_draw.rectangle((left, top, right - 1, bottom - 1), fill=(255, 255, 255, 255))
    if request.content["sponsorship"]["artwork"]:
        _paste_sponsor_artwork(image, request)
        left, top, right, bottom = _sponsor_artwork_region(request)
        mask_draw.rectangle((left, top, right - 1, bottom - 1), fill=(255, 255, 255, 255))
    return _png_stream(image, "qr-slot-template.png"), _png_stream(mask, "qr-slot-mask.png")


def _detect_qr_slot_regions(
    image: Image.Image,
    expected_count: int,
) -> list[tuple[int, int, int, int]]:
    if not 1 <= expected_count <= MAX_QR_CATEGORIES:
        raise RuntimeError(f"Between 1 and {MAX_QR_CATEGORIES} QR categories are required.")
    rgb = np.asarray(image.convert("RGB"))
    target_size = image.width * 0.13
    minimum_size = round(image.width * 0.09)
    maximum_size = round(image.width * 0.20)
    candidates: list[tuple[float, tuple[int, int, int, int]]] = []
    for white_threshold in (252, 245):
        white_mask = np.all(rgb >= white_threshold, axis=2).astype(np.uint8)
        component_count, _, stats, _ = cv2.connectedComponentsWithStats(
            white_mask,
            connectivity=8,
        )
        candidates.clear()
        for component_index in range(1, component_count):
            x, y, width, height, area = stats[component_index]
            if y < image.height * 0.5:
                continue
            if not minimum_size <= width <= maximum_size:
                continue
            if not minimum_size <= height <= maximum_size:
                continue
            aspect_ratio = width / height
            fill_ratio = area / (width * height)
            if not 0.92 <= aspect_ratio <= 1.08 or fill_ratio < 0.96:
                continue
            size_error = abs(width - target_size) + abs(height - target_size)
            score = size_error + (1 - fill_ratio) * target_size
            candidates.append(
                (
                    float(score),
                    (int(x), int(y), int(x + width), int(y + height)),
                )
            )
        if len(candidates) >= expected_count:
            break
    if len(candidates) < expected_count:
        raise RuntimeError(
            f"The generated flyer contains {len(candidates)} detectable white QR slots; "
            f"{expected_count} are required."
        )
    selected = sorted(candidates, key=lambda candidate: candidate[0])[:expected_count]
    return sorted(
        (geometry for _, geometry in selected),
        key=lambda geometry: (geometry[0], geometry[1]),
    )


def _normalize_qr_slot_regions(
    image_size: tuple[int, int],
    regions: list[tuple[int, int, int, int]],
) -> list[tuple[int, int, int, int]]:
    width, height = image_size
    common_size = max(
        max(right - left, bottom - top)
        for left, top, right, bottom in regions
    )
    normalized = []
    for left, top, right, bottom in regions:
        center_x = (left + right) / 2
        center_y = (top + bottom) / 2
        normalized_left = min(max(round(center_x - common_size / 2), 0), width - common_size)
        normalized_top = min(max(round(center_y - common_size / 2), 0), height - common_size)
        normalized.append(
            (
                normalized_left,
                normalized_top,
                normalized_left + common_size,
                normalized_top + common_size,
            )
        )
    for previous, current in zip(normalized, normalized[1:]):
        if previous[2] > current[0] and previous[1] < current[3] and previous[3] > current[1]:
            raise RuntimeError("The detected QR slots are too close to normalize safely.")
    return normalized


def _composite_and_verify_qr_template(image_bytes: bytes, request: FlyerRequest) -> bytes:
    specs = _qr_specs(request)
    if not specs:
        return image_bytes
    expected_size = OUTPUT_SIZES[request.output_size]
    with Image.open(BytesIO(image_bytes)) as source:
        if source.size != expected_size:
            raise RuntimeError(
                f"Generated artwork size {source.width}x{source.height} does not match "
                f"the requested size {expected_size[0]}x{expected_size[1]}."
            )
        source.load()
        image = source.convert("RGB")
    if _has_protected_information_panel(request):
        _paint_information_panel(image, request)
        qr_regions = _qr_template_regions(image.size, len(specs), reserve_footnote=True)
    else:
        qr_regions = _normalize_qr_slot_regions(
            image.size,
            _detect_qr_slot_regions(image, len(specs)),
        )
    for (_, url), geometry in zip(specs, qr_regions, strict=True):
        left, top, right, _ = geometry
        image.paste(create_qr_image(url, right - left), (left, top))
    detector = cv2.QRCodeDetector()
    for (label, expected_url), geometry in zip(specs, qr_regions, strict=True):
        crop = np.asarray(image.crop(geometry))
        decoded_url, _, _ = detector.detectAndDecode(cv2.cvtColor(crop, cv2.COLOR_RGB2BGR))
        if decoded_url != expected_url:
            raise RuntimeError(f"The final {label.replace('-', ' ')} QR code could not be verified.")
    output = BytesIO()
    image.save(output, format="PNG")
    return output.getvalue()


def generate_flyer(
    payload: Any,
    client: OpenAI,
    cache_dir: Path,
    *,
    force: bool = False,
) -> dict[str, Any]:
    request = validate_request(payload)
    compiled = compile_prompt(payload)
    qr_specs = _qr_specs(request)
    requested_size = "x".join(str(value) for value in OUTPUT_SIZES[request.output_size])
    cache_dir.mkdir(parents=True, exist_ok=True)
    cache_path = cache_dir / f"{compiled['promptHash']}.png"
    cached = cache_path.is_file() and not force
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
            if qr_specs or request.content["sponsorship"]["artwork"]:
                template, mask = _build_qr_template(request)
                arguments["image"] = [template, *references]
                arguments["mask"] = mask
                response = client.images.edit(**arguments)
            elif references:
                response = client.images.edit(**arguments)
            else:
                arguments.pop("image")
                response = client.images.generate(**arguments)
        image_data = response.data[0].b64_json if response.data else None
        if not image_data:
            raise RuntimeError("OpenAI returned no image data.")
        image_bytes = base64.b64decode(image_data, validate=True)
        image_bytes = _composite_and_verify_qr_template(image_bytes, request)
        if request.content["sponsorship"]["artwork"]:
            with Image.open(BytesIO(image_bytes)) as opened:
                image = opened.convert("RGB")
            if image.size != OUTPUT_SIZES[request.output_size]:
                raise RuntimeError("Generated artwork dimensions do not match the requested canvas.")
            _paste_sponsor_artwork(image, request)
            image_bytes = _png_stream(image, "sponsored-flyer.png").getvalue()
        image_data = base64.b64encode(image_bytes).decode("ascii")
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
