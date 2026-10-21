import base64
from io import BytesIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFont, ImageOps

from app import app
from flyer_catalog import CatalogError, load_flyer_catalog
from flyer_service import (
    LOGO_PATH, OUTPUT_SIZES, SPONSOR_ASSET_DIR, ValidationError, _build_qr_template,
    _has_protected_information_panel, _organic_artwork_references, _qr_template_regions,
    _vendor_showcase_regions, compile_prompt, generate_flyer, validate_request,
    _original_artwork_region, _original_artwork_qr_regions, _original_artwork_slots,
    _composite_and_verify_qr_template,
)
from scripts.generate_navratri_batch import build_payload
from test_flyer_service import FakeImages


class DamagedVendorImages(FakeImages):
    def edit(self, **arguments):
        response = super().edit(**arguments)
        with Image.open(BytesIO(base64.b64decode(response.data[0].b64_json))) as opened:
            image = opened.convert("RGB")
        image.paste("red", (0, 0, image.width, round(image.height * 960 / 1360)))
        output = BytesIO()
        image.save(output, format="PNG")
        response.data[0].b64_json = base64.b64encode(output.getvalue()).decode("ascii")
        return response


class RecordingImages(FakeImages):
    def edit(self, **arguments):
        self.references = []
        for reference in arguments.get("image", []):
            reference.seek(0)
            self.references.append(reference.read())
            reference.seek(0)
        response = super().edit(**arguments)
        if "PREPARED BRAND ASSET LOCK" in arguments["prompt"]:
            template = arguments["image"][0]
            template.seek(0)
            with Image.open(template) as image:
                output = BytesIO()
                image.convert("RGB").save(output, format="PNG")
            response.data[0].b64_json = base64.b64encode(output.getvalue()).decode("ascii")
        self.generated_bytes = base64.b64decode(response.data[0].b64_json)
        return response


