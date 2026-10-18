from io import BytesIO
import unittest
from unittest.mock import patch

import cv2
import numpy as np
from PIL import Image, ImageChops, ImageDraw

from flyer_catalog import load_flyer_catalog
from flyer_service import _qr_specs, compile_prompt, validate_request
from scripts.generate_garba_sponsor_batch import (
    BANNER_PATH,
    SPONSOR_BOX,
    FINAL_QR_REGIONS,
    VARIANTS,
    finish_flyer,
    make_sponsor_card,
    make_template,
)
from scripts.generate_navratri_batch import build_payload


class GarbaSponsorBatchTests(unittest.TestCase):
    def setUp(self):
        catalog = load_flyer_catalog()
        preset = next(preset for preset in catalog["presets"] if preset["id"] == "raas-garba-dandiya-night")
        self.payload = build_payload(preset, catalog["organization"])

    def test_preset_has_named_sponsor_and_six_unique_palettes(self):
        prompt = compile_prompt(self.payload)["prompt"]
        self.assertIn("Proudly Sponsored By", prompt)
        self.assertIn("Haven of Heat", prompt)
        self.assertNotIn("Platinum", prompt)
        self.assertEqual(len(VARIANTS), 6)
        self.assertEqual(len({palette for palette, _, _ in VARIANTS}), 6)

    def test_sponsor_mark_and_lettering_are_exact_supplied_artwork(self):
        card = make_sponsor_card()
        with Image.open(BANNER_PATH) as banner:
            expected_mark = banner.convert("RGB").crop((88, 140, 193, 242))
            expected_wordmark = banner.convert("RGB").crop((214, 174, 851, 243))
        for expected, maximum, y in (
            (expected_mark, (54, 54), 49),
            (expected_wordmark, (268, 38), 111),
        ):
            expected.thumbnail(maximum, Image.Resampling.LANCZOS)
            x = (card.width - expected.width) // 2
            self.assertIsNone(
                ImageChops.difference(
                    card.crop((x, y, x + expected.width, y + expected.height)), expected,
                ).getbbox()
            )
        with patch.object(ImageDraw.ImageDraw, "text", autospec=True) as drawn:
            make_sponsor_card()
        copy = "\n".join(call.args[2] for call in drawn.call_args_list)
        self.assertNotIn("Haven of Heat", copy)
        for contact in self.payload["content"]["contacts"]:
            self.assertNotIn(contact["value"], copy)

    def test_exact_card_and_both_registration_codes_survive(self):
        template, mask = make_template(self.payload)
        with Image.open(template) as image:
            self.assertEqual(image.size, (1088, 1360))
            self.assertIsNone(ImageChops.difference(image.crop(SPONSOR_BOX).convert("RGB"), make_sponsor_card()).getbbox())
        with Image.open(mask) as image:
            self.assertEqual(image.getpixel(SPONSOR_BOX[:2])[3], 255)
            self.assertEqual(image.getpixel((500, 500))[3], 0)
        request = validate_request(self.payload)
        finished = finish_flyer(template.getvalue(), self.payload)
        with Image.open(BytesIO(finished)) as image:
            self.assertIsNone(ImageChops.difference(image.crop(SPONSOR_BOX), make_sponsor_card()).getbbox())
            for (_, url), region in zip(_qr_specs(request), FINAL_QR_REGIONS, strict=True):
                decoded, _, _ = cv2.QRCodeDetector().detectAndDecode(np.asarray(image.crop(region)))
                self.assertEqual(decoded, url)
        self.assertEqual(self.payload["content"]["sponsorship"]["mode"], "named")

    def test_current_ticket_prices_are_rendered_and_fit_the_panel(self):
        expected = [
            {"name": "General entry (age 10+)", "price": "$15", "details": ""},
            {"name": "Group (5-10, age 10+)", "price": "$12.75", "details": "per person"},
            {"name": "Children under 10", "price": "Free", "details": ""},
            {"name": "Seniors (age 65+)", "price": "Free", "details": ""},
        ]
        self.assertEqual(self.payload["content"]["registrationFees"], expected)
        template, _ = make_template(self.payload)
        with patch.object(ImageDraw.ImageDraw, "text", autospec=True) as rendered:
            finish_flyer(template.getvalue(), self.payload)
        ticket_calls = [
            call for call in rendered.call_args_list
            if call.args[1][0] == 205
        ]
        self.assertEqual(
            [call.args[2] for call in ticket_calls],
            [value for fee in expected for value in (
                fee["name"], " ".join(part for part in (fee["price"], fee["details"]) if part)
            )],
        )
        for call in ticket_calls:
            x, y = call.args[1]
            font = call.kwargs["font"]
            self.assertLessEqual(x + font.getlength(call.args[2]), 369)
            self.assertLessEqual(y + 14, 1312)
        prompt = compile_prompt(self.payload)["prompt"]
        self.assertNotIn("Early Bird", prompt)
        self.assertNotIn("Onsite", prompt)
        self.assertIn("Group (5-10, age 10+) — $12.75 — per person", prompt)


if __name__ == "__main__":
    unittest.main()
