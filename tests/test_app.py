import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx2
from openai import APIConnectionError, RateLimitError

from app import app


class AppTests(unittest.TestCase):
    def setUp(self):
        app.config.update(TESTING=True)
        self.client = app.test_client()

    def test_index_and_health(self):
        index = self.client.get("/")
        self.assertEqual(index.status_code, 200)
        self.assertIn(b"Clear saved edits", index.data)
        response = self.client.get("/api/health")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json["localOnly"])
        self.assertEqual(response.json["quality"], "high")

        qr = self.client.get(
            "/api/qr-code",
            query_string={"url": "https://redmondhindutempleandculturalcenter.org/register-attendee/"},
        )
        self.assertEqual(qr.status_code, 200)
        self.assertEqual(qr.mimetype, "image/png")
        self.assertEqual(self.client.get("/api/qr-code", query_string={"url": "http://example.org"}).status_code, 400)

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
        self.assertEqual(response.json["version"], 21)
        self.assertEqual(response.json["defaultPresetId"], "ganesh-utsav")
        self.assertEqual(response.json["organization"]["sponsorship"]["mode"], "open")
        ordered_preset_ids = [item["id"] for item in response.json["presets"]]
        presets = {item["id"]: item for item in response.json["presets"]}
        self.assertEqual(len(presets), 16)
        self.assertNotIn("navratri-dandiya", presets)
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
        self.assertEqual(
            visarjan["sponsorship"],
            {
                "mode": "open",
                "heading": "Sponsored by",
                "phone": "+1(425) 766-3352",
                "qrUrl": "https://link.clover.com/urlshortener/wbsJ3y",
            },
        )
        self.assertEqual(
            visarjan["contacts"],
            [{"type": "Website", "label": "Website", "value": "www.rhtcc.org"}],
        )
        self.assertEqual(visarjan["callsToAction"], [])
        self.assertEqual(
            visarjan["footer"],
            "Ganpati Bappa Morya! [Write it in Hindi Script]",
        )
        self.assertEqual(presets["radha-ashtami-mahotsava"]["occurrence"]["startDate"], "2026-09-18")
        self.assertEqual(len(presets["radha-ashtami-mahotsava"]["schedule"]), 3)
        garba = presets["raas-garba-dandiya-night"]
        self.assertEqual(garba["occurrence"]["startDate"], "2026-10-24")
        self.assertEqual(
            (garba["occurrence"]["startTime"], garba["occurrence"]["endTime"]),
            ("17:00", "21:00"),
        )
        self.assertEqual(
            [(item["startTime"], item["endTime"]) for item in garba["schedule"]],
            [("17:00", "21:00")],
        )
        self.assertEqual(garba["venue"]["name"], "Lake Washington High School")
        self.assertEqual(
            [(item["name"], item["price"]) for item in garba["registrationFees"]],
            [
                ("Adult Early Bird", "$11"),
                ("Group", "$10"),
                ("Onsite", "$15"),
                ("Children under 10", "Free"),
                ("Seniors above 65", "Free"),
            ],
        )
        self.assertEqual(
            garba["registration"]["url"],
            "https://redmondhindutempleandculturalcenter.org/register-attendee/",
        )
        self.assertEqual(
            garba["vendorRegistration"]["url"],
            "https://redmondhindutempleandculturalcenter.org/register-vendor/",
        )
        self.assertEqual(
            [item["title"] for item in garba["activities"]],
            [
                "Delicious vegetarian food",
                "Diwali Bazaar",
                "Photo booth",
                "Games with prizes",
                "Dandiya sticks available",
            ],
        )
        self.assertIn("Best Dress", garba["activities"][3]["details"])
        self.assertEqual(garba["eventFeatures"], [])
        self.assertEqual(garba["callsToAction"], [])
        recurring = {
            preset_id: preset
            for preset_id, preset in presets.items()
            if preset["flyerType"] == "recurring"
        }
        self.assertEqual(
            set(recurring),
            {"rudrak-abhishekam", "satnarayan-katha", "sundarkand-paath"},
        )
        self.assertEqual(
            recurring["rudrak-abhishekam"]["occurrence"],
            {
                "dayLabel": "Every Monday",
                "startDate": "",
                "endDate": "",
                "startTime": "18:30",
                "endTime": "19:45",
                "recurrence": "Every Monday",
            },
        )
        self.assertEqual(
            recurring["rudrak-abhishekam"]["event"]["subtitle"],
            "हर हर महादेव",
        )
        self.assertTrue(recurring["rudrak-abhishekam"]["includeDetailsInFooter"])
        self.assertEqual(
            recurring["sundarkand-paath"]["occurrence"]["recurrence"],
            "Every Tuesday",
        )
        self.assertEqual(
            recurring["sundarkand-paath"]["event"]["title"],
            "Shri SundarKand Path",
        )
        self.assertEqual(
            recurring["sundarkand-paath"]["event"]["subtitle"],
            "राम काज कीन्हें बिनु मोहि कहाँ विश्राम॥",
        )
        self.assertEqual(
            [
                (item["startTime"], item["title"])
                for item in recurring["sundarkand-paath"]["schedule"]
            ],
            [
                ("18:00", "Shri SundarKand Path"),
                ("19:30", "Aarti"),
                ("19:45", "Maha Prasad"),
            ],
        )
        self.assertEqual(
            recurring["sundarkand-paath"]["footer"],
            "प्रबिसि नगर कीजे सब काजा। हृदयँ राखि कोसलपुर राजा॥",
        )
        for story_element in (
            "Mainaka",
            "Surasa",
            "Simhika",
            "Ashok Vatika",
            "Shri Ram's ring",
            "Ravana's court",
            "Lanka Dahan",
            "Chudamani",
        ):
            self.assertIn(story_element, recurring["sundarkand-paath"]["visualSubject"])
        self.assertIn(
            "vary from generation to generation",
            recurring["sundarkand-paath"]["visualSubject"],
        )
        self.assertEqual(
            [
                (item["startTime"], item["title"])
                for item in recurring["rudrak-abhishekam"]["schedule"]
            ],
            [
                ("18:30", "Rudrak Abhishekam"),
                ("19:30", "Aarti"),
                ("19:45", "Maha Prasad"),
            ],
        )
        self.assertEqual(
            recurring["satnarayan-katha"]["occurrence"]["dayLabel"],
            "Available daily upon request",
        )
        self.assertEqual(
            recurring["satnarayan-katha"]["callsToAction"][0]["label"],
            "Schedule a Katha",
        )
        self.assertEqual(
            recurring["satnarayan-katha"]["footer"],
            "All are welcome · Om Namo Bhagavate Vasudevaya",
        )
        self.assertTrue(recurring["satnarayan-katha"]["includeDetailsInFooter"])
        self.assertEqual(
            [
                (item["startTime"], item["title"])
                for item in recurring["satnarayan-katha"]["schedule"]
            ],
            [
                ("", "Satnarayan Katha"),
                ("", "Aarti"),
                ("", "Mahaprasadam"),
            ],
        )
        for preset in recurring.values():
            self.assertEqual(preset["sponsorship"]["mode"], "open")
            self.assertEqual(preset["sponsorship"]["heading"], "Call for Sponsors")
            self.assertFalse(
                any(contact["type"] == "Phone" for contact in preset["contacts"])
            )
        sat_narayan = presets["sat-narayan-katha-september-26"]
        self.assertEqual(sat_narayan["occurrence"]["startDate"], "2026-09-26")
        self.assertEqual(
            [(item["startTime"], item["title"]) for item in sat_narayan["schedule"]],
            [
                ("10:30", "Sat-Narayan Katha"),
                ("12:00", "Aarti & Maha-Prasadam"),
            ],
        )
        self.assertEqual(sat_narayan["sponsorship"]["mode"], "open")
        dated_sundarkand = presets["sundarkand-path-september-26"]
        self.assertEqual(dated_sundarkand["flyerType"], "event")
        self.assertEqual(dated_sundarkand["occurrence"]["startDate"], "2026-09-26")
        self.assertEqual(
            [(item["startTime"], item["title"]) for item in dated_sundarkand["schedule"]],
            [
                ("18:00", "Sundarkand Path"),
                ("19:45", "Aarti"),
                ("20:00", "Maha-Prasadam"),
            ],
        )
        self.assertEqual(dated_sundarkand["sponsorship"]["mode"], "none")
        self.assertEqual(dated_sundarkand["event"]["title"], "Shri SundarKand Path")
        self.assertIn("Ashok Vatika", dated_sundarkand["visualSubject"])
        self.assertIn("Lanka Dahan", dated_sundarkand["visualSubject"])
        self.assertGreater(len(dated_sundarkand["visualSubject"]), 240)
        shrad = presets["shrad-pitra-paksha"]
        self.assertLess(
            ordered_preset_ids.index("sundarkand-path-september-26"),
            ordered_preset_ids.index("shrad-pitra-paksha"),
        )
        self.assertLess(
            ordered_preset_ids.index("sat-narayan-katha-september-26"),
            ordered_preset_ids.index("shrad-pitra-paksha"),
        )
        self.assertEqual(shrad["flyerType"], "multi-day")
        self.assertEqual(shrad["event"]["title"], "Shraddha Pitru Paksha")
        self.assertEqual(shrad["event"]["subtitle"], "श्राद्ध पितृ पक्ष")
        self.assertEqual(shrad["sponsorship"]["mode"], "none")
        self.assertEqual(
            (shrad["occurrence"]["startDate"], shrad["occurrence"]["endDate"]),
            ("2026-09-26", "2026-10-10"),
        )
        self.assertEqual(
            [(item["date"], item["title"]) for item in shrad["schedule"]],
            [
                ("", "Tarpan & Shraddha Puja"),
                ("2026-10-10", "Sarva Pitru Amavasya Tarpan"),
            ],
        )
        self.assertEqual(len(shrad["highlights"]), 3)
        self.assertEqual(
            shrad["callsToAction"],
            [
                {
                    "label": "Schedule Tarpan Puja",
                    "value": "Call 425-766-3352",
                    "note": "Advance appointment requested",
                }
            ],
        )
        self.assertIn("copper lota", shrad["visualSubject"])
        self.assertIn("black sesame seeds", shrad["visualSubject"])
        self.assertIn("Do not depict", shrad["visualSubject"])
        self.assertEqual(shrad["layout"], "schedule-first")
        navratri = presets["nav-ratri-pujan"]
        self.assertEqual(navratri["flyerType"], "multi-day")
        self.assertNotIn("sponsorship", navratri)
        self.assertEqual(navratri["event"]["title"], "Shri Chaitra Navratri Mahotsav")
        self.assertEqual(navratri["event"]["subtitle"], "श्री चैत्र नवरात्रि महोत्सव")
        self.assertEqual(
            (navratri["occurrence"]["startDate"], navratri["occurrence"]["endDate"]),
            ("2026-10-11", "2026-10-19"),
        )
        self.assertEqual(
            [(item["date"], item["startTime"], item["title"]) for item in navratri["schedule"]],
            [
                ("", "18:00", "Puja"),
                ("", "18:30", "Mata ki Chawki"),
                ("", "20:00", "Aarti & Mahaprasad"),
                ("2026-10-18", "19:00", "Kanjak Puja"),
                ("2026-10-19", "19:00", "Kanjak Puja"),
            ],
        )
        self.assertEqual(navratri["dayDetails"], [])
        self.assertEqual(
            [item["section"] for item in navratri["schedule"]],
            ["Daily Program", "Daily Program", "Daily Program", "Kanjak Puja", "Kanjak Puja"],
        )
        self.assertEqual(navratri["footer"], "")
        self.assertIn("Chaitra month", navratri["visualSubject"])
        for divine_form in (
            "Maa Shailaputri",
            "Maa Brahmacharini",
            "Maa Chandraghanta",
            "Maa Kushmanda",
            "Maa Skandamata",
            "Maa Katyayani",
            "Maa Kalaratri",
            "Maa Mahagauri",
            "Maa Siddhidatri",
        ):
            self.assertIn(divine_form, navratri["visualSubject"])
        self.assertIn("not as a third program section", navratri["visualSubject"])
        dussehra = presets["vijayadashami-dussehra"]
        self.assertEqual(dussehra["event"]["title"], "Vijayadashami / Dussehra")
        self.assertEqual(dussehra["event"]["subtitle"], "विजयादशमी / दशहरा")
        self.assertEqual(dussehra["occurrence"]["startDate"], "2026-10-20")
        self.assertEqual(
            [(item["startTime"], item["title"]) for item in dussehra["schedule"]],
            [
                ("19:30", "Ravan Dahan / रावण दहन"),
                ("20:30", "Maha Prasad / महाप्रसाद"),
            ],
        )
        self.assertIn("Shri Ram", dussehra["visualSubject"])
        self.assertIn("ten-headed Ravan effigy", dussehra["visualSubject"])
        self.assertIn("Indian festival", dussehra["visualSubject"])
        self.assertEqual(dussehra["layout"], "schedule-first")
        karwa_chauth = presets["karwa-chauth"]
        self.assertEqual(karwa_chauth["event"]["title"], "Karwa Chauth Vrat & Samuhik Puja")
        self.assertEqual(karwa_chauth["event"]["subtitle"], "करवा चौथ व्रत एवं सामूहिक पूजा")
        self.assertEqual(
            karwa_chauth["event"]["description"],
            "An evening of devotion, prayer and blessings for a happy and prosperous married life.",
        )
        self.assertEqual(
            (karwa_chauth["occurrence"]["dayLabel"], karwa_chauth["occurrence"]["startDate"]),
            ("Thursday", "2026-10-29"),
        )
        self.assertEqual(
            [item["title"] for item in karwa_chauth["schedule"]],
            [
                "Samuhik Karwa Chauth Puja & Katha / सामूहिक करवा चौथ पूजा एवं कथा",
                "Chandra Darshan & Arghya / चंद्र दर्शन एवं अर्घ्य",
            ],
        )
        self.assertEqual(karwa_chauth["sponsorship"]["mode"], "none")
        self.assertEqual(
            karwa_chauth["contacts"],
            [
                {"type": "Phone", "label": "Phone", "value": "425-766-3352"},
                {"type": "Website", "label": "Website", "value": "www.rhtcc.org"},
            ],
        )
        self.assertEqual(
            karwa_chauth["callsToAction"],
            [{"label": "Registration", "value": "Opening soon", "note": ""}],
        )
        self.assertIn("seated in a clear circle", karwa_chauth["visualSubject"])
        self.assertIn("passing or rotating", karwa_chauth["visualSubject"])
        self.assertIn("vary ages, skin tones, facial features, body types", karwa_chauth["visualSubject"])
        self.assertIn("Do not duplicate faces, poses, outfits, or ornaments", karwa_chauth["visualSubject"])
        self.assertIn("decorated earthen karwa pot", karwa_chauth["visualSubject"])
        self.assertEqual(karwa_chauth["layout"], "hero-top")
        self.assertIn("diwali-mahotsav", presets)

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
            response = self.client.post(
                "/api/generate-flyer",
                json={
                    "content": {
                        "event": {"title": "Ganesh Chaturthi!"},
                        "occurrence": {"startDate": "2026-09-14"},
                    },
                    "palette": "maroon-gold",
                    "layout": "hero-top",
                },
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["quality"], "high")
        self.assertEqual(
            response.json["imageUrl"],
            f"/generated-flyers/{prompt_hash}/2026-09-14-ganesh-chaturthi-maroon-gold-hero-top.png",
        )
        self.assertNotIn("test-secret", response.get_data(as_text=True))

    @patch("app.generate_flyer")
    def test_recurring_flyer_download_uses_recurrence_in_filename(self, generate_artwork):
        prompt_hash = "c" * 64
        generate_artwork.return_value = {
            "imageDataUrl": "data:image/png;base64,aW1hZ2U=",
            "promptHash": prompt_hash,
            "model": "test-model",
            "quality": "high",
        }
        with patch.dict(os.environ, {"OPENAI_API_KEY": "test-secret"}):
            response = self.client.post(
                "/api/generate-flyer",
                json={
                    "content": {
                        "event": {"title": "Satnarayan Katha"},
                        "occurrence": {
                            "startDate": "",
                            "recurrence": "Upon request",
                            "dayLabel": "Available daily upon request",
                        },
                    },
                    "palette": "saffron-sunrise",
                    "layout": "schedule-first",
                },
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json["imageUrl"],
            f"/generated-flyers/{prompt_hash}/upon-request-satnarayan-katha-saffron-sunrise-schedule-first.png",
        )

    def test_generated_flyer_is_served_from_cache(self):
        prompt_hash = "b" * 64
        with tempfile.TemporaryDirectory() as directory:
            cache_dir = Path(directory)
            (cache_dir / f"{prompt_hash}.png").write_bytes(b"png-data")
            with patch("app.CACHE_DIR", cache_dir):
                response = self.client.get(
                    f"/generated-flyers/{prompt_hash}/2026-09-14-ganesh-chaturthi-maroon-gold-balanced.png"
                )
                response_data = response.get_data()
                response.close()
                legacy_response = self.client.get(f"/generated-flyers/{prompt_hash}.png")
                legacy_status = legacy_response.status_code
                legacy_response.close()

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.mimetype, "image/png")
        self.assertEqual(
            response.headers["Content-Disposition"],
            "inline; filename=2026-09-14-ganesh-chaturthi-maroon-gold-balanced.png",
        )
        self.assertEqual(response_data, b"png-data")
        self.assertEqual(legacy_status, 200)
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

    @patch("app.generate_flyer")
    def test_generate_reports_retry_delay_for_rate_limit(self, generate_artwork):
        request = httpx2.Request("POST", "https://api.openai.com/v1/images/edits")
        response = httpx2.Response(429, request=request, headers={"retry-after": "45"})
        generate_artwork.side_effect = RateLimitError(
            "Rate limit reached",
            response=response,
            body={"error": {"message": "Rate limit reached"}},
        )

        with patch.dict(os.environ, {"OPENAI_API_KEY": "test-secret"}):
            result = self.client.post("/api/generate-flyer", json={})

        self.assertEqual(result.status_code, 429)
        self.assertEqual(result.headers["Retry-After"], "45")
        self.assertEqual(result.json["retryAfterSeconds"], 45)
        self.assertEqual(result.json["error"], "OpenAI's image rate limit was reached.")


if __name__ == "__main__":
    unittest.main()
