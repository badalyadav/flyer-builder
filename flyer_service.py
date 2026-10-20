from __future__ import annotations

import base64
import hashlib
import re
from contextlib import ExitStack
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
NON_RETRYABLE_QUOTA_CODES = {
    "billing_hard_limit_reached", "insufficient_quota", "credit_balance_exhausted",
}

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


def _validate_vendors(value: Any) -> list[dict[str, str]]:
    vendors = []
    for index, item in enumerate(_list(value, "Vendors", 12), 1):
        row = _object(item, f"Vendor {index}")
        vendor = {
            "name": _text(row.get("name"), f"Vendor {index} name", 60, required=True),
            "tier": _text(row.get("tier"), f"Vendor {index} tier", 20) or "standard",
            "logo": _text(row.get("logo"), f"Vendor {index} logo", 100, required=True),
            "image": _text(row.get("image"), f"Vendor {index} image", 100),
        }
        if vendor["tier"] not in {"platinum", "standard"}:
            raise ValidationError(f"Vendor {index} tier must be platinum or standard.")
        for field in ("logo", "image"):
            filename = vendor[field]
            if not filename:
                continue
            if not re.fullmatch(r"[a-z0-9][a-z0-9-]*\.(png|jpg|jpeg|webp)", filename):
                raise ValidationError(f"Vendor {index} {field} must be a PNG, JPG, JPEG or WebP filename from the sponsor assets folder.")
            path = SPONSOR_ASSET_DIR / filename
            if not path.is_file():
                raise ValidationError(f"Vendor {index} {field} does not exist: {filename}.")
            try:
                with Image.open(path) as asset:
                    asset.verify()
            except (OSError, ValueError) as error:
                raise ValidationError(f"Vendor {index} {field} is not a readable image: {filename}.") from error
        vendors.append(vendor)
    return vendors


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
    organic = _boolean(content.get("organicComposition"), "Organic composition", default=False)
    include_vendors = _boolean(sponsorship.get("includeVendors"), "Shared sponsor heading", default=False)
    sponsors = _validate_simple_rows(content.get("sponsors", []), "Sponsors", 12, {"name": 100})
    if include_vendors:
        if sponsorship_mode != "named" or not organic:
            raise ValidationError("A shared sponsor heading requires named sponsorship and organic composition.")
        if not any(row["name"] for row in sponsors):
            raise ValidationError("Add the main sponsor first before enabling a shared sponsor heading.")
    main_sponsor_label = _text(sponsorship.get("mainSponsorLabel"), "Main sponsor label", 80)
    if main_sponsor_label and (
        sponsorship_mode != "named" or not organic or not any(row["name"] for row in sponsors)
    ):
        raise ValidationError("A main sponsor label requires organic composition and a named main sponsor.")
    preserve_artwork = _boolean(sponsorship.get("preserveArtwork"), "Preserve original sponsor artwork", default=False)
    complete_artwork = _boolean(sponsorship.get("useCompleteArtwork"), "Use complete sponsor image", default=False)
    if complete_artwork and (not organic or sponsorship_mode != "named" or not sponsorship.get("artwork")):
        raise ValidationError("A complete sponsor image requires organic composition and named sponsor artwork.")
    if preserve_artwork and (
        not include_vendors or not sponsorship.get("artwork") or len([row for row in sponsors if row["name"]]) != 1
    ):
        raise ValidationError("Original sponsor artwork requires a shared heading, one main sponsor and its artwork.")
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
            "enclosed": _boolean(registration.get("enclosed"), "Enclose attendee registration", default=False),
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
            "enclosed": _boolean(vendor_registration.get("enclosed"), "Enclose vendor registration", default=False),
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
            "includeVendors": include_vendors,
            "mainSponsorLabel": main_sponsor_label,
            "preserveArtwork": preserve_artwork,
            "useCompleteArtwork": complete_artwork,
            "artwork": sponsor_artwork,
            "heading": _text(sponsorship.get("heading"), "Sponsor heading", 80) or "Sponsored by",
            "phone": _text(sponsorship.get("phone"), "Sponsorship phone", 40, required=sponsorship_mode == "open"),
            "qrUrl": _text(sponsorship.get("qrUrl"), "Sponsorship QR destination", 240, required=sponsorship_mode == "open"),
        },
        "sponsors": sponsors,
        "vendors": _validate_vendors(content.get("vendors", [])),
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
        "organicComposition": organic,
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
    if not sponsorship["includeVendors"]:
        for tier, heading in (("platinum", "Platinum Vendors"), ("standard", "Vendors")):
            sections.append(_section(heading, [row["name"] for row in content["vendors"] if row["tier"] == tier]))
    sponsorship_lines: list[str] = []
    if sponsorship["mode"] == "open":
        sponsorship_lines = ["Become a sponsor", "Scan to donate", f"Call {sponsorship['phone']}"]
    elif sponsorship["mode"] == "named":
        names = [row["name"] for row in content["sponsors"] if row["name"]]
        if sponsorship["includeVendors"]:
            names.extend(row["name"] for row in content["vendors"])
        sponsorship_lines = [sponsorship["heading"], sponsorship["mainSponsorLabel"], *dict.fromkeys(names)]
    contact_lines = [
        f"{row['label'] or row['type']}: {row['value']}"
        for row in content["contacts"]
        if row["label"] or row["type"] or row["value"]
        if not (
            sponsorship["mode"] == "open"
            and _is_phone_contact(row, sponsorship["phone"])
        )
    ]
    if sponsorship["preserveArtwork"]:
        sponsorship_lines = []
        contact_lines = []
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


