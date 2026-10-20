import base64
from io import BytesIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image, ImageChops, ImageDraw, ImageOps

from app import app
from flyer_catalog import CatalogError, load_flyer_catalog
from flyer_service import (
    LOGO_PATH, OUTPUT_SIZES, SPONSOR_ASSET_DIR, ValidationError, _build_qr_template,
    _has_protected_information_panel, _organic_artwork_references, _qr_template_regions,
    _vendor_showcase_regions, compile_prompt, generate_flyer, validate_request,
    _original_artwork_region, _original_artwork_qr_regions, _original_artwork_slots,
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
        return self.payload

    def test_revision_is_separate_and_preserves_recorded_facts(self):
        original = self.presets["raas-garba-dandiya-night"]
        self.assertNotEqual(self.preset["id"], original["id"])
        self.assertIn("Draft", self.preset["name"])
        self.assertIn("confirm", self.preset["description"])
        for field in ("occurrence", "venue", "contacts", "sponsors"):
            self.assertEqual(self.preset[field], original[field])
        self.assertEqual(original["registrationFees"][0]["price"], "$15")
        self.assertEqual(self.preset["registrationFees"][0], {
            **original["registrationFees"][0], "price": "$14",
        })
        self.assertEqual(self.preset["registrationFees"][1:], original["registrationFees"][1:])
        self.assertTrue(self.preset["organicComposition"])
        self.assertEqual(self.preset["sponsorship"]["artwork"], "prepared-haven-of-heat.png")
        self.assertFalse(self.preset["sponsorship"]["preserveArtwork"])
        self.assertTrue(self.preset["sponsorship"]["useCompleteArtwork"])
        self.assertEqual(self.preset["sponsorship"]["mainSponsorLabel"], "")
        self.assertEqual(self.preset["sponsorship"]["heading"], "Sponsored By")
        self.assertEqual(
            [row["name"] for row in self.preset["vendors"]],
            ["Tandoori Bites", "Seattle Samosa", "Satguru Jewellers", "RestoPros",
             "Jewelry | Chaniya Choli", "RayArc Financial"],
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
            self.assertIn("five small full-color image icons", prompt)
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
        self.assertEqual(len(references), 7)
        self.assertEqual([filename for _, filename in references], [
            "prepared-haven-of-heat.png", "prepared-tandoori-bites.png", "prepared-seattle-samosa.png",
            "prepared-satguru-jewellers.png", "prepared-restopros.png",
            "prepared-jewelry-chaniya-choli.png", "prepared-rayarc-financial.png",
        ])
        self.assertIn("only the supplied RestoPros logo and name", prompt)
        self.assertIn("omit its regional subtitle, services, phone number", prompt)
        for index, (description, filename) in enumerate(references, 3):
            self.assertIn(f"Reference image {index}: {description} ({filename})", prompt)
            self.assertTrue((SPONSOR_ASSET_DIR / filename).is_file())
        self.assertIn("generous whitespace", prompt)
        self.assertIn("do not crop or squeeze it into a square", prompt)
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
                            for left, top, right, bottom in _qr_template_regions(final.size, 2, reserve_footnote=True):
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
            for left, top, right, bottom in _qr_template_regions(image.size, 2, reserve_footnote=True):
                draw.rectangle((left, top, right - 1, bottom - 1), fill=255)
            self.assertIsNone(ImageChops.difference(expected, protected.getchannel("A")).getbbox())
        self.assertEqual(len(_organic_artwork_references(request)), 13)
        self.assertIn("Test Vendor 12", compile_prompt(self.payload)["prompt"])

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
        names = ["Haven of Heat", "Tandoori Bites", "Seattle Samosa", "Satguru Jewellers", "RestoPros",
                 "Jewelry | Chaniya Choli", "RayArc Financial"]
        self.assertEqual([visible.count(name) for name in names], [1] * len(names))
        self.assertEqual([visible.index(name) for name in names], sorted(visible.index(name) for name in names))
        self.assertIn("Haven of Heat is the main sponsor", prompt)
        self.assertIn("25% more visual area", prompt)
        self.assertIn("centered above the supporting brands", prompt)
        self.assertNotIn("at the left or centered above", prompt)
        self.assertIn("COMPLETE approved image", prompt)
        self.assertIn("original black background", prompt)
        self.assertNotIn("use its logo/name, not its frame", prompt)
        self.assertIn("MODERATE visual density", prompt)
        self.assertIn("WHITE INTERIOR", prompt)
        self.assertIn("Do not add any sponsor-tier label or badge", prompt)
        self.assertIn("ONE shared 'Sponsored By' heading", prompt)
        self.assertEqual(prompt.count("its own distinct enclosing box"), 2)
        self.assertIn("Everyone is warmly welcome!", visible)
        self.assertIn("festive Diwali market", visible)
        self.assertIn("illustrated festive stalls", prompt)
        separate = {
            **self.payload,
            "content": {**self.payload["content"], "sponsorship": {**self.payload["content"]["sponsorship"], "includeVendors": False}},
        }
        self.assertIn("[Vendors]", compile_prompt(separate)["prompt"])

    def test_invalid_shared_heading_and_enclosure_settings_are_rejected(self):
        for field, value in (
            ("organicComposition", False), ("sponsors", []), ("sponsorship", {"mode": "none", "includeVendors": True}),
            ("registration", {"enabled": False, "enclosed": "yes"}),
            ("vendorRegistration", {"enabled": False, "enclosed": 1}),
        ):
            with self.subTest(field=field), self.assertRaises(ValidationError):
                validate_request({**self.payload, "content": {**self.payload["content"], field: value}})

    def test_main_sponsor_label_validation_and_legacy_default(self):
        labeled = {
            **self.payload,
            "content": {**self.payload["content"], "sponsorship": {
                **self.payload["content"]["sponsorship"], "mainSponsorLabel": "Platinum Sponsor",
            }},
        }
        labeled_prompt = compile_prompt(labeled)["prompt"]
        self.assertIn("label 'Platinum Sponsor' directly with Haven of Heat's logo ONLY", labeled_prompt)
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
                    "content": {**self.payload["content"], **changes, "sponsorship": {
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
                        self.assertEqual(len(_original_artwork_slots(request)), 7)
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
