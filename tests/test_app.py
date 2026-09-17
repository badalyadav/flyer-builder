import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx2
from openai import APIConnectionError

from app import app


class AppTests(unittest.TestCase):
    def setUp(self):
        app.config.update(TESTING=True)
        self.client = app.test_client()

    def test_index_and_health(self):
        self.assertEqual(self.client.get("/").status_code, 200)
        response = self.client.get("/api/health")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json["localOnly"])
        self.assertEqual(response.json["quality"], "high")

    def test_build_prompt_does_not_require_api_key(self):
        payload = {
            "content": {
                "organizers": [{"name": "Temple"}],
                "event": {"title": "Festival", "subtitle": "", "category": "", "description": ""},
                "occurrence": {"dayLabel": "", "startDate": "", "endDate": "", "startTime": "", "endTime": "", "recurrence": ""},
                "venue": {"name": "Temple Hall", "address": "", "room": "", "accessibility": ""},
                "schedule": [{"date": "", "startTime": "", "endTime": "", "title": "Puja", "description": ""}],
                "highlights": [],
                "sponsorship": {"mode": "none", "heading": "Sponsored by", "phone": "", "qrUrl": ""},
                "sponsors": [{"name": ""}],
                "contacts": [],
                "callsToAction": [],
                "footer": "",
            },
            "visualSubject": "a ceremonial diya arrangement",
            "palette": "maroon-gold",
            "layout": "balanced",
            "outputSize": "standard",
        }
        with patch.dict(os.environ, {"OPENAI_API_KEY": ""}):
            response = self.client.post("/api/build-prompt", json=payload)
        self.assertEqual(response.status_code, 200)
        self.assertIn("Create a clean", response.json["prompt"])
        self.assertEqual(len(response.json["promptHash"]), 64)

    def test_flyer_catalog_loads_json_presets(self):
        response = self.client.get("/api/flyer-catalog")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["defaultPresetId"], "ganesh-utsav")
        presets = {item["id"]: item for item in response.json["presets"]}
        self.assertEqual(len(presets), 8)
        self.assertEqual(presets["ganesh-utsav"]["event"]["title"], "Ganesh Utsav")
        visarjan = presets["ganpati-visarjan"]
        self.assertEqual(visarjan["occurrence"]["startDate"], "2026-09-25")
        self.assertEqual(
            [(item["startTime"], item["title"]) for item in visarjan["schedule"]],
            [
                ("19:00", "Ganesh Pujan"),
                ("19:30", "Ganpati Visarjan"),
                ("20:00", "Maha Prasadam"),
            ],
        )
        self.assertIn("Ganpati Visarjan puja and rituals", visarjan["visualSubject"])
        self.assertEqual(visarjan["layout"], "schedule-first")
        self.assertEqual(presets["radha-ashtami-mahotsava"]["occurrence"]["startDate"], "2026-09-18")
        self.assertEqual(len(presets["radha-ashtami-mahotsava"]["schedule"]), 3)
        self.assertEqual(presets["sundarkand-paath"]["flyerType"], "recurring")
        self.assertIn("diwali-mahotsav", presets)
        self.assertIn("navratri-dandiya", presets)

    def test_generate_requires_api_key(self):
        with patch.dict(os.environ, {"OPENAI_API_KEY": ""}):
            response = self.client.post("/api/generate-flyer", json={})
        self.assertEqual(response.status_code, 503)

    @patch("app.generate_flyer")
    def test_generate_returns_artwork_without_exposing_key(self, generate_artwork):
        prompt_hash = "a" * 64
        generate_artwork.return_value = {
            "imageDataUrl": "data:image/png;base64,aW1hZ2U=",
            "promptHash": prompt_hash,
            "model": "test-model",
            "quality": "high",
        }
        with patch.dict(os.environ, {"OPENAI_API_KEY": "test-secret"}):
            response = self.client.post("/api/generate-flyer", json={"event": "test"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["quality"], "high")
        self.assertEqual(response.json["imageUrl"], f"/generated-flyers/{prompt_hash}.png")
        self.assertNotIn("test-secret", response.get_data(as_text=True))

    def test_generated_flyer_is_served_from_cache(self):
        prompt_hash = "b" * 64
        with tempfile.TemporaryDirectory() as directory:
            cache_dir = Path(directory)
            (cache_dir / f"{prompt_hash}.png").write_bytes(b"png-data")
            with patch("app.CACHE_DIR", cache_dir):
                response = self.client.get(f"/generated-flyers/{prompt_hash}.png")
                response_data = response.get_data()
                response.close()

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.mimetype, "image/png")
        self.assertEqual(response_data, b"png-data")
        self.assertEqual(self.client.get("/generated-flyers/not-a-hash.png").status_code, 404)

    def test_generate_rejects_non_json_request(self):
        with patch.dict(os.environ, {"OPENAI_API_KEY": "test-secret"}):
            response = self.client.post("/api/generate-flyer", data="not json")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json["error"], "Send a valid JSON request.")

    @patch("app.generate_flyer")
    def test_generate_reports_connection_failure(self, generate_artwork):
        generate_artwork.side_effect = APIConnectionError(
            request=httpx2.Request("POST", "https://api.openai.com/v1/images/edits")
        )
        with patch.dict(os.environ, {"OPENAI_API_KEY": "test-secret"}):
            response = self.client.post("/api/generate-flyer", json={})
        self.assertEqual(response.status_code, 503)
        self.assertIn("internet connection", response.json["error"])


if __name__ == "__main__":
    unittest.main()
