import unittest
from unittest.mock import patch

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageOps

from flyer_catalog import load_flyer_catalog
from flyer_service import create_qr_image
from scripts.update_garba_originals import (
    BANNER_PATH,
    BRAND_CROP,
    DESIGNS,
    EVENT_CONTACT_PANEL,
    HERO_CROP,
    HERO_PANEL,
    LOGO_PATH,
    OriginalDesign,
    SIMPLIFIED_BRAND_ORIGIN,
    SIMPLIFIED_BRAND_WIDTH,
    SIMPLIFIED_QR_REGIONS,
    SPONSOR_PANEL,
    WARM_THEMES,
    brand_lockup,
    render_simplified,
    sponsor_contact_panel,
    update_original,
    verify_qr_codes,
)


class GarbaOriginalLayoutTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        catalog = load_flyer_catalog()
        cls.preset = next(p for p in catalog["presets"] if p["id"] == "raas-garba-dandiya-night")

    def original_image(self, design: OriginalDesign) -> Image.Image:
        image = Image.new("RGB", (1088, 1360), "#6f1d2c")
        draw = ImageDraw.Draw(image)
        draw.rectangle((80, 160, 1008, 760), fill="#e7b750")
        for key, (left, top, right, _) in zip(
            ("registration", "vendorRegistration"), design.qr_regions, strict=True,
        ):
            image.paste(create_qr_image(self.preset[key]["url"], right - left), (left, top))
        return image

    def test_all_six_change_only_two_declared_panels(self):
        for design in DESIGNS:
            with self.subTest(design=design.filename):
                with self.original_image(design) as opened:
                    source = opened.convert("RGB")
                before = source.tobytes()
                updated = update_original(source, design, self.preset)
                self.assertEqual(updated.size, source.size)
                self.assertEqual(source.tobytes(), before)
                changed = np.any(np.asarray(updated) != np.asarray(source), axis=2)
                allowed = np.zeros(changed.shape, dtype=bool)
                for left, top, right, bottom in (design.fees, design.sponsor_contacts):
                    allowed[top:bottom, left:right] = True
                self.assertFalse(np.any(changed & ~allowed))
                for region in design.qr_regions:
                    self.assertEqual(updated.crop(region).tobytes(), source.crop(region).tobytes())
                verify_qr_codes(updated, design, self.preset)

    def test_brand_mark_and_lettering_come_from_original_banner(self):
        with Image.open(BANNER_PATH) as banner:
            original_brand = banner.convert("RGB").crop(BRAND_CROP)
        for design in DESIGNS:
            with self.subTest(design=design.filename):
                left, top, right, bottom = design.sponsor_contacts
                panel, region = sponsor_contact_panel((right - left, bottom - top), self.preset["contacts"])
                x1, y1, x2, y2 = region
                expected = ImageOps.contain(original_brand, (min(right - left - 28, 380), 103), Image.Resampling.LANCZOS)
                self.assertEqual(expected.size, (x2 - x1, y2 - y1))
                self.assertIsNone(ImageChops.difference(panel.crop(region), expected).getbbox())

    def test_every_layout_keeps_all_contacts_and_current_prices(self):
        for design in DESIGNS:
            with self.subTest(design=design.filename):
                with self.original_image(design) as source:
                    with patch.object(ImageDraw.ImageDraw, "text", autospec=True) as drawn:
                        update_original(source, design, self.preset)
                text = "\n".join(call.args[2] for call in drawn.call_args_list)
                self.assertIn("Proudly Sponsored By", text)
                self.assertNotIn("Haven of Heat", text)
                self.assertNotIn("Early Bird", text)
                self.assertNotIn("Onsite", text)
                for contact in self.preset["contacts"]:
                    self.assertIn(contact["value"], text)
                    if contact["label"].startswith("Acharya"):
                        self.assertIn(contact["label"], text)
                for fee in self.preset["registrationFees"]:
                    self.assertIn(fee["price"], text)
                    if fee["details"]:
                        self.assertIn(fee["details"], text)
                for label in ("age 10+", "5-10", "Children under 10", "age 65+"):
                    self.assertIn(label, text)
                for call in drawn.call_args_list:
                    if call.kwargs["fill"] == "#54120f":
                        self.assertGreaterEqual(call.kwargs["font"].size, 14)

    def test_six_simplified_versions_keep_the_same_stacked_artwork_and_exact_logos(self):
        self.assertEqual(len(WARM_THEMES), 6)
        self.assertEqual(len({theme[0] for theme in WARM_THEMES}), 6)
        with self.original_image(DESIGNS[0]) as source:
            before = source.tobytes()
            l, t, r, b = HERO_PANEL
            hero = ImageOps.fit(source.crop(HERO_CROP).convert("RGB"), (r - l, b - t), Image.Resampling.LANCZOS)
            brand = brand_lockup(SIMPLIFIED_BRAND_WIDTH)
            x, y = SIMPLIFIED_BRAND_ORIGIN
            with Image.open(LOGO_PATH) as opened_logo:
                organizer = ImageOps.contain(opened_logo.convert("RGB"), (88, 88), Image.Resampling.LANCZOS)
            qr_design = OriginalDesign("simplified", (0, 0, 0, 0), SPONSOR_PANEL, SIMPLIFIED_QR_REGIONS)
            for theme in WARM_THEMES:
                with self.subTest(theme=theme[0]):
                    image = render_simplified(source, self.preset, theme)
                    self.assertEqual(image.size, (1088, 1360))
                    self.assertEqual(source.tobytes(), before)
                    self.assertIsNone(ImageChops.difference(image.crop(HERO_PANEL), hero).getbbox())
                    self.assertIsNone(ImageChops.difference(image.crop((x, y, x + brand.width, y + brand.height)), brand).getbbox())
                    self.assertIsNone(ImageChops.difference(image.crop((52, 88, 52 + organizer.width, 88 + organizer.height)), organizer).getbbox())
                    verify_qr_codes(image, qr_design, self.preset)
        l, t, r, b = SPONSOR_PANEL
        self.assertGreaterEqual((r - l) * (b - t) / (1088 * 1360), 0.13)
        self.assertGreaterEqual(EVENT_CONTACT_PANEL[1] - SPONSOR_PANEL[3], 160)
        self.assertLessEqual(organizer.width / 1088, 0.09)

    def test_simplified_copy_is_concise_and_event_contacts_are_not_with_sponsor(self):
        with self.original_image(DESIGNS[0]) as source:
            with patch.object(ImageDraw.ImageDraw, "text", autospec=True) as drawn:
                render_simplified(source, self.preset, WARM_THEMES[0])
        all_text = "\n".join(call.args[2] for call in drawn.call_args_list)
        self.assertLessEqual(len(all_text.split()), 140)
        self.assertIn("$15", all_text)
        self.assertIn("Group 5-10 (10+) $12.75 per person", all_text)
        self.assertIn("Children under 10: Free", all_text)
        self.assertIn("Seniors 65+: Free", all_text)
        self.assertIn("Dandiya $5", all_text)
        self.assertNotIn("Early Bird", all_text)
        sponsor_text = "\n".join(
            call.args[2] for call in drawn.call_args_list
            if SPONSOR_PANEL[1] <= call.args[1][1] < SPONSOR_PANEL[3]
        )
        self.assertIn("(360) 233-2867", sponsor_text)
        self.assertIn("Proudly Sponsored By", sponsor_text)
        self.assertNotIn("Haven of Heat", all_text)
        for contact in self.preset["contacts"]:
            self.assertNotIn(contact["value"], sponsor_text)
            matches = [call for call in drawn.call_args_list if contact["value"] in call.args[2]]
            self.assertEqual(len(matches), 1)
            self.assertGreaterEqual(matches[0].args[1][1], EVENT_CONTACT_PANEL[1])
        for call in drawn.call_args_list:
            self.assertGreaterEqual(call.kwargs["font"].size, 16)


if __name__ == "__main__":
    unittest.main()
