import unittest

import numpy as np
from PIL import Image, ImageDraw

from scripts.prepare_garba_logos import (
    ASSETS, LOGOS, darken_restopros_blue, extract_satguru_artwork,
    remove_exterior_white_background, remove_plain_background,
)


class PrepareGarbaLogosTests(unittest.TestCase):
    def test_restopros_darkening_preserves_flame_alpha_and_original(self):
        source = Image.new("RGBA", (3, 1))
        source.putdata([(40, 140, 220, 128), (255, 150, 10, 255), (240, 240, 240, 0)])
        before = np.asarray(source).copy()
        result = darken_restopros_blue(source)
        self.assertEqual(result.getpixel((0, 0)), (26, 91, 143, 128))
        self.assertEqual(result.getpixel((1, 0)), source.getpixel((1, 0)))
        self.assertEqual(result.getpixel((2, 0)), source.getpixel((2, 0)))
        np.testing.assert_array_equal(np.asarray(result)[:, :, 3], before[:, :, 3])
        np.testing.assert_array_equal(np.asarray(source), before)

    def test_haven_installs_the_approved_matching_height_card_without_changes(self):
        review = ASSETS.parents[2] / "design-assets" / "raas-garba-logos" / "review-two-main-sponsors"
        approved = (review / "haven-of-heat.png").read_bytes()
        self.assertEqual((ASSETS / "haven-of-heat-approved-card.png").read_bytes(), approved)
        self.assertEqual((ASSETS / "prepared-haven-of-heat.png").read_bytes(), approved)
        for filename in ("prepared-haven-of-heat.png", "prepared-personal-touch.png"):
            with Image.open(ASSETS / filename) as image:
                self.assertEqual(image.size, (1024, 682))

    def test_new_logos_keep_their_original_background_and_transparency(self):
        specs = {slug: (filename, treatment) for slug, _, filename, treatment, *_ in LOGOS}
        for slug in ("personal-touch", "sanatan-llc"):
            filename, treatment = specs[slug]
            self.assertIsNone(treatment)
            prepared = ASSETS / f"prepared-{slug}.png"
            self.assertEqual(prepared.read_bytes(), (ASSETS / filename).read_bytes())
        with Image.open(ASSETS / specs["personal-touch"][0]) as image:
            self.assertEqual(image.convert("RGBA").getpixel((0, 0)), (9, 50, 54, 255))
        with Image.open(ASSETS / specs["sanatan-llc"][0]) as image:
            self.assertEqual(image.getpixel((0, 0))[3], 0)
            self.assertEqual(image.getpixel((384, 384))[3], 255)

    def test_black_matte_removal_keeps_dark_logo_outlines_and_dimensions(self):
        image = Image.new("RGBA", (40, 30), "black")
        image.putpixel((15, 12), (35, 31, 32, 255))
        image.putpixel((16, 12), (157, 193, 58, 255))
        prepared = remove_plain_background(image, "black", 0, 12)
        self.assertEqual(prepared.size, image.size)
        self.assertEqual(prepared.getpixel((0, 0))[3], 0)
        self.assertEqual(prepared.getpixel((15, 12)), image.getpixel((15, 12)))
        self.assertEqual(prepared.getpixel((16, 12)), image.getpixel((16, 12)))

    def test_white_matte_removal_keeps_saturated_colors_and_positions(self):
        image = Image.new("RGBA", (40, 30), (254, 254, 254, 255))
        image.putpixel((9, 14), (12, 43, 81, 255))
        image.putpixel((10, 14), (255, 130, 0, 255))
        prepared = remove_plain_background(image, "white", 4, 28)
        self.assertEqual(prepared.getpixel((0, 0))[3], 0)
        for position in ((9, 14), (10, 14)):
            self.assertEqual(prepared.getpixel(position), image.getpixel(position))

    def test_existing_transparency_is_not_restored_and_original_is_not_modified(self):
        image = Image.new("RGBA", (20, 10), (15, 40, 100, 128))
        image.putpixel((2, 4), (255, 255, 255, 0))
        before = np.asarray(image).copy()
        prepared = remove_plain_background(image, "white", 4, 28)
        np.testing.assert_array_equal(np.asarray(image), before)
        self.assertEqual(prepared.getpixel((0, 0)), (15, 40, 100, 128))
        self.assertEqual(prepared.getpixel((2, 4))[3], 0)

    def test_soft_edges_are_unmatted_without_changing_opaque_foreground(self):
        for background, rgb in (("white", (240, 235, 230)), ("black", (10, 15, 20))):
            with self.subTest(background=background):
                image = Image.new("RGB", (8, 8), rgb)
                prepared = remove_plain_background(image, background, 0, 40)
                self.assertTrue(0 < prepared.getpixel((0, 0))[3] < 255)
                reconstructed = Image.new("RGBA", image.size, background)
                reconstructed.alpha_composite(prepared)
                error = np.abs(np.asarray(reconstructed.convert("RGB")).astype(int) - np.asarray(image).astype(int))
                self.assertLessEqual(int(error.max()), 1)

    def test_invalid_background_and_thresholds_are_rejected(self):
        for background, low, high in (("blue", 0, 20), ("black", 20, 20), ("white", -1, 20)):
            with self.subTest(background=background, low=low, high=high), self.assertRaises(ValueError):
                remove_plain_background(Image.new("RGB", (2, 2)), background, low, high)

    def test_exterior_removal_keeps_white_interior_and_original_pixels(self):
        image = Image.new("RGBA", (80, 80), "white")
        draw = ImageDraw.Draw(image)
        draw.ellipse((5, 5, 75, 75), outline=(180, 135, 30), width=3)
        draw.rectangle((35, 35, 45, 45), fill=(120, 20, 60))
        before = np.asarray(image).copy()
        prepared = remove_exterior_white_background(image, 20, 42)
        self.assertEqual(prepared.size, image.size)
        self.assertEqual(prepared.getpixel((0, 0))[3], 0)
        self.assertEqual(prepared.getpixel((25, 40)), (255, 255, 255, 255))
        self.assertEqual(prepared.getpixel((40, 40)), image.getpixel((40, 40)))
        np.testing.assert_array_equal(np.asarray(image), before)

    def test_exterior_removal_rejects_an_image_without_an_enclosing_border(self):
        with self.assertRaisesRegex(ValueError, "No enclosing logo border"):
            remove_exterior_white_background(Image.new("RGB", (80, 80), "white"), 20, 42)

    def test_satguru_extraction_preserves_source_colors_and_removes_background(self):
        with Image.open(ASSETS / "satguru-jewellers-corrected-logo.png") as opened:
            image = opened.convert("RGBA")
        prepared = extract_satguru_artwork(image)
        self.assertEqual(prepared.size, image.size)
        original, result = np.asarray(image), np.asarray(prepared)
        np.testing.assert_array_equal(original[:, :, :3], result[:, :, :3])
        self.assertEqual(prepared.getpixel((380, 0))[3], 0)
        self.assertEqual(prepared.getpixel((300, 15))[3], 0)
        self.assertEqual(prepared.getpixel((250, 5))[3], 0)
        self.assertEqual(prepared.getpixel((345, 115))[3], 0)
        self.assertTrue(np.any(result[0:74, 147:264, 3] == 255))
        self.assertTrue(np.any(result[125:186, 84:333, 3] == 255))
        self.assertTrue(np.any(result[185:214, 34:379, 3] == 255))
        self.assertGreater(float(np.mean(result[:, :, 3] == 0)), 0.5)

    def test_satguru_extraction_rejects_different_source_geometry(self):
        with self.assertRaisesRegex(ValueError, "calibrated"):
            extract_satguru_artwork(Image.new("RGB", (100, 100)))


if __name__ == "__main__":
    unittest.main()
