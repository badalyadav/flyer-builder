import os
import unittest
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

    def test_flyer_catalog_combines_configuration_and_calendar(self):
        response = self.client.get("/api/flyer-catalog")
        self.assertEqual(response.status_code, 200)
        self.assertGreater(len(response.json["calendarEvents"]), 100)
        self.assertEqual(response.json["calendarEvents"][0]["date"][:4], "2026")
        self.assertEqual({item["id"] for item in response.json["flyerTypes"]}, {"event", "recurring"})
        self.assertIn("rudra-abhishekam", {item["id"] for item in response.json["programs"]})
        self.assertIn("satyanarayan-katha", {item["id"] for item in response.json["programs"]})

    def test_generate_requires_api_key(self):
        with patch.dict(os.environ, {"OPENAI_API_KEY": ""}):
            response = self.client.post("/api/generate-flyer", json={})
        self.assertEqual(response.status_code, 503)

    @patch("app.generate_flyer")
    def test_generate_returns_artwork_without_exposing_key(self, generate_artwork):
        generate_artwork.return_value = {
            "imageDataUrl": "data:image/png;base64,aW1hZ2U=",
            "model": "test-model",
            "quality": "high",
        }
        with patch.dict(os.environ, {"OPENAI_API_KEY": "test-secret"}):
            response = self.client.post("/api/generate-flyer", json={"event": "test"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["quality"], "high")
        self.assertNotIn("test-secret", response.get_data(as_text=True))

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
