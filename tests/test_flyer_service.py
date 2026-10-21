import base64
import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace

import cv2
import numpy as np
from PIL import Image, ImageChops, ImageDraw
import qrcode

from flyer_service import (
    MODEL,
    PALETTE_DIRECTIONS,
    QUALITY,
    TEMPLATE_BACKGROUNDS,
    ValidationError,
    _build_qr_template,
    _detect_qr_slot_regions,
    _normalize_qr_slot_regions,
    _qr_template_regions,
    compile_prompt,
    create_qr_image,
    generate_flyer,
    validate_request,
)


def valid_payload():
    return {
        "content": {
            "organizers": [
                {
                    "name": "Redmond Hindu Temple & Culture Center",
                }
            ],
            "event": {
                "title": "Ganesh Chaturthi",
                "subtitle": "Sri Ganesha Puja & Celebration",
                "category": "Devotional celebration",
                "description": "Join us for prayer and community celebration.",
            },
            "occurrence": {
                "dayLabel": "Monday",
                "startDate": "2026-09-14",
                "endDate": "",
                "startTime": "18:00",
                "endTime": "20:00",
                "recurrence": "",
            },
            "venue": {
                "name": "Redmond Hindu Temple & Cultural Center",
                "address": "18210 Redmond Way, Suite 300, Redmond, WA 98052",
                "room": "",
                "accessibility": "Free parking",
            },
            "schedule": [
                {"date": "", "startTime": "18:00", "endTime": "", "title": "Sri Ganesha Puja", "section": "", "description": ""},
                {"date": "", "startTime": "19:30", "endTime": "", "title": "Aarti", "section": "", "description": ""},
            ],
            "dayDetails": [],
            "eventFeatures": [
                {"section": "Ticket Pricing", "title": "Early Bird", "details": "$11"},
                {"section": "Prizes", "title": "Best Dance", "details": ""},
            ],
            "registration": {
                "enabled": False,
                "heading": "Attendee registration",
                "url": "",
                "details": "",
            },
            "registrationFees": [],
            "vendorRegistration": {
                "enabled": False,
                "heading": "Diwali Bazaar vendors",
                "url": "",
                "details": "",
            },
            "activities": [],
            "highlights": [{"label": "Admission", "value": "All are welcome"}],
            "sponsorship": {"mode": "named", "heading": "Brought to you by", "phone": "+1 (425) 766-3352", "qrUrl": "https://link.clover.com/urlshortener/wbsJ3y"},
            "sponsors": [{"name": "Sharma Family"}],
            "contacts": [{"type": "Website", "label": "Website", "value": "www.example.org"}],
            "callsToAction": [{"label": "Register", "value": "example.org/register", "note": "Registration required"}],
            "footer": "With blessings from the temple family",
            "includeDetailsInFooter": False,
        },
        "visualSubject": "Lord Ganesha surrounded by marigolds and glowing diyas",
        "flyerType": "event",
        "palette": "maroon-gold",
        "layout": "balanced",
        "outputSize": "standard",
    }


class FakeImages:
    def __init__(self):
        self.arguments = None
        self.calls = 0

    def edit(self, **arguments):
        self.arguments = arguments
        self.calls += 1
        dimensions = tuple(int(value) for value in arguments["size"].split("x"))
        image = Image.new("RGB", dimensions, "#6f1d2c")
        if "mask" in arguments:
            template = arguments["image"][0]
            mask = arguments["mask"]
            template.seek(0)
            mask.seek(0)
            with Image.open(template) as template_image:
                protected = template_image.convert("RGB")
            with Image.open(mask) as mask_image:
                protected_mask = mask_image.getchannel("A")
            image = Image.composite(protected, image, protected_mask)
            template.seek(0)
            mask.seek(0)
        output = BytesIO()
        image.save(output, format="PNG")
        return SimpleNamespace(data=[SimpleNamespace(b64_json=base64.b64encode(output.getvalue()).decode("ascii"))])

    def generate(self, **arguments):
        return self.edit(**arguments)