class GarbaRevisionTests(unittest.TestCase):
    def setUp(self):
        self.catalog = load_flyer_catalog()
        self.presets = {preset["id"]: preset for preset in self.catalog["presets"]}
        self.preset = self.presets["raas-garba-revised"]
        self.payload = build_payload(self.preset, self.catalog["organization"])
        self.payload["content"]["sponsorship"] = {
            **self.payload["content"]["sponsorship"], "preserveArtwork": False,
            "preserveBrandAssets": False,
        }
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.assets = Path(self.temporary.name)
        Image.new("RGBA", (90, 36), (10, 130, 220, 180)).save(self.assets / "vendor-logo.png")
        Image.new("RGB", (40, 90), "#f1a520").save(self.assets / "vendor-photo.jpg")
        self.asset_patch = patch("flyer_service.SPONSOR_ASSET_DIR", self.assets)

    def add_vendors(self):
        self.payload["content"]["organicComposition"] = False
        self.payload["content"]["vendors"] = [
            {"name": "Standard Business", "tier": "standard", "logo": "vendor-logo.png", "image": ""},
            {"name": "Platinum Business", "tier": "platinum", "logo": "vendor-logo.png", "image": "vendor-photo.jpg"},
        ]
        self.payload["content"]["sponsorship"] = {"mode": "none"}
        self.payload["content"]["sponsors"] = []
        return self.payload

    def test_revision_is_separate_and_preserves_recorded_facts(self):
        original = self.presets["raas-garba-dandiya-night"]
        self.assertNotEqual(self.preset["id"], original["id"])
        self.assertIn("Draft", self.preset["name"])
        self.assertIn("confirm", self.preset["description"])
        self.assertEqual(self.preset["event"]["subtitle"], "with DJ Bhatia & Special Laser Lights")
        for field in ("occurrence", "venue", "contacts"):
            self.assertEqual(self.preset[field], original[field])
        self.assertEqual(self.preset["sponsors"], [
            {"name": "Personal Touch"},
            {"name": "Haven of Heat", "logo": "prepared-haven-of-heat.png"},
        ])
        self.assertEqual(original["registrationFees"][0]["price"], "$15")
        self.assertEqual(self.preset["registrationFees"][0], {
            **original["registrationFees"][0], "price": "$14",
        })
        self.assertEqual(self.preset["registrationFees"][1:], original["registrationFees"][1:])
        self.assertTrue(self.preset["organicComposition"])
        self.assertEqual(self.preset["sponsorship"]["artwork"], "prepared-personal-touch.png")
        self.assertFalse(self.preset["sponsorship"]["preserveArtwork"])
        self.assertTrue(self.preset["sponsorship"]["preserveBrandAssets"])
        self.assertTrue(self.preset["sponsorship"]["useCompleteArtwork"])
        self.assertTrue(self.preset["sponsorship"]["equalSponsorProminence"])
        self.assertFalse(self.preset["sponsorship"]["surroundMainSponsors"])
        self.assertEqual(self.preset["sponsorship"]["mainSponsorLabel"], "")
        self.assertEqual(self.preset["sponsorship"]["heading"], "Sponsored By")
        self.assertEqual(
            [row["name"] for row in self.preset["vendors"]],
            ["Tandoori Bites", "Seattle Samosa", "Satguru Jewellers", "RestoPros",
             "Jewelry | Chaniya Choli", "RayArc Financial", "Sanatan LLC"],
        )
        self.assertTrue(all(row["tier"] == "standard" for row in self.preset["vendors"]))
        self.assertEqual(self.preset["schedule"], [])
        self.assertEqual(len(self.preset["activities"]), 5)
        self.assertIn("$5", self.preset["activities"][-1]["title"])
        self.assertLess(
            sum(len(row["details"]) for row in self.preset["activities"]),
            sum(len(row["details"]) for row in original["activities"]),
        )
        for sample in self.preset["generationSamples"]:
            prompt = compile_prompt({**self.payload, **sample})["prompt"]
            self.assertIn("five concise full-color activity icons", prompt)
            self.assertIn("ORGANIC COMPOSITION", prompt)
            visible = prompt.split("VISIBLE COPY:\n", 1)[1].split("\n\nSTYLE:", 1)[0]
            self.assertNotIn("[Platinum Vendors]", visible)
            self.assertNotIn("[Vendors]", visible)
            body, footnote = visible.split("[Event contact footnote]")
            for contact in self.preset["contacts"]:
                self.assertNotIn(contact["value"], body)
                self.assertEqual(footnote.count(contact["value"]), 1)
            self.assertNotIn("$15", visible)
            for price in ("$14", "$12.75", "$5", "under 10", "age 65+"):
                self.assertIn(price, visible)

    def test_prompt_and_payload_keep_tiers_and_image_identities(self):
        self.preset = {**self.preset, "vendors": self.add_vendors()["content"]["vendors"]}
        payload = build_payload(self.preset, self.catalog["organization"])
        payload["content"]["organicComposition"] = False
        payload["content"]["sponsorship"] = {"mode": "none"}
        payload["content"]["sponsors"] = []
        with self.asset_patch:
            request = validate_request(payload)
            self.assertEqual(request.content["vendors"], self.preset["vendors"])
            compiled = compile_prompt(payload)
            prompt = compiled["prompt"]
            self.assertLess(prompt.index("[Platinum Vendors]"), prompt.index("[Vendors]"))
            self.assertIn("Finish ALL main artwork", prompt)
            self.assertIn("exact original coordinates", prompt)
            for filename in ("vendor-logo.png", "vendor-photo.jpg"):
                with Image.open(self.assets / filename) as opened:
                    changed = opened.copy()
                changed.putpixel((0, 0), (0, 0, 0))
                changed.save(self.assets / filename)
                updated = compile_prompt(payload)
                self.assertNotEqual(compiled["promptHash"], updated["promptHash"])
                compiled = updated

    def test_vendor_validation_reports_bad_inputs(self):
        self.add_vendors()
        invalid_rows = [
            {"tier": "gold"}, {"name": ""}, {"logo": ""}, {"logo": "../other.png"},
            {"logo": "C:\\other.png"}, {"logo": "https://example.org/logo.png"},
            {"logo": "missing.png"}, {"image": "missing.jpg"}, {"logo": "broken.png"},
        ]
        (self.assets / "broken.png").write_text("not an image", encoding="utf-8")
        with self.asset_patch:
            for changes in invalid_rows:
                with self.subTest(changes=changes):
                    row = {**self.payload["content"]["vendors"][0], **changes}
                    with self.assertRaises(ValidationError):
                        validate_request({**self.payload, "content": {**self.payload["content"], "vendors": [row]}})
            for rows in ({}, ["invalid"], self.payload["content"]["vendors"] * 7):
                with self.subTest(rows=rows), self.assertRaises(ValidationError):
                    validate_request({**self.payload, "content": {**self.payload["content"], "vendors": rows}})
            del self.payload["content"]["vendors"][0]["tier"]
            self.assertEqual(validate_request(self.payload).content["vendors"][0]["tier"], "standard")

    def test_cards_are_masked_ordered_and_clear_of_qrs_at_both_sizes(self):
        self.add_vendors()
        with self.asset_patch:
            for size in OUTPUT_SIZES:
                self.payload["outputSize"] = size
                request = validate_request(self.payload)
                regions = _vendor_showcase_regions(request)
                self.assertEqual([row[0] for row in regions], ["Platinum Vendors", "Vendors"])
                first, second = [row[2] for row in regions]
                self.assertGreater(first[3] - first[1], second[3] - second[1])
                self.assertEqual(first[3], second[1])
                qrs = _qr_template_regions(OUTPUT_SIZES[size], 2, reserve_footnote=True)
                self.assertLess(second[3], min(box[1] for box in qrs))
                template, mask = _build_qr_template(request)
                with Image.open(template) as image, Image.open(mask) as protected:
                    self.assertEqual(image.size, OUTPUT_SIZES[size])
                    for _, _, bounds in regions:
                        self.assertEqual(protected.getchannel("A").crop(bounds).getextrema(), (255, 255))
                        self.assertGreater(len(image.crop(bounds).getcolors(100000)), 2)
                for platinum_count in range(13):
                    vendors = [
                        {"name": f"Business {index}", "tier": "platinum" if index < platinum_count else "standard",
                         "logo": "vendor-logo.png", "image": ""}
                        for index in range(12)
                    ]
                    request = validate_request({**self.payload, "content": {**self.payload["content"], "vendors": vendors}})
                    regions = _vendor_showcase_regions(request)
                    self.assertGreater(regions[0][2][1], OUTPUT_SIZES[size][1] * 0.25)
                    _build_qr_template(request)

    def test_final_output_restores_vendor_artwork_and_cache_with_and_without_qrs(self):
        self.add_vendors()
        with self.asset_patch:
            for has_qrs, size in ((True, "standard"), (False, "standard"), (True, "large"), (False, "large")):
                with self.subTest(has_qrs=has_qrs, size=size):
                    self.payload["outputSize"] = size
                    self.payload["includeLogo"] = False
                    self.payload["content"]["registration"]["enabled"] = has_qrs
                    self.payload["content"]["vendorRegistration"]["enabled"] = has_qrs
                    request = validate_request(self.payload)
                    template, _ = _build_qr_template(request)
                    images = DamagedVendorImages()
                    client = type("Client", (), {"images": images})()
                    result = generate_flyer(self.payload, client, self.assets / "cache")
                    self.assertFalse(result["cached"])
                    self.assertEqual(len(images.arguments["image"]), 1)
                    with Image.open(template) as expected, Image.open(BytesIO(base64.b64decode(result["imageDataUrl"].split(",", 1)[1]))) as final:
                        for _, _, bounds in _vendor_showcase_regions(request):
                            self.assertIsNone(ImageChops.difference(expected.crop(bounds).convert("RGB"), final.crop(bounds)).getbbox())
                    cached = generate_flyer(self.payload, client, self.assets / "cache")
                    self.assertTrue(cached["cached"])
                    self.assertEqual(cached["imageDataUrl"], result["imageDataUrl"])
                    self.assertEqual(images.calls, 1)

    def test_vendor_artwork_and_existing_sponsor_coexist(self):
        vendors = self.add_vendors()["content"]["vendors"]
        self.payload = build_payload(self.presets["raas-garba-dandiya-night"], self.catalog["organization"])
        self.payload["content"]["vendors"] = vendors
        from flyer_service import SPONSOR_ASSET_DIR, _sponsor_artwork_region
        (self.assets / "haven-of-heat-card.png").write_bytes((SPONSOR_ASSET_DIR / "haven-of-heat-card.png").read_bytes())
        with self.asset_patch:
            request = validate_request(self.payload)
            images = DamagedVendorImages()
            result = generate_flyer(self.payload, type("Client", (), {"images": images})(), self.assets / "cache")
            template, _ = _build_qr_template(request)
            bounds = [_sponsor_artwork_region(request), *[row[2] for row in _vendor_showcase_regions(request)]]
            with Image.open(template) as expected, Image.open(BytesIO(base64.b64decode(result["imageDataUrl"].split(",", 1)[1]))) as final:
                for region in bounds:
                    self.assertIsNone(ImageChops.difference(expected.crop(region).convert("RGB"), final.crop(region)).getbbox())

    def test_catalog_and_prompt_routes_expose_the_new_draft(self):
        client = app.test_client()
        catalog = client.get("/api/flyer-catalog").json
        self.assertIn(self.preset["id"], [preset["id"] for preset in catalog["presets"]])
        self.assertIn(b"Vendor showcase", client.get("/").data)
        self.add_vendors()
        with self.asset_patch:
            response = client.post("/api/build-prompt", json=self.payload)
        self.assertEqual(response.status_code, 200)
        self.assertIn("[Platinum Vendors]", response.json["prompt"])

    def test_organic_prompt_uses_actual_references_without_protected_panel_directions(self):
        request = validate_request(self.payload)
        self.assertFalse(_has_protected_information_panel(request))
        self.assertEqual(_vendor_showcase_regions(request), [])
        prompt = compile_prompt(self.payload)["prompt"]
        for forbidden in ("already typeset and protected", "protected, finished sponsor card", "from y=980/1360", "Finish ALL main artwork"):
            self.assertNotIn(forbidden, prompt)
        references = _organic_artwork_references(request)
        self.assertEqual(len(references), 9)
        self.assertEqual([filename for _, filename in references], [
            "prepared-personal-touch.png", "prepared-haven-of-heat.png",
            "prepared-tandoori-bites.png", "prepared-seattle-samosa.png",
            "prepared-satguru-jewellers.png", "prepared-restopros.png",
            "prepared-jewelry-chaniya-choli.png", "prepared-rayarc-financial.png", "prepared-sanatan-llc.png",
        ])
        for index, (description, filename) in enumerate(references, 3):
            self.assertIn(f"Reference image {index}: {description} ({filename})", prompt)
            self.assertTrue((SPONSOR_ASSET_DIR / filename).is_file())
        self.assertIn("MODERATE visual density", prompt)
        self.assertIn("no flowers, rules or ornaments", prompt)
        for invalid in ("true", 1, {}):
            with self.subTest(value=invalid), self.assertRaises(ValidationError):
                validate_request({**self.payload, "content": {**self.payload["content"], "organicComposition": invalid}})

    def test_organic_generation_only_changes_qr_pixels_and_sends_original_logos(self):
        for size in OUTPUT_SIZES:
            for has_qrs in (True, False):
                with self.subTest(size=size, has_qrs=has_qrs):
                    self.payload["outputSize"] = size
                    self.payload["content"]["registration"]["enabled"] = has_qrs
                    self.payload["content"]["vendorRegistration"]["enabled"] = has_qrs
                    images = RecordingImages()
                    with patch("flyer_service._paint_information_panel") as tickets, patch(
                        "flyer_service._paint_vendor_showcase"
                    ) as vendors, patch("flyer_service._paste_sponsor_artwork") as sponsor:
                        result = generate_flyer(
                            self.payload, type("Client", (), {"images": images})(), self.assets / "organic-cache",
                        )
                    tickets.assert_not_called()
                    vendors.assert_not_called()
                    sponsor.assert_not_called()
                    expected = [LOGO_PATH.read_bytes()] + [
                        (SPONSOR_ASSET_DIR / filename).read_bytes()
                        for _, filename in _organic_artwork_references(validate_request(self.payload))
                    ]
                    self.assertEqual(images.references[int(has_qrs):], expected)
                    final_bytes = base64.b64decode(result["imageDataUrl"].split(",", 1)[1])
                    if has_qrs:
                        with Image.open(BytesIO(images.generated_bytes)) as generated, Image.open(BytesIO(final_bytes)) as final:
                            difference = ImageChops.difference(generated.convert("RGB"), final.convert("RGB"))
                            draw = ImageDraw.Draw(difference)
                            for left, top, right, bottom in _qr_template_regions(
                                final.size, 2, reserve_footnote=True, scale=self.payload["content"]["qrCodeScale"],
                                reserve_sponsors=True,
                            ):
                                draw.rectangle((left, top, right - 1, bottom - 1), fill="black")
                            self.assertIsNone(difference.getbbox())
                    else:
                        self.assertNotIn("mask", images.arguments)
                        self.assertEqual(final_bytes, images.generated_bytes)

    def test_organic_template_masks_only_qr_slots_even_with_more_vendors(self):
        self.payload["content"]["vendors"] = [
            {**self.preset["vendors"][index % 3], "name": f"Test Vendor {index + 1}"}
            for index in range(12)
        ]
        request = validate_request(self.payload)
        template, mask = _build_qr_template(request)
        with Image.open(template) as image, Image.open(mask) as protected:
            expected = Image.new("L", image.size, 0)
            draw = ImageDraw.Draw(expected)
            for left, top, right, bottom in _qr_template_regions(
                image.size, 2, reserve_footnote=True, scale=request.content["qrCodeScale"],
                reserve_sponsors=True,
            ):
                draw.rectangle((left, top, right - 1, bottom - 1), fill=255)
            self.assertIsNone(ImageChops.difference(expected, protected.getchannel("A")).getbbox())
        self.assertEqual(len(_organic_artwork_references(request)), 14)
        self.assertIn("Test Vendor 12", compile_prompt(self.payload)["prompt"])

    def test_prepared_brand_lock_preserves_artwork_and_qr_size_without_patching_text(self):
        from flyer_service import _fitted_organic_brands, _qr_guide_regions, _native_brand_bounds
        self.payload["content"]["sponsorship"]["preserveBrandAssets"] = True
        request = validate_request(self.payload)
        placements = _fitted_organic_brands(request)
        self.assertEqual(len(placements), 9)
        self.assertEqual([row[0] for row in placements[:2]], [
            "prepared-personal-touch.png", "prepared-haven-of-heat.png",
        ])
        images = RecordingImages()
        result = generate_flyer(
            self.payload, type("Client", (), {"images": images})(), self.assets / "locked-cache",
        )
        prompt = result["prompt"]
        self.assertIn("PREPARED BRAND ASSET LOCK", prompt)
        self.assertIn("ALL event text, typography", prompt)
        self.assertIn("two blank white QR squares", prompt)
        self.assertNotIn("Personal Touch", prompt)
        self.assertNotIn("Haven of Heat", prompt)
        self.assertEqual(len(images.references), 2)
        with Image.open(BytesIO(images.generated_bytes)) as generated, Image.open(
            BytesIO(base64.b64decode(result["imageDataUrl"].split(",", 1)[1]))
        ) as final:
            placements = _fitted_organic_brands(request, vertical_bounds=_native_brand_bounds(generated, request))
            difference = ImageChops.difference(generated.convert("RGB"), final.convert("RGB"))
            draw = ImageDraw.Draw(difference)
            for _, asset, (left, top) in placements:
                opaque = np.asarray(asset.getchannel("A")) == 255
                actual = np.asarray(final.crop((left, top, left + asset.width, top + asset.height)).convert("RGB"))
                self.assertTrue(np.array_equal(actual[opaque], np.asarray(asset.convert("RGB"))[opaque]))
                draw.rectangle((left, top, left + asset.width - 1, top + asset.height - 1), fill="black")
            for left, top, right, bottom in _qr_guide_regions(request):
                self.assertGreaterEqual(right - left, 330)
                self.assertEqual(bottom - top, right - left)
                draw.rectangle((left, top, right - 1, bottom - 1), fill="black")
            self.assertIsNone(difference.getbbox())

    def test_prepared_layout_guide_has_readable_ink_on_light_paper(self):
        self.payload["content"]["sponsorship"]["preserveBrandAssets"] = True
        request = validate_request(self.payload)
        template, _ = _build_qr_template(request)
        with Image.open(template) as guide:
            self.assertEqual(guide.getpixel((5, 5))[:3], (255, 246, 228))
            subtitle = np.asarray(guide.crop((300, 365, 1800, 435)).convert("RGB"))
            self.assertTrue(np.any(np.all(subtitle < 150, axis=2)))
            self.assertGreater(float(np.mean(subtitle)), 200)

    def test_prepared_logos_fit_between_native_heading_and_contacts(self):
        from flyer_service import _fitted_organic_brands, _native_brand_bounds
        self.payload["content"]["sponsorship"]["preserveBrandAssets"] = True
        request = validate_request(self.payload)
        for heading_y, contact_y in ((1900, 2440), (1970, 2390)):
            with self.subTest(heading_y=heading_y, contact_y=contact_y):
                image = Image.new("RGB", (2112, 2640), "#fff6e4")
                draw = ImageDraw.Draw(image)
                draw.text((850, heading_y), "Sponsored By", fill="#501725", font=ImageFont.load_default(size=50))
                draw.text((700, contact_y), "Phone: 425-766-3352", fill="#501725", font=ImageFont.load_default(size=36))
                top, bottom = _native_brand_bounds(image, request)
                self.assertGreater(top, heading_y + 40)
                self.assertLess(bottom, contact_y)
                placements = _fitted_organic_brands(request, vertical_bounds=(top, bottom))
                self.assertEqual(len(placements), 9)
                for _, asset, (_, y) in placements:
                    self.assertGreaterEqual(y, top)
                    self.assertLessEqual(y + asset.height, bottom)
                self.assertLess(placements[0][2][0], placements[1][2][0])
                self.assertGreater(placements[0][1].height, placements[2][1].height)
        with self.assertRaisesRegex(RuntimeError, "could not be identified safely"):
            _native_brand_bounds(Image.new("RGB", (2112, 2640), "#fff6e4"), request)

    def test_prepared_supporting_lettering_cannot_be_hidden_by_dark_background(self):
        from flyer_service import _fitted_organic_brands, _native_brand_bounds
        self.payload["content"]["sponsorship"]["preserveBrandAssets"] = True
        request = validate_request(self.payload)
        template, _ = _build_qr_template(request)
        with Image.open(template) as source:
            image = source.convert("RGB")
        placements = _fitted_organic_brands(request, vertical_bounds=_native_brand_bounds(image, request))
        _, asset, (x, y) = next(row for row in placements if row[0] == "prepared-restopros.png")
        ImageDraw.Draw(image).rectangle((x, y, x + asset.width - 1, y + asset.height - 1), fill="#10383a")
        output = BytesIO()
        image.save(output, format="PNG")
        with self.assertRaisesRegex(RuntimeError, "needs a clearer light ground"):
            _composite_and_verify_qr_template(output.getvalue(), request)

    def test_prepared_brand_lock_rejects_incompatible_modes(self):
        self.payload["content"]["sponsorship"]["preserveBrandAssets"] = True
        for field, value in (("equalSponsorProminence", False), ("surroundMainSponsors", True)):
            payload = {
                **self.payload,
                "content": {**self.payload["content"], "sponsorship": {
                    **self.payload["content"]["sponsorship"], field: value,
                }},
            }
            with self.subTest(field=field), self.assertRaises(ValidationError):
                validate_request(payload)

    def test_prepared_qr_fills_configured_size_within_clear_native_gutter(self):
        from flyer_service import _prepared_qr_regions
        self.payload["content"]["sponsorship"]["preserveBrandAssets"] = True
        request = validate_request(self.payload)
        image = Image.new("RGB", (2112, 2640), "#4a1020")
        regions = [(120, 1500, 436, 1816), (1650, 1500, 1966, 1816)]
        draw = ImageDraw.Draw(image)
        for left, top, right, bottom in regions:
            draw.rectangle((left, top, right - 1, bottom - 1), fill="white")
        fitted = _prepared_qr_regions(image, request)
        self.assertEqual(fitted, [(113, 1493, 443, 1823), (1643, 1493, 1973, 1823)])
        draw.rectangle((113, 1600, 115, 1630), fill="white")
        with self.assertRaisesRegex(RuntimeError, "overlap nearby artwork or text"):
            _prepared_qr_regions(image, request)

    def test_prepared_qr_rejects_substantially_undersized_native_openings(self):
        from flyer_service import _prepared_qr_regions
        self.payload["content"]["sponsorship"]["preserveBrandAssets"] = True
        request = validate_request(self.payload)
        image = Image.new("RGB", (2112, 2640), "#4a1020")
        draw = ImageDraw.Draw(image)
        for left in (120, 1650):
            draw.rectangle((left, 1500, left + 274, 1774), fill="white")
        with self.assertRaisesRegex(RuntimeError, "too small for the configured code"):
            _prepared_qr_regions(image, request)

    def test_prepared_brand_lock_also_composites_logos_without_qr_codes(self):
        from flyer_service import _fitted_organic_brands, _native_brand_bounds
        self.payload["content"]["sponsorship"]["preserveBrandAssets"] = True
        self.payload["content"]["registration"]["enabled"] = False
        self.payload["content"]["vendorRegistration"]["enabled"] = False
        images = RecordingImages()
        result = generate_flyer(
            self.payload, type("Client", (), {"images": images})(), self.assets / "locked-no-qrs",
        )
        request = validate_request(self.payload)
        with Image.open(BytesIO(base64.b64decode(result["imageDataUrl"].split(",", 1)[1]))) as final, Image.open(
            BytesIO(images.generated_bytes)
        ) as generated:
            bounds = _native_brand_bounds(generated, request)
            for _, asset, (left, top) in _fitted_organic_brands(request, vertical_bounds=bounds):
                opaque = np.asarray(asset.getchannel("A")) == 255
                actual = np.asarray(final.crop((left, top, left + asset.width, top + asset.height)).convert("RGB"))
                self.assertTrue(np.array_equal(actual[opaque], np.asarray(asset.convert("RGB"))[opaque]))

    def test_shared_heading_main_sponsor_enclosures_and_high_resolution(self):
        request = validate_request(self.payload)
        self.assertEqual(request.output_size, "large")
        self.assertEqual(OUTPUT_SIZES[request.output_size], (2112, 2640))
        self.assertTrue(request.content["registration"]["enclosed"])
        self.assertTrue(request.content["vendorRegistration"]["enclosed"])
        prompt = compile_prompt(self.payload)["prompt"]
        visible = prompt.split("VISIBLE COPY:\n", 1)[1].split("\n\nSTYLE:", 1)[0]
        self.assertEqual(visible.count("Sponsored By"), 1)
        self.assertNotIn("Proudly", prompt)
        self.assertNotIn("Platinum", visible)
        self.assertNotIn("Platinum", self.preset["visualSubject"])
        self.assertNotIn("[Vendors]", visible)
        names = ["Personal Touch", "Haven of Heat", "Tandoori Bites", "Seattle Samosa", "Satguru Jewellers", "RestoPros",
                 "Jewelry | Chaniya Choli", "RayArc Financial", "Sanatan LLC"]
        self.assertEqual([visible.count(name) for name in names], [1] * len(names))
        self.assertEqual([visible.index(name) for name in names], sorted(visible.index(name) for name in names))
        self.assertIn("Personal Touch, Haven of Heat are co-main sponsors", prompt)
        self.assertIn("Place the main pair/group at the TOP CENTER", prompt)
        self.assertEqual(len(self.preset["vendors"]), 7)
        self.assertIn("NO ornamental frames", prompt)
        self.assertIn("clearer near-white background", prompt)
        self.assertIn("subtle shadows or matching backing", prompt)
        self.assertIn("NO straight horizontal seam", prompt)
        self.assertIn("not individual drop-shadow tiles", prompt)
        self.assertIn("330x330 pixels", prompt)
        self.assertIn("INTERIOR alone must measure at least 330 pixels", prompt)
        self.assertIn("uniform RGB 255,255,255", prompt)
        self.assertIn("[(116, 1505, 446, 1835), (1666, 1505, 1996, 1835)]", prompt)
        self.assertIn("roughly 6.4-8% of the canvas", prompt)
        self.assertIn("each approximately 25% larger", prompt)
        self.assertIn("CENTERED PAIR above the supporting brands", prompt)
        self.assertIn("model art-direct the actual supporting-logo", prompt)
        self.assertIn("final native typography in the initial full-canvas", prompt)
        self.assertIn("Never show a correction patch", prompt)
        self.assertIn("with DJ Bhatia & Special Laser Lights", visible)
        self.assertNotIn("Bhatiya", visible)
        self.assertNotIn("CENTERED PAIR in the MIDDLE of the recognition area", prompt)
        self.assertIn("comparable visual area and equal prominence", prompt)
        self.assertNotIn("at the left or centered above", prompt)
        self.assertIn("COMPLETE approved images", prompt)
        self.assertIn("original background color unchanged", prompt)
        self.assertNotIn("use its logo/name, not its frame", prompt)
        self.assertIn("MODERATE visual density", prompt)
        self.assertIn("do not add a sponsor-tier label", prompt)
        self.assertIn("ONE shared 'Sponsored By' heading", prompt)
        self.assertEqual(prompt.count("its own distinct enclosing box"), 2)
        self.assertIn("Everyone is warmly welcome!", visible)
        self.assertIn("festive Diwali market", visible)
        self.assertIn("warm invitations", prompt)
        separate = {
            **self.payload,
            "content": {**self.payload["content"], "sponsorship": {
                **self.payload["content"]["sponsorship"], "includeVendors": False, "equalSponsorProminence": False,
                "surroundMainSponsors": False,
            }},
        }
        self.assertIn("[Vendors]", compile_prompt(separate)["prompt"])

    def test_larger_qr_scale_is_carried_by_payload_and_actual_template(self):
        request = validate_request(self.payload)
        self.assertEqual(request.content["qrCodeScale"], 1.2)
        self.assertEqual(request.content["organizerLogoScale"], .8)
        for size in OUTPUT_SIZES.values():
            standard = _qr_template_regions(size, 2, reserve_footnote=True)
            enlarged = _qr_template_regions(size, 2, reserve_footnote=True, scale=1.2)
            expected = round((standard[0][2] - standard[0][0]) * 1.2)
            for left, top, right, bottom in enlarged:
                self.assertEqual(right - left, expected)
                self.assertEqual(bottom - top, expected)
                self.assertGreater(top, 0)
        self.assertNotEqual(
            compile_prompt(self.payload)["promptHash"],
            compile_prompt({**self.payload, "content": {**self.payload["content"], "qrCodeScale": 1}})["promptHash"],
        )

    def test_scale_validation_rejects_invalid_values_without_affecting_old_presets(self):
        for field, invalid in (
            ("qrCodeScale", [True, "1.2", .9, 1.41, float("nan"), float("inf")]),
            ("organizerLogoScale", [True, "0.8", .49, 1.51, float("nan")]),
        ):
            for value in invalid:
                with self.subTest(field=field, value=value), self.assertRaises(ValidationError):
                    validate_request({**self.payload, "content": {**self.payload["content"], field: value}})
        original = build_payload(self.presets["raas-garba-dandiya-night"], self.catalog["organization"])
        request = validate_request(original)
        self.assertEqual(request.content["qrCodeScale"], 1)
        self.assertEqual(request.content["organizerLogoScale"], 1)

    def test_scaled_request_rejects_a_model_returning_smaller_qr_slots(self):
        original_size = validate_request({
            **self.payload, "content": {**self.payload["content"], "qrCodeScale": 1},
        })
        template, _ = _build_qr_template(original_size)
        with self.assertRaisesRegex(RuntimeError, "smaller than the configured 330-pixel"):
            _composite_and_verify_qr_template(template.getvalue(), validate_request(self.payload))

    def test_larger_codes_cannot_overwrite_the_legacy_fixed_ticket_columns(self):
        content = {
            **self.payload["content"], "organicComposition": False,
            "sponsors": [{"name": "Personal Touch"}],
            "sponsorship": {
                **self.payload["content"]["sponsorship"], "useCompleteArtwork": False,
                "includeVendors": False, "equalSponsorProminence": False, "surroundMainSponsors": False,
            },
        }
        with self.assertRaisesRegex(ValidationError, "without overlapping ticket text"):
            validate_request({**self.payload, "content": content})
        self.assertEqual(
            validate_request({**self.payload, "content": {**content, "qrCodeScale": 1}}).content["qrCodeScale"], 1,
        )
    def test_co_main_sponsors_validate_artwork_and_preserve_single_sponsor_default(self):
        original = build_payload(self.presets["raas-garba-dandiya-night"], self.catalog["organization"])
        self.assertFalse(validate_request(original).content["sponsorship"]["equalSponsorProminence"])
        for value in ("true", 1, {}):
            with self.subTest(value=value), self.assertRaises(ValidationError):
                validate_request({**self.payload, "content": {**self.payload["content"], "sponsorship": {
                    **self.payload["content"]["sponsorship"], "equalSponsorProminence": value,
                }}})
        for sponsors in (
            [{"name": "Haven of Heat"}],
            [{"name": "Haven of Heat"}, {"name": "Personal Touch"}],
            [{"name": "Haven of Heat"}, {"name": "Personal Touch", "logo": "../other.png"}],
            [{"name": "Haven of Heat"}, {"name": "Personal Touch", "logo": "missing.png"}],
            [{"name": "", "logo": "prepared-personal-touch.png"}],
        ):
            with self.subTest(sponsors=sponsors), self.assertRaises(ValidationError):
                validate_request({**self.payload, "content": {**self.payload["content"], "sponsors": sponsors}})
        for changes in ({"includeVendors": False}, {"mode": "open"}, {"preserveArtwork": True}):
            with self.subTest(changes=changes), self.assertRaises(ValidationError):
                validate_request({**self.payload, "content": {**self.payload["content"], "sponsorship": {
                    **self.payload["content"]["sponsorship"], **changes,
                }}})
        single = {
            **self.payload, "visualSubject": "An inviting festive Garba celebration.",
            "content": {**self.payload["content"], "sponsors": [{"name": "Haven of Heat"}],
                        "sponsorship": {**self.payload["content"]["sponsorship"], "equalSponsorProminence": False,
                                        "surroundMainSponsors": False}},
        }
        prompt = compile_prompt(single)["prompt"]
        self.assertIn("Haven of Heat is the main sponsor", prompt)
        self.assertIn("25% more visual area", prompt)
        self.assertNotIn("co-main sponsors", prompt)
        self.assertEqual(_organic_artwork_references(validate_request(single))[0][0], "Sponsor brand: Haven of Heat")

    def test_invalid_shared_heading_and_enclosure_settings_are_rejected(self):
        for field, value in (
            ("organicComposition", False), ("sponsors", []), ("sponsorship", {"mode": "none", "includeVendors": True}),
            ("registration", {"enabled": False, "enclosed": "yes"}),
            ("vendorRegistration", {"enabled": False, "enclosed": 1}),
        ):
            with self.subTest(field=field), self.assertRaises(ValidationError):
                validate_request({**self.payload, "content": {**self.payload["content"], field: value}})

    def test_surrounding_logos_are_opt_in_and_require_co_main_sponsors(self):
        original = build_payload(self.presets["raas-garba-dandiya-night"], self.catalog["organization"])
        self.assertFalse(validate_request(original).content["sponsorship"]["surroundMainSponsors"])
        for changes in (
            {"surroundMainSponsors": "true"}, {"surroundMainSponsors": 1},
            {"surroundMainSponsors": {}},
            {"surroundMainSponsors": True, "equalSponsorProminence": False},
        ):
            with self.subTest(changes=changes), self.assertRaises(ValidationError):
                validate_request({**self.payload, "content": {**self.payload["content"], "sponsorship": {
                    **self.payload["content"]["sponsorship"], **changes,
                }}})
        below = {**self.payload, "visualSubject": "Festive Garba celebration.",
                 "content": {**self.payload["content"], "sponsorship": {
                     **self.payload["content"]["sponsorship"], "surroundMainSponsors": False,
                 }}}
        self.assertIn("CENTERED PAIR above the supporting brands", compile_prompt(below)["prompt"])

    def test_main_sponsor_label_validation_and_legacy_default(self):
        labeled = {
            **self.payload,
            "content": {**self.payload["content"], "sponsorship": {
                **self.payload["content"]["sponsorship"], "mainSponsorLabel": "Platinum Sponsor",
            }},
        }
        labeled_prompt = compile_prompt(labeled)["prompt"]
        self.assertIn("label 'Platinum Sponsor' directly with Personal Touch's logo ONLY", labeled_prompt)
        original = build_payload(self.presets["raas-garba-dandiya-night"], self.catalog["organization"])
        self.assertEqual(validate_request(original).content["sponsorship"]["mainSponsorLabel"], "")
        self.assertNotIn("Platinum Sponsor", compile_prompt(original)["prompt"])
        for value in (True, {}, "x" * 81):
            with self.subTest(value=value), self.assertRaises(ValidationError):
                validate_request({
                    **self.payload,
                    "content": {**self.payload["content"], "sponsorship": {
                        **self.payload["content"]["sponsorship"], "mainSponsorLabel": value,
                    }},
                })
        for changes in ({"organicComposition": False}, {"sponsors": []}):
            with self.subTest(changes=changes), self.assertRaisesRegex(ValidationError, "main sponsor"):
                validate_request({
                    **self.payload,
                    "content": {**self.payload["content"], "sponsors": [{"name": "Haven of Heat"}], **changes, "sponsorship": {
                        **self.payload["content"]["sponsorship"], "includeVendors": False,
                        "mainSponsorLabel": "Platinum Sponsor",
                    }},
                })

    def test_complete_artwork_validation_and_legacy_default(self):
        original = build_payload(self.presets["raas-garba-dandiya-night"], self.catalog["organization"])
        self.assertFalse(validate_request(original).content["sponsorship"]["useCompleteArtwork"])
        for value in ("true", 1, {}):
            with self.subTest(value=value), self.assertRaises(ValidationError):
                validate_request({**self.payload, "content": {**self.payload["content"], "sponsorship": {
                    **self.payload["content"]["sponsorship"], "useCompleteArtwork": value,
                }}})
        for changes in ({"organicComposition": False}, {"sponsorship": {
            **self.payload["content"]["sponsorship"], "artwork": "",
        }}):
            with self.subTest(changes=changes), self.assertRaises(ValidationError):
                validate_request({**self.payload, "content": {**self.payload["content"], **changes}})

    def test_original_artwork_is_exact_uncropped_and_outside_event_content(self):
        self.payload["content"]["sponsorship"]["preserveArtwork"] = True
        self.payload["content"]["sponsorship"]["equalSponsorProminence"] = False
        self.payload["content"]["sponsorship"]["surroundMainSponsors"] = False
        self.payload["content"]["sponsors"] = [{"name": "Haven of Heat"}]
        for size in OUTPUT_SIZES:
            for has_qrs in (True, False):
                with self.subTest(size=size, has_qrs=has_qrs):
                    self.payload["outputSize"] = size
                    self.payload["content"]["registration"]["enabled"] = has_qrs
                    self.payload["content"]["vendorRegistration"]["enabled"] = has_qrs
                    request = validate_request(self.payload)
                    images = RecordingImages()
                    result = generate_flyer(
                        self.payload, type("Client", (), {"images": images})(), self.assets / "exact-cache",
                    )
                    final_bytes = base64.b64decode(result["imageDataUrl"].split(",", 1)[1])
                    with Image.open(BytesIO(final_bytes)) as final, Image.open(BytesIO(images.generated_bytes)) as generated:
                        self.assertEqual(final.size, OUTPUT_SIZES[size])
                        difference = ImageChops.difference(
                            final.crop((0, 0, generated.width, generated.height)).convert("RGB"), generated.convert("RGB"),
                        )
                        draw = ImageDraw.Draw(difference)
                        areas = [_original_artwork_region(request), *_original_artwork_qr_regions(request)]
                        for left, top, right, bottom in areas:
                            draw.rectangle((left, top, right - 1, bottom - 1), fill="black")
                        self.assertIsNone(difference.getbbox())
                        for filename, (left, top, right, bottom) in _original_artwork_slots(request):
                            with Image.open(SPONSOR_ASSET_DIR / filename) as original:
                                asset = original.convert("RGBA")
                            expected = ImageOps.contain(asset, (right - left, bottom - top), Image.Resampling.LANCZOS)
                            composited = Image.new("RGB", expected.size, "#fffdf8")
                            composited.paste(expected, (0, 0), expected)
                            position = (left + (right - left - expected.width) // 2,
                                        top + (bottom - top - expected.height) // 2)
                            crop = final.crop((*position, position[0] + expected.width, position[1] + expected.height))
                            self.assertIsNone(ImageChops.difference(crop.convert("RGB"), composited).getbbox())
                        self.assertEqual(len(_original_artwork_slots(request)), 8)
                        for _, top, _, bottom in _original_artwork_qr_regions(request):
                            self.assertLess(bottom, _original_artwork_region(request)[1])
                    self.assertIn("mask", images.arguments)
        prompt = compile_prompt(self.payload)["prompt"]
        self.assertIn("COMPLETE Haven of Heat", prompt)
        self.assertIn("existing tilt", prompt)
        self.assertIn("Do NOT draw, rewrite, straighten, crop", prompt)
        self.assertNotIn("[Event contact footnote]", prompt)
        self.assertNotIn("[Sponsors]", prompt)
        self.assertIn("generating ONLY the event artwork", prompt)
        self.assertNotIn("use its logo/name, not its frame", prompt)

    def test_original_artwork_requires_valid_configuration(self):
        for value in ("yes", 1, {}):
            with self.subTest(value=value), self.assertRaises(ValidationError):
                validate_request({**self.payload, "content": {**self.payload["content"], "sponsorship": {
                    **self.payload["content"]["sponsorship"], "preserveArtwork": value,
                }}})
        for changes in ({"includeVendors": False}, {"artwork": ""}):
            with self.subTest(changes=changes), self.assertRaisesRegex(ValidationError, "Original sponsor artwork"):
                validate_request({**self.payload, "content": {**self.payload["content"], "sponsorship": {
                    **self.payload["content"]["sponsorship"], "preserveArtwork": True, "useCompleteArtwork": False, **changes,
                }}})
        original = build_payload(self.presets["raas-garba-dandiya-night"], self.catalog["organization"])
        self.assertFalse(validate_request(original).content["sponsorship"]["preserveArtwork"])

    def test_preset_output_size_defaults_and_catalog_validation(self):
        original = build_payload(self.presets["raas-garba-dandiya-night"], self.catalog["organization"])
        self.assertEqual(original["outputSize"], "standard")
        self.assertEqual(self.payload["outputSize"], "large")
        self.assertEqual(validate_request({**self.payload, "outputSize": "standard"}).output_size, "standard")
        for invalid in ("huge", {}, None):
            with self.subTest(outputSize=invalid):
                path = self.assets / "revised.json"
                path.write_text(json.dumps({**self.preset, "outputSize": invalid}), encoding="utf-8")
                with patch("flyer_catalog.PRESET_DIR", self.assets), self.assertRaisesRegex(CatalogError, "outputSize"):
                    load_flyer_catalog()

    def test_rejected_artwork_is_preserved_for_diagnosis_but_not_cached_as_success(self):
        images = RecordingImages()
        with patch("flyer_service._composite_and_verify_qr_template", side_effect=RuntimeError("QR slots missing")):
            with self.assertRaisesRegex(RuntimeError, "QR slots missing"):
                generate_flyer(self.payload, type("Client", (), {"images": images})(), self.assets / "cache")
        prompt_hash = compile_prompt(self.payload)["promptHash"]
        self.assertFalse((self.assets / "cache" / f"{prompt_hash}.png").exists())
        self.assertEqual(
            (self.assets / "cache" / f"{prompt_hash}.rejected.png").read_bytes(),
            images.generated_bytes,
        )


if __name__ == "__main__":
    unittest.main()