def _organic_artwork_references(request: FlyerRequest) -> list[tuple[str, str]]:
    if not request.content["organicComposition"]:
        return []
    references = []
    artwork = request.content["sponsorship"]["artwork"]
    if artwork:
        names = ", ".join(row["name"] for row in request.content["sponsors"] if row["name"])
        references.append((f"Sponsor brand: {names}", artwork))
    for vendor in request.content["vendors"]:
        for field in ("logo", "image"):
            if vendor[field]:
                references.append((f"{vendor['tier']} vendor {vendor['name']} {field}", vendor[field]))
    return references


def build_prompt(request: FlyerRequest) -> str:
    organic = request.content["organicComposition"]
    preserve_artwork = request.content["sponsorship"]["preserveArtwork"]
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
            "Do not draw any contact footnote: exact event contacts are typeset separately below the "
            "sponsor artwork after this event illustration is generated. "
            if preserve_artwork else
            "Weave the Event contact footnote naturally into the flyer's closing composition with legible "
            "typography and the same artwork, texture and ornament as the rest of the flyer. Keep it visually "
            "distinct from business branding, without a solid contact bar or a separate rectangular panel. "
            "Preserve every supplied contact name and value exactly once. "
            if organic else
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
    if artwork and not organic:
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
    vendor_direction = ""
    if organic:
        vendor_direction = (
            "ORGANIC COMPOSITION WITH ORIGINAL BRAND ARTWORK: design the event illustration, tickets, "
            "prices, two registration invitations and event contacts organically with generous negative space. "
            "Only the sponsor recognition area and QR codes are protected and reapplied exactly by the server. "
            "Do NOT draw, rewrite, straighten, crop, stylize or repeat ANY sponsor logo, brand name, sponsor "
            "heading or Platinum label elsewhere. The supplied brand references are for context only; the "
            "original pixels, including the Chaniya Choli logo's existing tilt and the COMPLETE Haven of Heat "
            "advertisement, will be placed unchanged except proportional resizing BELOW this image. "
            f"You are generating ONLY the event artwork at {_original_artwork_canvas_size(request)} pixels. "
            "Fill this supplied canvas with a complete event invitation, with generous breathing room. "
            "Include both complete registration boxes and all ticket rules INSIDE the canvas with safe margins. "
            "Do not reserve space for logos, sponsor headings, labels or contacts: those are assembled "
            "separately BELOW this artwork, never over it. Do not add any sponsor or contact copy yourself. "
            "Design the attendee invitation around the LEFT QR slot, vendor invitation around the RIGHT slot. "
            if preserve_artwork else
            "ORGANIC COMPOSITION: design the entire flyer as one original, continuous illustrated composition. "
            "Tickets, prices, registration invitations, sponsor recognition, vendor logos and contact copy "
            "must be designed by you with the same typography, material, lighting, ornament and visual rhythm "
            "as the dancers and festival artwork. There are NO pre-typeset ticket, sponsor, vendor or contact "
            "panels, no fixed lower information band and no vendor-card grid. Do not imitate a dashboard, "
            "spreadsheet, three-column footer, pasted advertisement strip or plain rectangular cards. "
            "Use elegant lettering, small illustrated details, textile-inspired dividers and negative space "
            "rather than plain utility cards. Arrange the actual vendor logos as a generous, harmonized bazaar "
            "recognition area within the artwork, not as tiny icons or a mechanically appended strip. "
            "Allow the recognition area to expand naturally when more vendors are supplied; rebalance the "
            "whole composition rather than shrinking every logo into the same fixed box. Give confirmed "
            "Platinum Vendors extra prominence only when that tier is supplied; omit empty tiers. "
            "Use each supplied logo once, preserving its lettering, proportions and brand colors; include "
            "optional business photos only when supplied. A logo already contains its business name: do not "
            "repeat that name as a redundant caption. Do not invent vendors, logos, sponsorship tiers "
            "or future-vendor placeholders. "
            "Only the exact QR codes are inserted afterward; all surrounding copy and design must be organic. "
        )
        if not preserve_artwork:
            vendor_direction += (
                "The main sponsor reference is the COMPLETE approved image: preserve all its lettering, "
                "taglines, contact line, original black background, proportions and edges. Do not crop, "
                "extract only its top mark, remove its background or duplicate its copy elsewhere. "
                "Blend the black into an organically illustrated dark central medallion or charcoal fabric "
                "inset with subtle matching trim, not a hard black rectangle on a white strip. "
                if request.content["sponsorship"]["useCompleteArtwork"] else
                "The sponsor reference is a brand source, not a finished card to paste or recreate: "
                "use its logo/name, not its frame, black rectangle, advertisement copy or contact details. "
            )
        first_reference = 1 + int(request.include_logo) + int(bool(_qr_specs(request)))
        for index, (description, filename) in enumerate(_organic_artwork_references(request), first_reference):
            identity = hashlib.sha256((SPONSOR_ASSET_DIR / filename).read_bytes()).hexdigest()
            vendor_direction += (
                f"Post-processing asset ONLY, NOT visible copy: {description} ({filename}); identity: {identity}. "
                if preserve_artwork else
                f"Reference image {index}: {description} ({filename}); asset identity: {identity}. "
            )
        if request.content["sponsorship"]["includeVendors"] and not preserve_artwork:
            primary = next(row["name"] for row in request.content["sponsors"] if row["name"])
            heading = request.content["sponsorship"]["heading"]
            placement = (
                "centered above the supporting brands"
                if request.content["sponsorship"]["useCompleteArtwork"] else
                "at the left or centered above the supporting brands"
            )
            vendor_direction += (
                f"Use ONE shared '{heading}' heading spanning ALL supplied sponsor and vendor logos. "
                f"{primary} is the main sponsor: place its logo FIRST in reading order, {placement}, "
                "with approximately 25% more visual area and slightly "
                "greater prominence than each other logo. Preserve its original aspect ratio, not a stretched "
                "or cropped mark. Follow with the other brands, each clearly readable and included under the "
                "same shared heading. Do not attach this heading to just one logo, repeat it, or create a "
                "separate Vendors recognition heading. Vendor registration remains a separate invitation. "
            )
        main_sponsor_label = request.content["sponsorship"]["mainSponsorLabel"]
        if main_sponsor_label and not preserve_artwork:
            primary = next(row["name"] for row in request.content["sponsors"] if row["name"])
            vendor_direction += (
                f"Print the exact label '{main_sponsor_label}' directly with {primary}'s logo ONLY. "
                "It identifies that main sponsor, not the whole sponsor group. Do not apply this label "
                "to any other brand or replace the shared sponsor heading with it. "
            )
        for key, label in (("registration", "Tickets & registration"), ("vendorRegistration", "Diwali Bazaar vendors")):
            registration = request.content[key]
            if registration["enabled"] and registration["enclosed"]:
                vendor_direction += (
                    f"Give '{registration['heading'] or label}' its own distinct enclosing box, designed by "
                    "you as part of the artwork: an elegant, complete ornamental border with warm textured "
                    "fill, coordinated typography and a clear association between its explanatory invitation "
                    "and QR slot. Keep the ticket fees inside the attendee box only. These are artist-designed "
                    "enclosures, NOT prepainted cards or a post-processing overlay. "
                )
    vendor_regions = _vendor_showcase_regions(request)
    if vendor_regions:
        vendor_direction = (
            f"The vendor showcase is already typeset and protected in these pixel rectangles: "
            f"{[(heading, bounds) for heading, _, bounds in vendor_regions]}. "
            f"Finish ALL main artwork, activity image icons and captions above y={vendor_regions[0][2][1]}. "
            "Keep Platinum Vendors first with larger cards, followed by Vendors. Preserve every supplied "
            "logo and business photo without redrawing, cropping, recoloring or replacing them. "
            "The server reapplies these exact cards after generation. Do not repeat vendor names or logos "
            "outside this band, invent vendors or benefits, or confuse recognition with vendor registration. "
            "Keep the pre-embedded QR slots at their exact original coordinates. "
        )
        for vendor in request.content["vendors"]:
            for field in ("logo", "image"):
                if vendor[field]:
                    identity = hashlib.sha256((SPONSOR_ASSET_DIR / vendor[field]).read_bytes()).hexdigest()
                    vendor_direction += f"Vendor {vendor['name']} {field} asset identity: {identity}. "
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
        f"{vendor_direction}"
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
    scale = size // rendered.width
    if scale < 1:
        raise ValidationError(f"QR image size must be at least {rendered.width} pixels.")
    rendered = rendered.resize(
        (rendered.width * scale, rendered.height * scale), Image.Resampling.NEAREST,
    )
    image = Image.new("RGB", (size, size), "white")
    offset = (size - rendered.width) // 2
    image.paste(rendered, (offset, offset))
    return image


