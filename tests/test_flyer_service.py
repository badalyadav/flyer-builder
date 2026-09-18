import base64
import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace

from PIL import Image, ImageChops

from flyer_service import (
    MODEL,
    PALETTE_DIRECTIONS,
    QUALITY,
    TEMPLATE_BACKGROUNDS,
    ValidationError,
    _build_sponsorship_template,
    _sponsorship_geometry,
    compile_prompt,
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
        if "mask" in arguments:
            template = arguments["image"][0]
            mask = arguments["mask"]
            template.seek(0)
            mask.seek(0)
            with Image.open(template) as source:
                protected = source.convert("RGBA").copy()
            with Image.open(mask) as source_mask:
                alpha = source_mask.getchannel("A")
            template.seek(0)
            mask.seek(0)
            generated = Image.new("RGBA", protected.size, "#6f1d2c")
            image = Image.composite(protected, generated, alpha)
        else:
            dimensions = tuple(int(value) for value in arguments["size"].split("x"))
            image = Image.new("RGBA", dimensions, "#6f1d2c")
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
            "[Highlights]",
            "[Sponsors]",
            "[Contact]",
            "[Action]",
            "[Footer]",
        ):
            self.assertIn(heading, prompt)
        self.assertIn("Monday, September 14, 2026", prompt)
        self.assertIn("6:00 PM — Sri Ganesha Puja", prompt)
        self.assertNotIn("Day: Monday", prompt)
        self.assertNotIn("Phone (Phone)", prompt)
        self.assertNotIn("Category:", prompt)
        self.assertIn("exact artwork captions explicitly requested in the Subject", prompt)
        self.assertEqual(result, compile_prompt(valid_payload()))

    def test_validates_required_presets(self):
        request = validate_request(valid_payload())
        self.assertEqual(request.content["event"]["title"], "Ganesh Chaturthi")
        self.assertEqual(request.output_size, "standard")
        self.assertTrue(request.include_logo)
        self.assertEqual(len(request.content["schedule"]), 2)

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

        self.assertFalse(first["cached"])
        self.assertTrue(second["cached"])
        self.assertEqual(first["imageDataUrl"], second["imageDataUrl"])
        self.assertEqual(images.calls, 1)
        self.assertEqual(images.arguments["model"], MODEL)
        self.assertEqual(images.arguments["quality"], QUALITY)
        self.assertEqual(images.arguments["size"], "1088x1360")
        self.assertNotIn("input_fidelity", images.arguments)
        self.assertEqual([Path(image.name).name for image in images.arguments["image"]], ["orig-rhtcc-logo.jpg"])

        encoded = first["imageDataUrl"].partition(",")[2]
        with Image.open(BytesIO(base64.b64decode(encoded))) as result:
            self.assertEqual(result.size, (1088, 1360))

    def test_sponsorship_modes_control_copy_and_qr_input(self):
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
        self.assertIn("Do not draw, replace, duplicate, or write over the protected QR code", open_prompt)
        self.assertNotIn("Sharma Family", open_prompt)

        images = FakeImages()
        with tempfile.TemporaryDirectory() as directory:
            result = generate_flyer(open_payload, SimpleNamespace(images=images), Path(directory))
        self.assertEqual(
            [Path(image.name).name for image in images.arguments["image"]],
            ["sponsorship-template.png", "orig-rhtcc-logo.jpg"],
        )
        self.assertEqual(Path(images.arguments["mask"].name).name, "sponsorship-mask.png")
        encoded = result["imageDataUrl"].partition(",")[2]
        with Image.open(BytesIO(base64.b64decode(encoded))) as result:
            self.assertEqual(result.size, (1088, 1360))
            qr_box = _sponsorship_geometry(result.size)
            template = images.arguments["image"][0]
            template.seek(0)
            with Image.open(template) as expected:
                difference = ImageChops.difference(
                    result.crop(qr_box).convert("RGB"),
                    expected.crop(qr_box).convert("RGB"),
                )
            self.assertIsNone(difference.getbbox())

    def test_sponsorship_template_mask_protects_only_the_qr_island(self):
        payload = valid_payload()
        payload["content"]["sponsorship"]["mode"] = "open"
        request = validate_request(payload)
        template, mask = _build_sponsorship_template(request)
        with Image.open(template) as image, Image.open(mask) as mask_image:
            qr_box = _sponsorship_geometry(image.size)
            self.assertEqual(image.size, (1088, 1360))
            self.assertEqual(mask_image.size, image.size)
            self.assertEqual(mask_image.getpixel((20, image.height - 20))[3], 0)
            qr_center = ((qr_box[0] + qr_box[2]) // 2, (qr_box[1] + qr_box[3]) // 2)
            self.assertEqual(mask_image.getpixel(qr_center)[3], 255)
            self.assertNotEqual(image.getpixel(qr_center)[:3], (91, 21, 32))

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
        self.assertEqual([Path(image.name).name for image in images.arguments["image"]], ["sponsorship-template.png"])
        self.assertEqual(Path(images.arguments["mask"].name).name, "sponsorship-mask.png")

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