class FlyerServiceTests(unittest.TestCase):
    def test_compiles_all_rich_preset_sections(self):
        result = compile_prompt(valid_payload())
        prompt = result["prompt"]
        for heading in (
            "[Organizer]",
            "[Event]",
            "[When]",
            "[Where]",
            "[Program]",
            "[Event features: Ticket Pricing]",
            "[Event features: Prizes]",
            "[Highlights]",
            "[Sponsors]",
            "[Contact]",
            "[Action]",
            "[Footer]",
        ):
            self.assertIn(heading, prompt)
        self.assertIn("Monday, September 14, 2026", prompt)
        self.assertIn("6:00 PM — Sri Ganesha Puja", prompt)
        self.assertIn("Early Bird — $11", prompt)
        self.assertIn("concurrent attractions", prompt)
        self.assertNotIn("Day: Monday", prompt)
        self.assertNotIn("Phone (Phone)", prompt)
        self.assertNotIn("Category:", prompt)
        self.assertIn("exact artwork captions explicitly requested in the Subject", prompt)
        self.assertIn("Do not invent decorative filler copy", prompt)
        self.assertIn("show no more than two such phrases", prompt)
        self.assertEqual(result, compile_prompt(valid_payload()))

    def test_validates_required_presets(self):
        request = validate_request(valid_payload())
        self.assertEqual(request.content["event"]["title"], "Ganesh Chaturthi")
        self.assertEqual(request.output_size, "standard")
        self.assertTrue(request.include_logo)
        self.assertEqual(len(request.content["schedule"]), 2)
        self.assertEqual(len(request.content["eventFeatures"]), 2)

        invalid = valid_payload()
        invalid["content"]["organizers"] = []
        with self.assertRaisesRegex(ValidationError, "At least one organizer"):
            validate_request(invalid)

    def test_visual_subject_accepts_a_rich_brief(self):
        payload = valid_payload()
        payload["visualSubject"] = "Detailed devotional scene. " * 100

        request = validate_request(payload)

        self.assertGreater(len(request.visual_subject), 240)
        self.assertIn(request.visual_subject, compile_prompt(payload)["prompt"])

    def test_rejects_invalid_dates_and_times(self):
        invalid = valid_payload()
        invalid["content"]["occurrence"]["startDate"] = "2026-99-99"
        with self.assertRaisesRegex(ValidationError, "valid date"):
            validate_request(invalid)

        invalid = valid_payload()
        invalid["content"]["schedule"][0]["startTime"] = "nope"
        with self.assertRaisesRegex(ValidationError, "valid time"):
            validate_request(invalid)

    def test_optional_empty_rows_are_allowed_and_omitted(self):
        payload = valid_payload()
        payload["content"]["highlights"] = [{"label": "", "value": ""}]
        prompt = compile_prompt(payload)["prompt"]
        self.assertNotIn("[Highlights]", prompt)

    def test_registration_vendor_and_activity_sections_are_independent(self):
        payload = valid_payload()
        payload["content"]["registration"] = {
            "enabled": True,
            "heading": "Entry tickets & attendee registration",
            "url": "https://redmondhindutempleandculturalcenter.org/register-attendee/",
            "details": "Register before arriving.",
        }
        payload["content"]["registrationFees"] = [
            {"name": "Adult early bird", "price": "$11", "details": ""},
            {"name": "Children under 10", "price": "Free", "details": ""},
        ]
        payload["content"]["vendorRegistration"] = {
            "enabled": True,
            "heading": "Call for Diwali Bazaar vendors",
            "url": "https://redmondhindutempleandculturalcenter.org/register-vendor/",
            "details": "Reserve a stall for festive goods.",
        }
        payload["content"]["activities"] = [
            {"title": "Delicious vegetarian food", "details": "Festive favorites"},
            {"title": "Games with prizes", "details": "Best Dress and Best Dance"},
        ]

        prompt = compile_prompt(payload)["prompt"]

        self.assertIn("[Entry tickets & attendee registration]", prompt)
        self.assertIn("Adult early bird — $11", prompt)
        self.assertIn("[Call for Diwali Bazaar vendors]", prompt)
        self.assertIn("[Activities]", prompt)
        self.assertIn("Delicious vegetarian food — Festive favorites", prompt)
        self.assertIn("exactly 2 pure-white square QR slots", prompt)
        self.assertIn("every one must remain separately detectable", prompt)
        self.assertIn("server will replace each white slot with an exact QR code", prompt)
        self.assertIn("1: attendee registration; 2: vendor registration", prompt)
        self.assertIn("continuous non-white colored gutter", prompt)
        self.assertIn("Never connect or blend a protected slot", prompt)
        self.assertNotIn("ALPHA-CHANNEL QR PLACEMENT PROTOCOL", prompt)
        self.assertNotIn("Scan the attendee registration QR code", prompt)
        self.assertNotIn("Scan the vendor registration QR code", prompt)

        changed = valid_payload()
        changed["content"]["registration"] = payload["content"]["registration"]
        original_hash = compile_prompt(changed)["promptHash"]
        changed["content"]["registration"]["url"] = "https://example.org/different-registration/"
        self.assertNotEqual(original_hash, compile_prompt(changed)["promptHash"])

    def test_enabled_registration_requires_https_destination(self):
        payload = valid_payload()
        payload["content"]["registration"]["enabled"] = True
        payload["content"]["registration"]["url"] = "http://example.org/register"
        with self.assertRaisesRegex(ValidationError, "valid HTTPS URL"):
            validate_request(payload)

    def test_can_place_sponsorship_contact_and_actions_in_footer(self):
        payload = valid_payload()
        payload["content"]["sponsorship"]["mode"] = "open"
        payload["content"]["includeDetailsInFooter"] = True

        prompt = compile_prompt(payload)["prompt"]

        self.assertNotIn("[Sponsorship]", prompt)
        self.assertNotIn("[Contact]", prompt)
        self.assertNotIn("[Action]", prompt)
        self.assertIn(
            "[Footer]\nWith blessings from the temple family\nBecome a sponsor\n"
            "Scan to donate\nCall +1 (425) 766-3352\nWebsite: www.example.org\n"
            "Register | example.org/register | Registration required",
            prompt,
        )
        self.assertIn("visually integrated footer", prompt)

    def test_calendar_event_flyer_does_not_require_a_program(self):
        payload = valid_payload()
        payload["content"]["schedule"] = []
        prompt = compile_prompt(payload)["prompt"]
        self.assertNotIn("[Program]", prompt)
        self.assertIn("calendar-backed event or festival", prompt)

    def test_recurring_flyer_requires_a_schedule(self):
        payload = valid_payload()
        payload["flyerType"] = "recurring"
        payload["content"]["schedule"] = []
        with self.assertRaisesRegex(ValidationError, "At least one schedule item"):
            validate_request(payload)

    def test_recurring_flyer_can_target_a_specific_occurrence(self):
        payload = valid_payload()
        payload["flyerType"] = "recurring"
        payload["content"]["occurrence"].update(
            {
                "dayLabel": "Every Monday",
                "startDate": "2026-09-14",
                "recurrence": "Every Monday",
            }
        )

        prompt = compile_prompt(payload)["prompt"]

        self.assertIn("Monday, September 14, 2026", prompt)
        self.assertIn("Every Monday", prompt)
        self.assertIn("This flyer is for one specific occurrence", prompt)

    def test_multi_day_flyer_formats_everyday_and_special_ceremonies(self):
        payload = valid_payload()
        payload["flyerType"] = "multi-day"
        payload["content"]["occurrence"]["startDate"] = "2026-10-11"
        payload["content"]["occurrence"]["endDate"] = "2026-10-19"
        payload["content"]["schedule"] = [
            {
                "date": "",
                "startTime": "18:00",
                "endTime": "",
                "title": "Puja",
                "devotion": "Maa Durga",
                "description": "",
            },
            {
                "date": "2026-10-18",
                "startTime": "19:00",
                "endTime": "",
                "title": "Kanya Pujan",
                "devotion": "Kanya Kumari",
                "description": "",
            },
        ]
        payload["content"]["dayDetails"] = [
            {
                "day": "Day 1",
                "divineForm": "Maa Shailaputri",
                "significance": "Strength, stability and auspicious beginnings",
                "observance": "Kalash Sthapana and Ghatasthapana",
            },
            {
                "day": "Day 8",
                "divineForm": "Maa Mahagauri",
                "significance": "Purity, peace and divine grace",
                "observance": "Durga Ashtami and Kanya Pujan",
            },
        ]

        prompt = compile_prompt(payload)["prompt"]

        self.assertIn("Sunday, October 11, 2026 through Monday, October 19, 2026", prompt)
        self.assertIn("Every day | 6:00 PM — Puja | Devotion: Maa Durga", prompt)
        self.assertIn(
            "Special on Sunday, October 18, 2026 | 7:00 PM — Kanya Pujan | Devotion: Kanya Kumari",
            prompt,
        )
        self.assertIn("[Day-by-day observances]", prompt)
        self.assertIn(
            "Day 1 | Divine form: Maa Shailaputri | Significance: Strength, stability and auspicious beginnings "
            "| Observance: Kalash Sthapana and Ghatasthapana",
            prompt,
        )
        self.assertIn("multi-day program announcement", prompt)

    def test_day_details_are_omitted_from_single_day_flyers(self):
        payload = valid_payload()
        payload["content"]["dayDetails"] = [
            {
                "day": "Day 1",
                "divineForm": "Maa Shailaputri",
                "significance": "Auspicious beginnings",
                "observance": "",
            }
        ]

        self.assertNotIn("[Day-by-day observances]", compile_prompt(payload)["prompt"])

    def test_multi_day_flyer_accepts_sixteen_day_detail_rows(self):
        payload = valid_payload()
        payload["flyerType"] = "multi-day"
        payload["content"]["occurrence"]["startDate"] = "2026-09-26"
        payload["content"]["occurrence"]["endDate"] = "2026-10-10"
        payload["content"]["dayDetails"] = [
            {
                "day": f"Observance {index}",
                "divineForm": "",
                "significance": "Day significance",
                "observance": "",
            }
            for index in range(1, 17)
        ]

        request = validate_request(payload)

        self.assertEqual(len(request.content["dayDetails"]), 16)

    def test_schedule_items_can_be_grouped_into_named_sections(self):
        payload = valid_payload()
        payload["content"]["schedule"][0]["section"] = "Daily Program"
        payload["content"]["schedule"][1]["section"] = "Kanjak Puja"

        prompt = compile_prompt(payload)["prompt"]

        self.assertIn("[Daily Program]\n6:00 PM — Sri Ganesha Puja", prompt)
        self.assertIn("[Kanjak Puja]\n7:30 PM — Aarti", prompt)
        self.assertNotIn("[Program]", prompt)

    def test_multi_day_flyer_validates_date_range_and_special_dates(self):
        payload = valid_payload()
        payload["flyerType"] = "multi-day"
        payload["content"]["occurrence"]["endDate"] = ""
        with self.assertRaisesRegex(ValidationError, "both a start date and an end date"):
            validate_request(payload)

        payload["content"]["occurrence"]["endDate"] = "2026-09-10"
        with self.assertRaisesRegex(ValidationError, "on or after the start date"):
            validate_request(payload)

        payload["content"]["occurrence"]["endDate"] = "2026-09-30"
        payload["content"]["schedule"][0]["date"] = "2026-10-01"
        with self.assertRaisesRegex(ValidationError, "within the multi-day date range"):
            validate_request(payload)

    def test_rejects_deferred_flyer_types(self):
        payload = valid_payload()
        payload["flyerType"] = "sponsorship"
        with self.assertRaisesRegex(ValidationError, "not supported"):
            validate_request(payload)

    def test_content_palette_and_layout_change_fingerprint(self):
        original = compile_prompt(valid_payload())
        changed = valid_payload()
        changed["content"]["event"]["title"] = "Diwali"
        changed["palette"] = "peacock-jewel"
        changed["layout"] = "hero-left"
        compiled = compile_prompt(changed)
        self.assertIn("\nDiwali\n", compiled["prompt"])
        self.assertIn("peacock teal", compiled["prompt"])
        self.assertIn("artwork on the left", compiled["prompt"])
        self.assertNotEqual(original["promptHash"], compiled["promptHash"])

        changed = valid_payload()
        changed["outputSize"] = "large"
        self.assertNotEqual(original["promptHash"], compile_prompt(changed)["promptHash"])

        changed = valid_payload()
        changed["includeLogo"] = False
        compiled = compile_prompt(changed)
        self.assertIn("Do not include or invent an organizer logo", compiled["prompt"])
        self.assertNotEqual(original["promptHash"], compiled["promptHash"])

        self.assertIn("roughly 8-10% of the canvas width", original["prompt"])
        self.assertIn("unchanged, high-fidelity visual asset", original["prompt"])
        self.assertIn("Do not redraw, regenerate, reinterpret, restyle, simplify", original["prompt"])

        changed = valid_payload()
        changed["logoSize"] = "large"
        changed["logoFidelity"] = "low"
        self.assertEqual(original, compile_prompt(changed))

    def test_all_palettes_compile_with_role_based_directions(self):
        expected_palette_terms = {
            "maroon-gold": "deep temple maroon",
            "saffron-sunrise": "luminous saffron",
            "peacock-jewel": "sapphire blue only for secondary depth",
            "lotus-rose": "lotus rose for headings",
            "sandalwood": "dark sandalwood for readable text",
            "evening-aarti": "midnight indigo as the dominant background",
            "kumkum-marigold": "kumkum crimson for headings",
            "temple-jade": "temple jade for headings",
            "navratri-orange": "2026 Day 1 Navratri color, vivid orange",
            "navratri-white": "2026 Day 2 Navratri color, luminous white",
            "navratri-red": "2026 Day 3 Navratri color, auspicious red",
            "navratri-royal-blue": "2026 Day 4 Navratri color, saturated royal blue",
            "navratri-yellow": "2026 Day 5 Navratri color, radiant yellow",
            "navratri-green": "2026 Day 6 Navratri color, rich devotional green",
            "navratri-grey": "2026 Day 7 Navratri color, dignified silver-grey",
            "navratri-purple": "2026 Day 8 Navratri color, rich ceremonial purple",
            "navratri-peacock-green": "2026 Day 9 Navratri color, luminous peacock green",
        }
        self.assertEqual(set(PALETTE_DIRECTIONS), set(expected_palette_terms))
        self.assertEqual(set(TEMPLATE_BACKGROUNDS), set(expected_palette_terms))

        fingerprints = set()
        for palette, expected_term in expected_palette_terms.items():
            with self.subTest(palette=palette):
                payload = valid_payload()
                payload["palette"] = palette
                compiled = compile_prompt(payload)
                self.assertIn("60/30/10 hierarchy", compiled["prompt"])
                self.assertIn(expected_term, compiled["prompt"])
                fingerprints.add(compiled["promptHash"])

        self.assertEqual(len(fingerprints), len(expected_palette_terms))

    def test_rejects_unsupported_palette(self):
        payload = valid_payload()
        payload["palette"] = "festival-rainbow"
        with self.assertRaisesRegex(ValidationError, "selected palette is not supported"):
            validate_request(payload)

    def test_generation_is_high_quality_and_cached_by_prompt(self):
        images = FakeImages()
        with tempfile.TemporaryDirectory() as directory:
            cache_dir = Path(directory)
            first = generate_flyer(valid_payload(), SimpleNamespace(images=images), cache_dir)
            second = generate_flyer(valid_payload(), SimpleNamespace(images=images), cache_dir)
            fresh = generate_flyer(
                valid_payload(),
                SimpleNamespace(images=images),
                cache_dir,
                force=True,
            )

        self.assertFalse(first["cached"])
        self.assertTrue(second["cached"])
        self.assertFalse(fresh["cached"])
        self.assertEqual(first["imageDataUrl"], second["imageDataUrl"])
        self.assertEqual(images.calls, 2)
        self.assertEqual(images.arguments["model"], MODEL)
        self.assertEqual(images.arguments["quality"], QUALITY)
        self.assertEqual(images.arguments["size"], "1088x1360")
        self.assertNotIn("input_fidelity", images.arguments)
        self.assertEqual([Path(image.name).name for image in images.arguments["image"]], ["orig-rhtcc-logo.jpg"])

        encoded = first["imageDataUrl"].partition(",")[2]
        with Image.open(BytesIO(base64.b64decode(encoded))) as result:
            self.assertEqual(result.size, (1088, 1360))

    def test_sponsorship_modes_control_copy_and_protected_qr(self):
        open_payload = valid_payload()
        open_payload["content"]["sponsorship"]["mode"] = "open"
        open_payload["content"]["contacts"] = [
            {"type": "Phone", "label": "Phone", "value": "425-766-3352"},
            {"type": "Website", "label": "Website", "value": "www.example.org"},
        ]
        open_prompt = compile_prompt(open_payload)["prompt"]
        self.assertIn("[Sponsorship]", open_prompt)
        self.assertIn("Call +1 (425) 766-3352", open_prompt)
        self.assertNotIn("Phone: 425-766-3352", open_prompt)
        self.assertIn("Website: www.example.org", open_prompt)
        self.assertIn("visually integrated call-for-sponsors section", open_prompt)
        self.assertIn("exactly 1 pure-white square QR slot is", open_prompt)
        self.assertNotIn("Sharma Family", open_prompt)

        images = FakeImages()
        with tempfile.TemporaryDirectory() as directory:
            result = generate_flyer(open_payload, SimpleNamespace(images=images), Path(directory))
        self.assertEqual(
            [Path(image.name).name for image in images.arguments["image"]],
            ["qr-slot-template.png", "orig-rhtcc-logo.jpg"],
        )
        self.assertNotIn("background", images.arguments)
        self.assertEqual(Path(images.arguments["mask"].name).name, "qr-slot-mask.png")
        encoded = result["imageDataUrl"].partition(",")[2]
        with Image.open(BytesIO(base64.b64decode(encoded))) as result:
            self.assertEqual(result.size, (1088, 1360))
            qr_box = _qr_template_regions(result.size, 1)[0]
            expected = create_qr_image(
                open_payload["content"]["sponsorship"]["qrUrl"],
                qr_box[2] - qr_box[0],
            )
            difference = ImageChops.difference(
                result.crop(qr_box).convert("RGB"),
                expected,
            )
            self.assertIsNone(difference.getbbox())

    def test_protected_template_places_attendee_and_vendor_codes(self):
        payload = valid_payload()
        payload["content"]["registration"] = {
            "enabled": True,
            "heading": "Attendee registration",
            "url": "https://redmondhindutempleandculturalcenter.org/register-attendee/",
            "details": "",
        }
        payload["content"]["vendorRegistration"] = {
            "enabled": True,
            "heading": "Vendor registration",
            "url": "https://redmondhindutempleandculturalcenter.org/register-vendor/",
            "details": "",
        }
        images = FakeImages()
        with tempfile.TemporaryDirectory() as directory:
            result = generate_flyer(payload, SimpleNamespace(images=images), Path(directory))
        self.assertNotIn("background", images.arguments)
        self.assertEqual(
            [Path(image.name).name for image in images.arguments["image"]],
            ["qr-slot-template.png", "orig-rhtcc-logo.jpg"],
        )
        self.assertEqual(Path(images.arguments["mask"].name).name, "qr-slot-mask.png")
        encoded = result["imageDataUrl"].partition(",")[2]
        with Image.open(BytesIO(base64.b64decode(encoded))) as generated:
            regions = _qr_template_regions(generated.size, 2)
            for (_, url), geometry in zip(
                [
                    ("attendee", payload["content"]["registration"]["url"]),
                    ("vendor", payload["content"]["vendorRegistration"]["url"]),
                ],
                regions,
                strict=True,
            ):
                expected = create_qr_image(url, geometry[2] - geometry[0])
                difference = ImageChops.difference(generated.crop(geometry).convert("RGB"), expected)
                self.assertIsNone(difference.getbbox())

    def test_qr_template_supports_up_to_four_categories(self):
        for category_count in range(1, 5):
            regions = _qr_template_regions((1088, 1360), category_count)
            self.assertEqual(len(regions), category_count)
            for left, top, right, bottom in regions:
                self.assertGreater(right - left, 0)
                self.assertEqual(right - left, bottom - top)
                self.assertGreater(left, 0)
                self.assertGreater(top, 0)
        with self.assertRaisesRegex(RuntimeError, "Between 1 and 4"):
            _qr_template_regions((1088, 1360), 5)

    def test_qr_template_exposes_only_protected_blank_slots(self):
        payload = valid_payload()
        payload["content"]["registration"]["enabled"] = True
        payload["content"]["registration"]["url"] = "https://example.org/attendee"
        payload["content"]["vendorRegistration"]["enabled"] = True
        payload["content"]["vendorRegistration"]["url"] = "https://example.org/vendor"
        request = validate_request(payload)
        template, mask = _build_qr_template(request)
        regions = _qr_template_regions((1088, 1360), 2)
        with Image.open(template) as template_image, Image.open(mask) as mask_image:
            for geometry in regions:
                self.assertIsNone(
                    ImageChops.difference(
                        template_image.crop(geometry).convert("RGB"),
                        Image.new("RGB", (geometry[2] - geometry[0], geometry[3] - geometry[1]), "white"),
                    ).getbbox()
                )
                self.assertEqual(mask_image.getchannel("A").crop(geometry).getextrema(), (255, 255))

    def test_detects_returned_white_slots_instead_of_reusing_template_coordinates(self):
        image = Image.new("RGB", (1088, 1360), "#0d654c")
        draw = ImageDraw.Draw(image)
        moved_regions = [(120, 1080, 265, 1225), (760, 1040, 900, 1180)]
        for region in moved_regions:
            draw.rectangle(
                (region[0], region[1], region[2] - 1, region[3] - 1),
                fill="white",
            )
        draw.rectangle((400, 900, 430, 930), fill="white")
        draw.rectangle((450, 1000, 700, 1120), fill="white")
        self.assertEqual(_detect_qr_slot_regions(image, 2), moved_regions)

    def test_normalizes_multiple_detected_slots_to_the_same_largest_size(self):
        regions = [(120, 1080, 265, 1225), (760, 1040, 900, 1180)]
        normalized = _normalize_qr_slot_regions((1088, 1360), regions)
        self.assertEqual(normalized, [(120, 1080, 265, 1225), (758, 1038, 903, 1183)])
        self.assertEqual(
            {(right - left, bottom - top) for left, top, right, bottom in normalized},
            {(145, 145)},
        )

    def test_native_composition_can_place_large_qr_slots_above_midpoint(self):
        image = Image.new("RGB", (2112, 2640), "#4a1020")
        draw = ImageDraw.Draw(image)
        regions = [(100, 1260, 460, 1620), (1650, 1280, 2010, 1640)]
        for left, top, right, bottom in regions:
            draw.rectangle((left, top, right - 1, bottom - 1), fill="white")
        with self.assertRaises(RuntimeError):
            _detect_qr_slot_regions(image, 2, scale=1.2)
        self.assertEqual(
            _detect_qr_slot_regions(image, 2, scale=1.2, allow_upper_slots=True),
            regions,
        )

    def test_detects_scaled_high_resolution_slots_across_white_thresholds(self):
        image = Image.new("RGB", (2112, 2640), "#4a1020")
        image.paste((250, 250, 250), (113, 1812, 304, 1987))
        image.paste("white", (120, 1812, 297, 1978))
        image.paste((250, 250, 250), (1124, 1811, 1306, 1983))
        self.assertEqual(
            _detect_qr_slot_regions(image, 2),
            [(120, 1812, 297, 1978), (1124, 1811, 1306, 1983)],
        )
        regions = _normalize_qr_slot_regions(image.size, _detect_qr_slot_regions(image, 2))
        detector = cv2.QRCodeDetector()
        for url, geometry in zip((
            "https://redmondhindutempleandculturalcenter.org/register-attendee/",
            "https://redmondhindutempleandculturalcenter.org/register-vendor/",
        ), regions):
            left, top, right, bottom = geometry
            image.paste(create_qr_image(url, right - left), (left, top))
            decoded, _, _ = detector.detectAndDecode(np.asarray(image.crop(geometry)))
            self.assertEqual(decoded, url)

    def test_does_not_count_one_slot_twice_across_white_thresholds(self):
        image = Image.new("RGB", (2112, 2640), "#4a1020")
        image.paste("white", (120, 1812, 297, 1978))
        with self.assertRaisesRegex(RuntimeError, "1 detectable white QR slots; 2"):
            _detect_qr_slot_regions(image, 2)

    def test_rejects_slots_below_the_pixel_floor(self):
        image = Image.new("RGB", (1088, 1360), "#4a1020")
        image.paste("white", (120, 1080, 215, 1175))
        with self.assertRaisesRegex(RuntimeError, "0 detectable white QR slots"):
            _detect_qr_slot_regions(image, 1)

    def test_full_slot_qr_keeps_only_its_required_quiet_zone(self):
        url = "https://redmondhindutempleandculturalcenter.org/register-attendee/"
        code = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=1, border=4)
        code.add_data(url)
        code.make(fit=True)
        modules = len(code.get_matrix())
        for size in (141, 330, 343, 365, 492):
            with self.subTest(size=size):
                image = create_qr_image(url, size, fill_slot=True)
                pixels = np.asarray(image)
                black_y, black_x = np.where(np.all(pixels == 0, axis=2))
                expected = size * 4 / modules
                self.assertAlmostEqual(int(black_x.min()), expected, delta=1)
                self.assertAlmostEqual(int(black_y.min()), expected, delta=1)
                self.assertAlmostEqual(size - 1 - int(black_x.max()), expected, delta=1)
                self.assertAlmostEqual(size - 1 - int(black_y.max()), expected, delta=1)
                self.assertTrue(set(np.unique(pixels)).issubset({0, 255}))
                decoded, _, _ = cv2.QRCodeDetector().detectAndDecode(pixels)
                self.assertEqual(decoded, url)

    def test_qr_fills_slot_without_padding_beyond_quiet_zone(self):
        url = "https://redmondhindutempleandculturalcenter.org/register-attendee/"
        size = 141
        image = create_qr_image(url, size)
        pixels = np.asarray(image)
        black_y, black_x = np.where(np.all(pixels == 0, axis=2))
        code = qrcode.QRCode(
            version=None,
            error_correction=qrcode.constants.ERROR_CORRECT_M,
            box_size=1,
            border=4,
        )
        code.add_data(url)
        code.make(fit=True)
        module_count = code.modules_count + code.border * 2
        maximum_quiet_zone = int(np.ceil((code.border + 1) * size / module_count))
        self.assertLessEqual(int(black_x.min()), maximum_quiet_zone)
        self.assertLessEqual(int(black_y.min()), maximum_quiet_zone)
        decoded, _, _ = cv2.QRCodeDetector().detectAndDecode(
            cv2.cvtColor(pixels, cv2.COLOR_RGB2BGR)
        )
        self.assertEqual(decoded, url)

    def test_vendor_qr_decodes_at_non_module_aligned_slot_size(self):
        url = "https://redmondhindutempleandculturalcenter.org/register-vendor/"
        image = create_qr_image(url, 186)
        self.assertEqual(image.size, (186, 186))
        decoded, _, _ = cv2.QRCodeDetector().detectAndDecode(np.asarray(image))
        self.assertEqual(decoded, url)

    def test_qr_rejects_sizes_too_small_for_its_modules(self):
        with self.assertRaisesRegex(ValidationError, "QR image size must be at least"):
            create_qr_image("https://example.org", 10)

    def test_logo_can_be_disabled_with_or_without_sponsorship(self):
        payload = valid_payload()
        payload["includeLogo"] = False
        images = FakeImages()
        with tempfile.TemporaryDirectory() as directory:
            generate_flyer(payload, SimpleNamespace(images=images), Path(directory))
        self.assertNotIn("image", images.arguments)
        self.assertNotIn("mask", images.arguments)

        payload["content"]["sponsorship"]["mode"] = "open"
        images = FakeImages()
        with tempfile.TemporaryDirectory() as directory:
            generate_flyer(payload, SimpleNamespace(images=images), Path(directory))
        self.assertEqual(
            [Path(image.name).name for image in images.arguments["image"]],
            ["qr-slot-template.png"],
        )
        self.assertEqual(Path(images.arguments["mask"].name).name, "qr-slot-mask.png")
        self.assertNotIn("background", images.arguments)

        named_payload = valid_payload()
        named_payload["content"]["sponsorship"]["mode"] = "named"
        named_prompt = compile_prompt(named_payload)["prompt"]
        self.assertIn("[Sponsors]", named_prompt)
        self.assertIn("\nBrought to you by\nSharma Family\n", named_prompt)
        self.assertIn("\nSharma Family\n", named_prompt)
        self.assertNotIn("[Sponsorship]", named_prompt)

    def test_large_output_is_generated_directly_at_selected_dimensions(self):
        payload = valid_payload()
        payload["outputSize"] = "large"
        images = FakeImages()
        with tempfile.TemporaryDirectory() as directory:
            result = generate_flyer(payload, SimpleNamespace(images=images), Path(directory))
        encoded = result["imageDataUrl"].partition(",")[2]
        with Image.open(BytesIO(base64.b64decode(encoded))) as image:
            self.assertEqual(image.size, (2112, 2640))
        self.assertEqual(images.arguments["size"], "2112x2640")


if __name__ == "__main__":
    unittest.main()