def _png_stream(image: Image.Image, name: str) -> BytesIO:
    stream = BytesIO()
    image.save(stream, format="PNG")
    stream.name = name
    stream.seek(0)
    return stream


def _original_artwork_region(request: FlyerRequest) -> tuple[int, int, int, int]:
    width, height = OUTPUT_SIZES[request.output_size]
    return (0, int(height * 0.72) // 16 * 16, width, round(height * 0.94))


def _original_artwork_canvas_size(request: FlyerRequest) -> tuple[int, int]:
    _, top, width, _ = _original_artwork_region(request)
    return width, top


def _original_artwork_qr_regions(request: FlyerRequest) -> list[tuple[int, int, int, int]]:
    return _qr_template_regions(_original_artwork_canvas_size(request), len(_qr_specs(request))) if _qr_specs(request) else []


def _original_artwork_slots(request: FlyerRequest) -> list[tuple[str, tuple[int, int, int, int]]]:
    width, height = OUTPUT_SIZES[request.output_size]
    _, top, _, bottom = _original_artwork_region(request)
    margin, gap = round(width * 0.025), round(width * 0.02)
    heading_height = round(height * 0.025)
    label_height = round(height * 0.02)
    body_top = top + heading_height + gap
    main_right = round(width * 0.34)
    slots = [(request.content["sponsorship"]["artwork"], (
        margin, body_top + label_height, main_right, bottom - gap,
    ))]
    vendors = request.content["vendors"]
    if not vendors:
        return slots
    columns = min(3, len(vendors))
    rows = (len(vendors) + columns - 1) // columns
    cell_width = (width - margin - main_right - gap) / columns
    cell_height = (bottom - gap - body_top) / rows
    for index, vendor in enumerate(vendors):
        left = round(main_right + gap + index % columns * cell_width)
        y = round(body_top + index // columns * cell_height)
        filenames = [vendor[key] for key in ("logo", "image") if vendor[key]]
        for asset_index, filename in enumerate(filenames):
            asset_width = (cell_width - gap) / len(filenames)
            slots.append((filename, (
                round(left + asset_index * asset_width), y,
                round(left + (asset_index + 1) * asset_width), round(y + cell_height - gap),
            )))
    return slots


def _paste_original_artwork(image: Image.Image, request: FlyerRequest) -> None:
    left, top, right, bottom = _original_artwork_region(request)
    draw = ImageDraw.Draw(image)
    draw.rectangle((left, top, right - 1, bottom - 1), fill="#fffdf8")

    def heading(value: str, center_x: int, y: int, maximum_width: int, size: int) -> None:
        for point_size in range(size, 7, -1):
            for filename in ("arialbd.ttf", "DejaVuSans-Bold.ttf"):
                try:
                    font = ImageFont.truetype(filename, point_size)
                    break
                except OSError:
                    continue
            else:
                raise RuntimeError("A supported font is required for original sponsor artwork.")
            if draw.textlength(value, font=font) <= maximum_width:
                draw.text((center_x, y), value, font=font, anchor="mt", fill="#592a24")
                return
        raise RuntimeError(f"Sponsor heading does not fit: {value}")

    heading(request.content["sponsorship"]["heading"], image.width // 2,
            top + round(image.height * 0.005), round(image.width * 0.9), round(image.height * 0.016))
    slots = _original_artwork_slots(request)
    _, (main_left, main_top, main_right, _) = slots[0]
    label = request.content["sponsorship"]["mainSponsorLabel"]
    if label:
        heading(label, (main_left + main_right) // 2, main_top - round(image.height * 0.018),
                main_right - main_left, round(image.height * 0.011))
    for filename, (x, y, x2, y2) in slots:
        with Image.open(SPONSOR_ASSET_DIR / filename) as opened:
            asset = opened.convert("RGBA")
        fitted = ImageOps.contain(asset, (x2 - x, y2 - y), Image.Resampling.LANCZOS)
        image.paste(fitted, (x + (x2 - x - fitted.width) // 2, y + (y2 - y - fitted.height) // 2), fitted)
    draw.rectangle((0, bottom, image.width - 1, image.height - 1), fill="#fffdf8")
    contacts = request.content["contacts"]
    line_height = (image.height - bottom) / max(len(contacts), 1)
    for index, contact in enumerate(contacts):
        value = f"{contact['label'] or contact['type']}: {contact['value']}"
        heading(value, image.width // 2, round(bottom + index * line_height + line_height * 0.15),
                round(image.width * 0.94), min(round(image.height * 0.011), round(line_height * 0.7)))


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
    if not artwork or request.content["organicComposition"]:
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
        not content["organicComposition"]
        and content["sponsorship"]["artwork"] and content["contactsInFootnote"]
        and content["registration"]["enabled"] and content["vendorRegistration"]["enabled"]
    )


def _vendor_showcase_regions(
    request: FlyerRequest,
) -> list[tuple[str, list[dict[str, str]], tuple[int, int, int, int]]]:
    if request.content["organicComposition"]:
        return []
    groups = [
        (heading, [row for row in request.content["vendors"] if row["tier"] == tier], card_height)
        for tier, heading, card_height in (("platinum", "Platinum Vendors", 140), ("standard", "Vendors", 110))
    ]
    top = 960 - sum(32 + ((len(rows) + 3) // 4) * card_height for _, rows, card_height in groups if rows)
    width, height = OUTPUT_SIZES[request.output_size]
    regions = []
    for heading, rows, card_height in groups:
        if not rows:
            continue
        bottom = top + 32 + ((len(rows) + 3) // 4) * card_height
        bounds = (
            round(28 * width / 1088), round(top * height / 1360),
            round(1060 * width / 1088), round(bottom * height / 1360),
        )
        regions.append((heading, rows, bounds))
        top = bottom
    return regions


def _paint_vendor_showcase(image: Image.Image, request: FlyerRequest) -> None:
    draw = ImageDraw.Draw(image)
    scale = image.height / 1360
    gap = max(1, round(8 * scale))

    def label(value: str, bounds: tuple[int, int, int, int], size: int) -> None:
        left, top, right, bottom = bounds
        for point_size in range(round(size * scale), round(12 * scale) - 1, -1):
            for filename in ("arialbd.ttf", "DejaVuSans-Bold.ttf"):
                try:
                    font = ImageFont.truetype(filename, point_size)
                    break
                except OSError:
                    continue
            else:
                raise RuntimeError("A supported font is required to render vendor cards.")
            lines, line = [], ""
            for word in value.split():
                candidate = f"{line} {word}" if line else word
                if line and draw.textlength(candidate, font=font) > right - left:
                    lines.append(line)
                    line = word
                else:
                    line = candidate
            rendered = "\n".join([*lines, line])
            bbox = draw.multiline_textbbox((0, 0), rendered, font=font, spacing=1, align="center")
            text_width, text_height = bbox[2] - bbox[0], bbox[3] - bbox[1]
            if text_width <= right - left and text_height <= bottom - top:
                draw.multiline_text(
                    (left + (right - left - text_width) / 2 - bbox[0], top + (bottom - top - text_height) / 2 - bbox[1]),
                    rendered, font=font, spacing=1, align="center", fill="#3d2119",
                )
                return
        raise RuntimeError(f"Vendor card text does not fit: {value}")

    for heading, vendors, bounds in _vendor_showcase_regions(request):
        left, top, right, bottom = bounds
        draw.rectangle((left, top, right - 1, bottom - 1), fill="#fff3d0")
        heading_bottom = top + round(32 * scale)
        label(heading, (left, top, right, heading_bottom), 22)
        columns = min(4, len(vendors))
        rows = (len(vendors) + columns - 1) // columns
        card_width = (right - left) / columns
        card_height = (bottom - heading_bottom) / rows
        for index, vendor in enumerate(vendors):
            x = round(left + index % columns * card_width) + gap
            y = round(heading_bottom + index // columns * card_height) + gap
            x2 = round(left + (index % columns + 1) * card_width) - gap
            y2 = round(heading_bottom + (index // columns + 1) * card_height) - gap
            draw.rounded_rectangle((x, y, x2, y2), radius=gap, fill="#fffaf0", outline="#d4ad68")
            name_bottom = y + round(34 * scale)
            label(vendor["name"], (x + gap, y, x2 - gap, name_bottom), 18)
            filenames = [vendor[field] for field in ("logo", "image") if vendor[field]]
            slot_width = (x2 - x - gap) // len(filenames)
            for slot, filename in enumerate(filenames):
                with Image.open(SPONSOR_ASSET_DIR / filename) as opened:
                    asset = ImageOps.exif_transpose(opened).convert("RGBA")
                fitted = ImageOps.contain(asset, (slot_width - gap, y2 - name_bottom - gap), Image.Resampling.LANCZOS)
                position = (
                    x + gap + slot * slot_width + (slot_width - gap - fitted.width) // 2,
                    name_bottom + (y2 - name_bottom - fitted.height) // 2,
                )
                image.paste(fitted, position, fitted)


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
    if request.content["sponsorship"]["preserveArtwork"]:
        size = _original_artwork_canvas_size(request)
        regions = _original_artwork_qr_regions(request)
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
    if request.content["sponsorship"]["artwork"] and not request.content["organicComposition"]:
        _paste_sponsor_artwork(image, request)
        left, top, right, bottom = _sponsor_artwork_region(request)
        mask_draw.rectangle((left, top, right - 1, bottom - 1), fill=(255, 255, 255, 255))
    if not request.content["organicComposition"]:
        _paint_vendor_showcase(image, request)
    for _, _, (left, top, right, bottom) in _vendor_showcase_regions(request):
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
    minimum_size = max(96, round(target_size * 0.5))
    maximum_size = round(image.width * 0.20)
    candidates: list[tuple[float, tuple[int, int, int, int]]] = []
    for white_threshold in (252, 245):
        white_mask = np.all(rgb >= white_threshold, axis=2).astype(np.uint8)
        component_count, _, stats, _ = cv2.connectedComponentsWithStats(
            white_mask,
            connectivity=8,
        )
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
            geometry = (int(x), int(y), int(x + width), int(y + height))
            duplicate = False
            for _, (left, top, right, bottom) in candidates:
                overlap_width = max(0, min(geometry[2], right) - max(geometry[0], left))
                overlap_height = max(0, min(geometry[3], bottom) - max(geometry[1], top))
                smaller_area = min(int(width * height), (right - left) * (bottom - top))
                if overlap_width * overlap_height > smaller_area * 0.5:
                    duplicate = True
                    break
            if not duplicate:
                candidates.append((float(score), geometry))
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
    organic = request.content["organicComposition"]
    preserve_artwork = request.content["sponsorship"]["preserveArtwork"]
    if organic and not specs and not preserve_artwork:
        return image_bytes
    if not specs and not request.content["vendors"] and not request.content["sponsorship"]["artwork"]:
        return image_bytes
    expected_size = _original_artwork_canvas_size(request) if preserve_artwork else OUTPUT_SIZES[request.output_size]
    with Image.open(BytesIO(image_bytes)) as source:
        if source.size != expected_size:
            raise RuntimeError(
                f"Generated artwork size {source.width}x{source.height} does not match "
                f"the requested size {expected_size[0]}x{expected_size[1]}."
            )
        source.load()
        image = source.convert("RGB")
    if preserve_artwork:
        qr_regions = _normalize_qr_slot_regions(image.size, _detect_qr_slot_regions(image, len(specs))) if specs else []
        canvas = Image.new("RGB", OUTPUT_SIZES[request.output_size], "#fffdf8")
        canvas.paste(image, (0, 0))
        image = canvas
        _paste_original_artwork(image, request)
    elif _has_protected_information_panel(request):
        _paint_information_panel(image, request)
        qr_regions = _qr_template_regions(image.size, len(specs), reserve_footnote=True)
    elif request.content["vendors"] and not organic:
        qr_regions = _qr_template_regions(
            image.size, len(specs), reserve_footnote=request.content["contactsInFootnote"],
        ) if specs else []
    elif specs:
        qr_regions = _normalize_qr_slot_regions(
            image.size,
            _detect_qr_slot_regions(image, len(specs)),
        )
    else:
        qr_regions = []
    if not organic:
        _paste_sponsor_artwork(image, request)
        _paint_vendor_showcase(image, request)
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
        with ExitStack() as stack:
            references = [stack.enter_context(LOGO_PATH.open("rb"))] if request.include_logo else []
            references.extend(
                stack.enter_context((SPONSOR_ASSET_DIR / filename).open("rb"))
                for _, filename in _organic_artwork_references(request)
                if not request.content["sponsorship"]["preserveArtwork"]
            )
            arguments: dict[str, Any] = {
                "image": references,
                "model": MODEL,
                "prompt": compiled["prompt"],
                "size": (
                    "x".join(str(value) for value in _original_artwork_canvas_size(request))
                    if request.content["sponsorship"]["preserveArtwork"] else requested_size
                ),
                "quality": QUALITY,
                "output_format": "png",
                "n": 1,
            }
            if qr_specs or request.content["sponsorship"]["preserveArtwork"] or (
                not request.content["organicComposition"]
                and (request.content["sponsorship"]["artwork"] or request.content["vendors"])
            ):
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
        if request.content["sponsorship"]["preserveArtwork"]:
            (cache_dir / f"{compiled['promptHash']}.artwork.png").write_bytes(image_bytes)
        try:
            image_bytes = _composite_and_verify_qr_template(image_bytes, request)
        except RuntimeError:
            (cache_dir / f"{compiled['promptHash']}.rejected.png").write_bytes(image_bytes)
            raise
        if request.content["sponsorship"]["artwork"] and not request.content["organicComposition"]:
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
