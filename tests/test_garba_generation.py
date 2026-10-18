import base64
from io import BytesIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image, ImageChops

from flyer_catalog import CatalogError, load_flyer_catalog
from flyer_service import (
    PALETTE_DIRECTIONS, SPONSOR_ASSET_DIR, ValidationError,
    _build_qr_template, _qr_template_regions, _sponsor_artwork_region,
    compile_prompt, generate_flyer, validate_request,
)
from scripts.generate_garba_sponsor_batch import generate_fresh_variant
from scripts.generate_navratri_batch import build_payload
from test_flyer_service import FakeImages


class GarbaFreshGenerationTests(unittest.TestCase):
    def setUp(self):
        self.catalog = load_flyer_catalog()
        self.preset = next(p for p in self.catalog["presets"] if p["id"] == "raas-garba-dandiya-night")
        self.payload = build_payload(self.preset, self.catalog["organization"])

    def test_json_keeps_information_but_removes_repetition_and_restricts_samples(self):
        self.assertEqual(self.preset["schedule"], [])
        self.assertIn("music & community", self.preset["event"]["description"])
        self.assertTrue(all(activity["details"] for activity in self.preset["activities"]))
        self.assertEqual(self.preset["footer"], "")
        self.assertEqual(len(self.preset["activities"]), 5)
        prizes = next(row["details"] for row in self.preset["activities"] if row["title"] == "Games with prizes")
        for category in ("Best Dress", "Best Couple", "Best Kid", "Best Dance"):
            self.assertIn(category, prizes)
        self.assertIn("$5", self.preset["activities"][-1]["title"])
        samples = self.preset["generationSamples"]
        self.assertEqual(len(samples), 6)
        self.assertEqual({s["layout"] for s in samples}, {"balanced", "centered", "hero-top"})
        self.assertEqual(len({s["palette"] for s in samples}), 6)
        for sample in samples:
            self.assertIn(sample["palette"], PALETTE_DIRECTIONS)
            compile_prompt({**self.payload, **sample})

    def test_contacts_are_only_in_footnote_and_not_sponsor_section(self):
        prompt = compile_prompt(self.payload)["prompt"]
        visible = prompt.split("VISIBLE COPY:\n", 1)[1].split("\n\nSTYLE:", 1)[0]
        body, footnote = visible.split("[Event contact footnote]", 1)
        self.assertNotIn("[Contact]", visible)
        self.assertIn("Proudly Sponsored By", body)
        self.assertIn("Haven of Heat", body)
        self.assertLessEqual(len(visible.split()), 220)
        for contact in self.preset["contacts"]:
            self.assertNotIn(contact["value"], body)
            self.assertEqual(footnote.count(contact["value"]), 1)
        self.assertIn("below all sponsor and registration panels", prompt)
        self.assertIn("$12.75", body)
        self.assertIn("per person", body)
        self.assertIn("age 65+", body)

    def test_protected_asset_and_qrs_leave_space_for_footnote(self):
        request = validate_request(self.payload)
        template, mask = _build_qr_template(request)
        region = _sponsor_artwork_region(request)
        with Image.open(SPONSOR_ASSET_DIR / "haven-of-heat-card.png") as asset, Image.open(template) as image, Image.open(mask) as protected:
            self.assertIsNone(ImageChops.difference(image.crop(region).convert("RGB"), asset.convert("RGB")).getbbox())
            self.assertEqual(protected.getpixel(region[:2])[3], 255)
            self.assertEqual(protected.getpixel((100, 1300))[3], 255)
            self.assertEqual(protected.getpixel((100, 985))[3], 255)
        qr_regions = _qr_template_regions((1088, 1360), 2, reserve_footnote=True)
        self.assertTrue(all(box[3] < 1250 for box in qr_regions))
        self.assertLess(region[3], 1250)
        self.assertLess(qr_regions[0][2], region[0])
        self.assertGreater(qr_regions[1][0], region[2])

    def test_protected_panel_keeps_contacts_below_sponsor_and_handles_large_output(self):
        from flyer_service import _paint_information_panel
        request = validate_request(self.payload)
        image = Image.new("RGB", (1088, 1360), "red")
        with patch("PIL.ImageDraw.ImageDraw.text", autospec=True) as drawn:
            _paint_information_panel(image, request)
        for contact in self.preset["contacts"]:
            calls = [call for call in drawn.call_args_list if contact["value"] in call.args[2]]
            self.assertEqual(len(calls), 1)
            self.assertGreaterEqual(calls[0].args[1][1], 1250)
        for fee in self.preset["registrationFees"]:
            self.assertTrue(any(fee["price"] in call.args[2] for call in drawn.call_args_list))
        self.payload["outputSize"] = "large"
        template, _ = _build_qr_template(validate_request(self.payload))
        with Image.open(template) as large:
            self.assertEqual(large.size, (2112, 2640))

    def test_lower_panels_use_distinct_surfaces_and_fill_vendor_space_with_copy(self):
        from flyer_service import _paint_information_panel
        for sample in self.preset["generationSamples"]:
            request = validate_request({**self.payload, **sample})
            template, _ = _build_qr_template(request)
            with Image.open(template) as image:
                colors = {image.getpixel(point)[:3] for point in ((45, 1080), (740, 1060), (45, 1260))}
                self.assertEqual(len(colors), 3)
                self.assertEqual(image.getpixel((100, 985)), image.getpixel((100, 995)))
            with patch("PIL.ImageDraw.ImageDraw.multiline_text", autospec=True) as drawn:
                _paint_information_panel(Image.new("RGB", (1088, 1360)), request)
            self.assertEqual(len(drawn.call_args_list), 1)
            rendered = drawn.call_args.args[2]
            self.assertIn("\n", rendered)
            self.assertEqual(" ".join(rendered.split()), self.preset["vendorRegistration"]["details"])

    def test_exact_sponsor_asset_survives_fresh_generation_and_cache_bypass(self):
        images = FakeImages()
        client = type("Client", (), {"images": images})()
        with tempfile.TemporaryDirectory() as temporary:
            for _ in range(2):
                result = generate_flyer(self.payload, client, Path(temporary), force=True)
                self.assertFalse(result["cached"])
            self.assertEqual(images.calls, 2)
            request = validate_request(self.payload)
            with Image.open(BytesIO(base64.b64decode(result["imageDataUrl"].split(",", 1)[1]))) as final, Image.open(SPONSOR_ASSET_DIR / "haven-of-heat-card.png") as asset:
                self.assertIsNone(ImageChops.difference(final.crop(_sponsor_artwork_region(request)), asset.convert("RGB")).getbbox())
            self.assertEqual(len(images.arguments["image"]), 2)

    def test_asset_names_are_validated_and_assets_are_part_of_prompt_hash(self):
        for invalid in ("../other.png", "C:\\other.png", "missing.png"):
            with self.subTest(artwork=invalid):
                self.payload["content"]["sponsorship"]["artwork"] = invalid
                with self.assertRaises(ValidationError):
                    validate_request(self.payload)
        self.payload["content"]["sponsorship"]["artwork"] = "haven-of-heat-card.png"
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            path = directory / "haven-of-heat-card.png"
            path.write_bytes((SPONSOR_ASSET_DIR / path.name).read_bytes())
            with patch("flyer_service.SPONSOR_ASSET_DIR", directory):
                first = compile_prompt(self.payload)["promptHash"]
                with Image.open(path) as source:
                    changed = source.convert("RGB")
                changed.putpixel((0, 0), (8, 8, 8))
                changed.save(path)
                self.assertNotEqual(first, compile_prompt(self.payload)["promptHash"])

    def test_fresh_batch_requests_new_artwork_not_previous_flyers(self):
        image = Image.new("RGB", (1088, 1360), "red")
        stream = BytesIO()
        image.save(stream, format="PNG")
        fake = {
            "imageDataUrl": "data:image/png;base64," + base64.b64encode(stream.getvalue()).decode(),
            "promptHash": "test", "cached": False, "model": "test", "prompt": "test",
        }
        with tempfile.TemporaryDirectory() as temporary, patch("scripts.generate_garba_sponsor_batch.OpenAI"), patch("scripts.generate_garba_sponsor_batch.generate_flyer", return_value=fake) as generate:
            path, metadata = generate_fresh_variant(0, self.preset, self.catalog["organization"], Path(temporary))
            self.assertTrue(path.is_file())
            self.assertFalse(metadata["cached"])
            self.assertTrue(generate.call_args.kwargs["force"])
            payload = generate.call_args.args[0]
            self.assertEqual(payload["layout"], "balanced")
            self.assertTrue(payload["content"]["contactsInFootnote"])

    def test_catalog_rejects_incomplete_sample_configuration(self):
        invalid = {**self.preset, "generationSamples": [{"palette": "maroon-gold", "layout": "balanced"}]}
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            (directory / "garba.json").write_text(json.dumps(invalid), encoding="utf-8")
            with patch("flyer_catalog.PRESET_DIR", directory):
                with self.assertRaisesRegex(CatalogError, "generationSamples"):
                    load_flyer_catalog()


if __name__ == "__main__":
    unittest.main()
