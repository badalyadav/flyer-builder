import unittest

from app import app
from flyer_catalog import load_flyer_catalog
from flyer_service import _qr_specs, compile_prompt, validate_request
from scripts.generate_navratri_batch import build_payload


class TempleFoodGuidelinesTests(unittest.TestCase):
    def setUp(self):
        self.catalog = load_flyer_catalog()
        self.preset = next(
            preset
            for preset in self.catalog["presets"]
            if preset["id"] == "temple-food-guidelines"
        )
        self.payload = build_payload(self.preset, self.catalog["organization"])

    def test_notice_keeps_all_guidelines_and_shared_temple_details(self):
        request = validate_request(self.payload)
        self.assertEqual(request.flyer_type, "information")
        self.assertTrue(all(value == "" for value in request.content["occurrence"].values()))
        self.assertEqual(request.content["schedule"], [])
        self.assertEqual(request.content["sponsorship"]["mode"], "none")
        self.assertEqual(_qr_specs(request), [])
        self.assertEqual(request.content["contacts"], self.catalog["organization"]["contacts"])
        self.assertEqual(request.content["venue"], self.catalog["organization"]["venue"])

        prompt = compile_prompt(self.payload)["prompt"]
        visible_copy = prompt.split("VISIBLE COPY:\n", 1)[1].split("\n\nSTYLE:", 1)[0]
        self.assertIn("[Notice]", visible_copy)
        self.assertNotIn("[When]", visible_copy)
        self.assertNotIn("[Schedule]", visible_copy)
        for text in (
            "Eggs, onion, onion powder, garlic, garlic powder, and gelatin.",
            "snacks, chips, chocolates, cookies, or any other food",
            "please check the full ingredient list",
            "please do not bring any food",
            self.preset["footer"],
            "425-766-3352",
            "www.rhtcc.org",
            "rhtccinfo@gmail.com",
            "18210 Redmond Way, Suite 300, Redmond, WA 98052",
        ):
            with self.subTest(text=text):
                self.assertIn(text, visible_copy)
        self.assertIn("evergreen temple information notice", prompt)
        self.assertNotIn("calendar-backed event", prompt)
        self.assertNotIn("NON-NEGOTIABLE QR-SLOT", prompt)

    def test_notice_compiles_through_api(self):
        with app.test_client() as client:
            response = client.post("/api/build-prompt", json=self.payload)
        self.assertEqual(response.status_code, 200)
        self.assertIn("temple information flyer", response.json["prompt"])
        self.assertEqual(len(response.json["promptHash"]), 64)


if __name__ == "__main__":
    unittest.main()
