import base64
import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace

from PIL import Image, ImageChops

from flyer_service import (
    MODEL,
    QUALITY,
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
                {"date": "", "startTime": "18:00", "endTime": "", "title": "Sri Ganesha Puja", "description": ""},
                {"date": "", "startTime": "19:30", "endTime": "", "title": "Aarti", "description": ""},
            ],
            "highlights": [{"label": "Admission", "value": "All are welcome"}],
            "sponsorship": {"mode": "named", "heading": "Brought to you by", "phone": "+1 (425) 766-3352", "qrUrl": "https://link.clover.com/urlshortener/wbsJ3y"},
            "sponsors": [{"name": "Sharma Family"}],
            "contacts": [{"type": "Website", "label": "Website", "value": "www.example.org"}],
            "callsToAction": [{"label": "Register", "value": "example.org/register", "note": "Registration required"}],
            "footer": "With blessings from the temple family",
        },
        "visualSubject": "Lord Ganesha surrounded by marigolds and glowing diyas",
        "flyerType": "event",
        "palette": "maroon-gold",
        "layout": "balanced",
        "outputSize": "standard",
        "logoSize": "small",
        "logoFidelity": "high",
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
        self.assertEqual(result, compile_prompt(valid_payload()))

    def test_validates_required_presets(self):
        request = validate_request(valid_payload())
        self.assertEqual(request.content["event"]["title"], "Ganesh Chaturthi")
        self.assertEqual(request.output_size, "standard")
        self.assertTrue(request.include_logo)
        self.assertEqual(request.logo_size, "small")
        self.assertEqual(request.logo_fidelity, "high")
        self.assertEqual(len(request.content["schedule"]), 2)

        invalid = valid_payload()
        invalid["content"]["organizers"] = []
        with self.assertRaisesRegex(ValidationError, "At least one organizer"):
            validate_request(invalid)

        invalid = valid_payload()
        invalid["logoSize"] = "enormous"
        with self.assertRaisesRegex(ValidationError, "logo size"):
            validate_request(invalid)

        invalid = valid_payload()
        invalid["logoFidelity"] = "maximum"
        with self.assertRaisesRegex(ValidationError, "logo fidelity"):
            validate_request(invalid)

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

        changed = valid_payload()
        changed["logoSize"] = "medium"
        compiled = compile_prompt(changed)
        self.assertIn("16% of the canvas", compiled["prompt"])
        self.assertNotEqual(original["promptHash"], compiled["promptHash"])

        changed = valid_payload()
        changed["logoFidelity"] = "low"
        compiled = compile_prompt(changed)
        self.assertIn("fine-detail simplification", compiled["prompt"])
        self.assertNotEqual(original["promptHash"], compiled["promptHash"])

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
        self.assertEqual([Path(image.name).name for image in images.arguments["image"]], ["logo.png"])

        encoded = first["imageDataUrl"].partition(",")[2]
        with Image.open(BytesIO(base64.b64decode(encoded))) as result:
            self.assertEqual(result.size, (1088, 1360))

    def test_sponsorship_modes_control_copy_and_qr_input(self):
        open_payload = valid_payload()
        open_payload["content"]["sponsorship"]["mode"] = "open"
        open_prompt = compile_prompt(open_payload)["prompt"]
        self.assertIn("[Sponsorship]", open_prompt)
        self.assertIn("Call +1 (425) 766-3352", open_prompt)
        self.assertIn("visually integrated call-for-sponsors section", open_prompt)
        self.assertIn("Do not draw, replace, duplicate, or write over the protected QR code", open_prompt)
        self.assertNotIn("Sharma Family", open_prompt)

        images = FakeImages()
        with tempfile.TemporaryDirectory() as directory:
            result = generate_flyer(open_payload, SimpleNamespace(images=images), Path(directory))
        self.assertEqual(
            [Path(image.name).name for image in images.arguments["image"]],
            ["sponsorship-template.png", "logo.png"],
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
