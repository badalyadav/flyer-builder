import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import httpx2
from openai import APIConnectionError, RateLimitError

from app import app
from scripts.generate_navratri_batch import generate_with_backoff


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
        self.assertEqual(response.json["version"], 43)
        self.assertEqual(response.json["defaultPresetId"], "ganesh-utsav")
        self.assertEqual(response.json["organization"]["sponsorship"]["mode"], "open")
        self.assertIn(
            {
                "type": "Email",
                "label": "Email",
                "value": "rhtccinfo@gmail.com",
            },
            response.json["organization"]["contacts"],
        )
        ordered_preset_ids = [item["id"] for item in response.json["presets"]]
        presets = {item["id"]: item for item in response.json["presets"]}
        self.assertEqual(len(presets), 35)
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
            [
                {"type": "Website", "label": "Website", "value": "www.rhtcc.org"},
                {
                    "type": "Email",
                    "label": "Email",
                    "value": "rhtccinfo@gmail.com",
                },
            ],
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
        self.assertEqual(garba["event"]["subtitle"], "with DJ Bhatiya & Special Laser Lights")
        self.assertEqual(
            garba["activities"][0],
            {"title": "Vegetarian food", "details": "Enjoy delicious vegetarian food."},
        )
        self.assertEqual(
            (garba["occurrence"]["startTime"], garba["occurrence"]["endTime"]),
            ("17:00", "21:00"),
        )
        self.assertEqual(
            [(item["startTime"], item["endTime"]) for item in garba["schedule"]],
            [],
        )
        self.assertEqual(garba["venue"]["name"], "Lake Washington High School")
        self.assertEqual(
            [(item["name"], item["price"]) for item in garba["registrationFees"]],
            [
                ("General entry (age 10+)", "$15"),
                ("Group (5-10, age 10+)", "$12.75"),
                ("Children under 10", "Free"),
                ("Seniors (age 65+)", "Free"),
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
                "Vegetarian food",
                "Diwali Bazaar",
                "Photo booth",
                "Games with prizes",
                "Dandiya sticks — $5",
            ],
        )
        self.assertIn("Best Dress", garba["activities"][3]["details"])
        self.assertEqual(garba["activities"][4]["details"], "Available at the event.")
        self.assertTrue(garba["contactsInFootnote"])
        self.assertEqual(garba["eventFeatures"], [])
        self.assertEqual(garba["callsToAction"], [])
        self.assertIn(
            {
                "type": "Phone",
                "label": "Acharya Pandit Santosh Tripathi Ji",
                "value": "+1 (425) 429-0177",
            },
            garba["contacts"],
        )
        self.assertIn(
            {
                "type": "Phone",
                "label": "Acharya Pandit Manoj Tripathi Ji",
                "value": "+1 (425) 389-5835",
            },
            garba["contacts"],
        )
        outreach = presets["raas-garba-vendor-sponsor-outreach"]
        self.assertEqual(outreach["event"]["title"], "Calling Vendors & Sponsors")
        self.assertEqual(
            outreach["vendorRegistration"]["url"],
            "https://redmondhindutempleandculturalcenter.org/register-vendor/",
        )
        self.assertEqual(outreach["sponsorship"]["mode"], "none")
        self.assertEqual(len(outreach["activities"]), 6)
        self.assertIn("attendee and vendor QR panels", garba["visualSubject"])
        self.assertIn("Follow the requested palette", garba["visualSubject"])
        jagran = presets["mata-ka-jagran"]
        self.assertEqual(jagran["event"]["title"], "Mata Ka Jagran")
        self.assertEqual(
            (jagran["occurrence"]["dayLabel"], jagran["occurrence"]["startDate"]),
            ("Friday", "2026-10-16"),
        )
        self.assertEqual(
            [(item["startTime"], item["title"]) for item in jagran["schedule"]],
            [
                ("20:00", "Puja"),
                ("20:30", "Aarti & Mahaprasad"),
                ("21:00", "Jagran Starts"),
            ],
        )
        self.assertEqual(
            jagran["sponsors"],
            [
                {
                    "name": "Deepak Bansal, Sugandha Bansal & Family"
                },
                {"name": "Sudha Mahajan, Rahul Gupta & Family"},
                {
                    "name": "Vinod Seth, Rohit Seth, Sumi Seth & Family"
                },
                {
                    "name": "Rohit Raj, Manisha Raj & Family"
                },
                {
                    "name": "Deepak Bansal, Garima Bansal & Family"
                },
            ],
        )
        self.assertEqual(jagran["sponsorship"]["heading"], "Sponsored equally by")
        self.assertEqual(
            jagran["activities"],
            [{"title": "Program Singers", "details": "Rajesh Malhotra & Satnam Singh"}],
        )
        self.assertIn(
            "List the program exactly as three separate lines",
            jagran["visualSubject"],
        )
        self.assertEqual(jagran["palette"], "kumkum-marigold")
        self.assertEqual(jagran["layout"], "schedule-first")
        self.assertIn(
            "REDMOND HINDU TEMPLE & CULTURAL CENTER as a prominent",
            jagran["visualSubject"],
        )
        jagran_honorifics = presets["mata-ka-jagran-honorifics"]
        self.assertEqual(jagran_honorifics["schedule"], jagran["schedule"])
        self.assertEqual(
            jagran_honorifics["activities"],
            [
                {
                    "title": "Program Singers",
                    "details": "Mr. Rajesh Malhotra & Mr. Satnam Singh",
                }
            ],
        )
        self.assertTrue(
            all(
                "Mr." in sponsor["name"] or "Mrs." in sponsor["name"]
                for sponsor in jagran_honorifics["sponsors"]
            )
        )
        recurring = {
            preset_id: preset
            for preset_id, preset in presets.items()
            if preset["flyerType"] == "recurring"
        }
        self.assertEqual(
            set(recurring),
            {
                "rudrak-abhishekam",
                "satnarayan-katha",
                "sundarkand-paath",
                "sundarkand-path-october-13",
            },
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
        todays_sundarkand = presets["sundarkand-path-october-13"]
        self.assertEqual(todays_sundarkand["flyerType"], "recurring")
        self.assertEqual(
            todays_sundarkand["occurrence"],
            {
                "dayLabel": "Tuesday",
                "startDate": "2026-10-13",
                "endDate": "",
                "startTime": "16:30",
                "endTime": "18:00",
                "recurrence": "Every Tuesday",
            },
        )
        self.assertEqual(
            [
                (item["startTime"], item["endTime"], item["title"])
                for item in todays_sundarkand["schedule"]
            ],
            [("16:30", "18:00", "Shri SundarKand Path")],
        )
        self.assertIn(
            "one large, authentic and unmistakable Shri Hanuman Ji",
            todays_sundarkand["visualSubject"],
        )
        sarva_pitru = presets["sarva-pitru-amavasya"]
        self.assertLess(
            ordered_preset_ids.index("sundarkand-path-september-26"),
            ordered_preset_ids.index("sarva-pitru-amavasya"),
        )
        self.assertLess(
            ordered_preset_ids.index("sat-narayan-katha-september-26"),
            ordered_preset_ids.index("sarva-pitru-amavasya"),
        )
        self.assertEqual(sarva_pitru["flyerType"], "event")
        self.assertEqual(sarva_pitru["event"]["title"], "Sarva Pitru Amavasya")
        self.assertEqual(sarva_pitru["event"]["subtitle"], "सर्वपितृ अमावस्या")
        self.assertEqual(sarva_pitru["sponsorship"]["mode"], "none")
        self.assertEqual(
            (
                sarva_pitru["occurrence"]["startDate"],
                sarva_pitru["occurrence"]["startTime"],
            ),
            ("2026-10-10", ""),
        )
        self.assertEqual(
            [
                (item["date"], item["startTime"], item["title"])
                for item in sarva_pitru["schedule"]
            ],
            [
                ("2026-10-10", "08:00", "Sarvajanik Tarpan"),
            ],
        )
        self.assertEqual(sarva_pitru["dayDetails"], [])
        self.assertEqual(sarva_pitru["highlights"], [])
        self.assertEqual(sarva_pitru["callsToAction"], [])
        self.assertIn("copper lota", sarva_pitru["visualSubject"])
        self.assertIn("black sesame seeds", sarva_pitru["visualSubject"])
        self.assertNotIn("pind", sarva_pitru["visualSubject"].casefold())
        self.assertIn(
            "do not include a daily program",
            sarva_pitru["visualSubject"],
        )
        self.assertIn("upper two-thirds", sarva_pitru["visualSubject"])
        self.assertIn(
            "8:00 AM exactly once on the flyer as the only event time",
            sarva_pitru["visualSubject"],
        )
        self.assertIn("all are welcome", sarva_pitru["visualSubject"])
        self.assertEqual(sarva_pitru["layout"], "hero-top")
        navratri = presets["nav-ratri-pujan"]
        self.assertEqual(navratri["flyerType"], "multi-day")
        self.assertNotIn("sponsorship", navratri)
        self.assertEqual(navratri["name"], "Shardiya Navratri Mahotsav")
        self.assertEqual(navratri["event"]["title"], "Shardiya Navratri Mahotsav")
        self.assertEqual(navratri["event"]["subtitle"], "शारदीय नवरात्रि महोत्सव")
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
                ("2026-10-16", "19:00", "Mata Ka Jagran"),
                ("2026-10-18", "19:00", "Kanjak Puja"),
                ("2026-10-19", "19:00", "Kanjak Puja"),
            ],
        )
        self.assertEqual(navratri["dayDetails"], [])
        self.assertEqual(
            [item["section"] for item in navratri["schedule"]],
            [
                "Daily Program",
                "Daily Program",
                "Daily Program",
                "Friday Jagran",
                "Kanjak Puja",
                "Kanjak Puja",
            ],
        )
        self.assertEqual(navratri["footer"], "")
        self.assertIn("exactly one large, radiant and dignified depiction of Maa Durga", navratri["visualSubject"])
        self.assertIn("seated gracefully on a majestic, naturally proportioned tiger", navratri["visualSubject"])
        self.assertIn("Do not depict nine separate Devis", navratri["visualSubject"])
        self.assertIn("Friday, October 16, 2026 at 7:00 PM", navratri["visualSubject"])
        self.assertNotIn("Maa Kalaratri", navratri["visualSubject"])
        self.assertIn("Do not add the word Shri or श्री", navratri["visualSubject"])
        self.assertIn(
            "REDMOND HINDU TEMPLE & CULTURAL CENTER as one prominent",
            navratri["visualSubject"],
        )
        self.assertIn("70–80% of the usable flyer width", navratri["visualSubject"])
        navratri_days = [
            presets[f"navratri-day-{day}-{deity}"]
            for day, deity in enumerate(
                (
                    "shailaputri",
                    "brahmacharini",
                    "chandraghanta",
                    "kushmanda",
                    "skandamata",
                    "katyayani",
                    "kalaratri",
                    "mahagauri",
                    "siddhidatri",
                ),
                1,
            )
        ]
        self.assertEqual(
            [item["occurrence"]["startDate"] for item in navratri_days],
            [f"2026-10-{day:02d}" for day in range(11, 20)],
        )
        self.assertEqual(
            [item["event"]["title"] for item in navratri_days],
            [
                "Maa Shailaputri",
                "Maa Brahmacharini",
                "Maa Chandraghanta",
                "Maa Kushmanda",
                "Maa Skandamata",
                "Maa Katyayani",
                "Maa Kalaratri",
                "Maa Mahagauri",
                "Maa Siddhidatri",
            ],
        )
        self.assertEqual(
            [item["palette"] for item in navratri_days],
            [
                "navratri-orange",
                "navratri-white",
                "navratri-red",
                "navratri-royal-blue",
                "navratri-yellow",
                "navratri-green",
                "navratri-grey",
                "navratri-purple",
                "navratri-peacock-green",
            ],
        )
        self.assertEqual(
            navratri_days[0]["sponsors"],
            [
                {
                    "name": "Akhand Pratap Singh • Manu Kanwar • Nyra Singh • "
                    "Rayansh Singh"
                },
            ],
        )
        self.assertEqual(
            navratri_days[0]["sponsorship"]["heading"],
            "Sponsored by",
        )
        self.assertEqual(
            navratri_days[0]["eventFeatures"],
            [
                {
                    "section": "Featured Performance",
                    "title": "Live devotional music by Let's Jam2Gether",
                    "details": "Instagram @LETS_JAM2GETHER",
                }
            ],
        )
        self.assertIn("must not be presented as sponsorship", navratri_days[0]["visualSubject"])
        self.assertIn(
            "Do not add a family-name header",
            navratri_days[0]["visualSubject"],
        )
        self.assertEqual(
            navratri_days[1]["sponsorship"],
            {"mode": "named", "heading": "Sponsored by"},
        )
        self.assertEqual(
            navratri_days[1]["sponsors"],
            [
                {
                    "name": "Dr. Parag Patel & Mrs. Samiksha Patel and Family",
                },
            ],
        )
        self.assertIn(
            "one dignified sponsor panel",
            navratri_days[1]["visualSubject"],
        )
        self.assertIn(
            "authentically Indian, scripturally recognizable",
            navratri_days[1]["visualSubject"],
        )
        self.assertIn(
            "exactly two natural human arms",
            navratri_days[1]["visualSubject"],
        )
        self.assertIn(
            "no crown, no royal throne, no mount",
            navratri_days[1]["visualSubject"],
        )
        self.assertNotIn(
            "navratri-day-1-shailaputri-pratap-singh-family",
            presets,
        )
        self.assertNotIn(
            "navratri-day-1-shailaputri-lets-jam2gether",
            presets,
        )
        self.assertEqual(
            navratri_days[2]["sponsors"],
            [
                {"name": "Shivam Goel • Nikita Khandelwal • Viaan Goel"},
            ],
        )
        self.assertIn(
            "Do not invent or add a family name",
            navratri_days[2]["visualSubject"],
        )
        self.assertEqual(navratri_days[2]["occurrence"]["startTime"], "16:30")
        self.assertEqual(
            navratri_days[2]["schedule"][0],
            {
                "date": "",
                "startTime": "16:30",
                "endTime": "18:00",
                "title": "Shri Sundarkand Path",
                "section": "Regular Tuesday Program",
                "devotion": "",
                "description": "Every Tuesday",
            },
        )
        self.assertTrue(
            all(
                item["section"] == "Navratri Program"
                for item in navratri_days[2]["schedule"][1:]
            )
        )
        self.assertIn(
            "Clearly separate the regular Tuesday program",
            navratri_days[2]["visualSubject"],
        )
        self.assertIn(
            "polished traditional devotional-calendar portrait",
            navratri_days[2]["visualSubject"],
        )
        self.assertEqual(navratri_days[2]["schedule"][1]["devotion"], "")
        self.assertIn(
            "Do not show any Devotion label",
            navratri_days[2]["visualSubject"],
        )
        self.assertEqual(
            navratri_days[3]["sponsors"],
            [{"name": "Anika & Lalit Jaysingh"}],
        )
        self.assertEqual(
            navratri_days[4]["sponsors"],
            [{"name": "Mr. Tarun Punchi, Mrs. Surbhi Punchi & Family"}],
        )
        self.assertEqual(
            navratri_days[5]["sponsorship"]["heading"],
            "Sponsored equally by",
        )
        self.assertEqual(
            navratri_days[5]["sponsors"],
            [
                {"name": "Sudha Mahajan • Rahul Gupta"},
                {
                    "name": "Vinod Seth • Rohit Seth • Sumi Seth • Shagun Seth • "
                    "Shubh Seth"
                },
                {
                    "name": "Rohit Raj • Manisha Raj • Ishaani Raj • Ishika Raj"
                },
            ],
        )
        self.assertIn(
            "three visually balanced panels",
            navratri_days[5]["visualSubject"],
        )
        self.assertEqual(
            navratri_days[6]["sponsors"],
            [{"name": "Shikha Poddar"}],
        )
        self.assertIn(
            "Maa Durga as the single central divine figure",
            navratri_days[6]["visualSubject"],
        )
        self.assertIn(
            "do not depict Maa Kalaratri's dark form or donkey mount",
            navratri_days[6]["visualSubject"],
        )
        self.assertEqual(
            navratri_days[7]["sponsors"],
            [
                {"name": "Mr. Harsha Kalra, Mrs. Poonam Kalra & Family"},
                {"name": "Mr. Apoorv Shrivastava, Mrs. Deepali Shrivastava & Family"},
                {"name": "Mr. Bhupendra Narayan Singh, Mrs. Seema Singh & Family"},
            ],
        )
        self.assertEqual(
            navratri_days[8]["sponsorship"]["heading"],
            "Sponsored equally by",
        )
        self.assertEqual(
            navratri_days[8]["sponsors"],
            [
                {"name": "Mr. Somil Uppal • Mrs. Shefali Uppal • Aarsi Uppal"},
                {
                    "name": "Mr. Jay Shah • Mrs. Sonali Shah • Yuvraj Shah"
                },
            ],
        )
        self.assertIn(
            "two equal-width, visually balanced panels",
            navratri_days[8]["visualSubject"],
        )
        day_9_contacts = [
            {"type": "Phone", "label": "Temple", "value": "425-766-3352"},
            {
                "type": "Phone",
                "label": "Acharya Pandit Santosh Tripathi Ji",
                "value": "+1 (425) 429-0177",
            },
            {
                "type": "Phone",
                "label": "Acharya Pandit Manoj Tripathi Ji",
                "value": "+1 (425) 389-5835",
            },
            {"type": "Website", "label": "Website", "value": "www.rhtcc.org"},
            {
                "type": "Email",
                "label": "Email",
                "value": "rhtccinfo@gmail.com",
            },
        ]
        self.assertEqual(navratri_days[8]["contacts"], day_9_contacts)
        day_9_variants = [
            (
                "navratri-day-9-siddhidatri-jay-shah-group",
                [{"name": "Jay Shah • Sonali Shah • Yuvraj Shah"}],
            ),
            (
                "navratri-day-9-siddhidatri-somil-uppal-group",
                [{"name": "Somil Uppal • Shefali Uppal • Aarsi Uppal"}],
            ),
        ]
        for preset_id, sponsor_group in day_9_variants:
            variant = presets[preset_id]
            self.assertEqual(variant["sponsors"], sponsor_group)
            self.assertEqual(variant["contacts"], day_9_contacts)
            self.assertEqual(variant["occurrence"], navratri_days[8]["occurrence"])
            self.assertEqual(variant["schedule"], navratri_days[8]["schedule"])
            self.assertEqual(variant["palette"], navratri_days[8]["palette"])
            self.assertEqual(variant["layout"], navratri_days[8]["layout"])
        for profile in navratri_days[2:]:
            self.assertEqual(profile["contacts"], day_9_contacts)
        self.assertEqual(
            presets["navratri-day-5-skandamata-manish-anika"]["contacts"],
            day_9_contacts,
        )
        self.assertEqual(
            [profile["footer"] for profile in navratri_days],
            [
                "Strength • Stability • Auspicious Beginnings",
                "Devotion • Discipline • Spiritual Growth",
                "Courage • Protection • Inner Peace",
                "Divine Energy • Health • Creation",
                "Motherly Compassion • Protection • Nurturing Wisdom",
                "Courage • Dharma • Victory over Injustice",
                "Fearlessness • Protection • Removal of Negativity",
                "Purity • Peace • Divine Grace",
                "Spiritual Attainment • Fulfillment • Completion",
            ],
        )
        for index, profile in enumerate(navratri_days, 1):
            self.assertEqual(profile["flyerType"], "event")
            self.assertEqual(profile["sponsorship"]["mode"], "named")
            self.assertIn("Shardiya Navratri", profile["event"]["subtitle"])
            self.assertNotIn("Chaitra", str(profile))
            sponsor_names = " ".join(item["name"] for item in profile["sponsors"])
            if index not in (2, 5, 8, 9):
                self.assertNotRegex(sponsor_names, r"\b(?:Mr|Mrs|Ms)\.")
            navratri_schedule = [
                row for row in profile["schedule"]
                if row.get("section") != "Regular Tuesday Program"
            ]
            self.assertEqual(
                [(row["startTime"], row["title"]) for row in navratri_schedule[:2]],
                [("18:00", "Puja"), ("18:30", "Mata ki Chawki")],
            )
            self.assertEqual(profile["schedule"][-1]["title"], "Aarti & Mahaprasad")
            self.assertEqual(profile["schedule"][-1]["startTime"], "20:00")
            self.assertIn(profile["event"]["title"], profile["visualSubject"])
            self.assertIn(f"Day {index}", profile["visualSubject"])
        for profile in navratri_days[:7]:
            self.assertNotIn("Kanjak Puja", [row["title"] for row in profile["schedule"]])
        for profile in navratri_days[7:]:
            self.assertIn(
                ("19:00", "Kanjak Puja"),
                [(row["startTime"], row["title"]) for row in profile["schedule"]],
            )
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
            ("Wednesday", "2026-10-28"),
        )
        self.assertEqual(
            [
                (item["startTime"], item["endTime"], item["title"])
                for item in karwa_chauth["schedule"]
            ],
            [
                ("15:00", "16:00", "Puja & Katha — Slot 1"),
                ("16:00", "17:00", "Puja & Katha — Slot 2"),
                ("18:00", "19:00", "Puja & Katha — Slot 3"),
                ("19:00", "20:00", "Puja & Katha — Slot 4"),
            ],
        )
        self.assertEqual(
            karwa_chauth["highlights"],
            [
                {
                    "label": "Moonrise",
                    "value": "7:24 PM — Chandra Darshan & Arghya / चंद्र दर्शन एवं अर्घ्य",
                }
            ],
        )
        self.assertEqual(
            karwa_chauth["registration"],
            {
                "enabled": True,
                "heading": "Book your spot",
                "url": "https://forms.gle/L2atxLrQqc2JRT2L9",
                "details": "Scan the QR code to book your spot for the Samuhik Karwa Chauth Puja.",
            },
        )
        self.assertEqual(karwa_chauth["registrationFees"], [])
        self.assertEqual(karwa_chauth["sponsorship"]["mode"], "none")
        self.assertEqual(
            karwa_chauth["contacts"],
            [
                {"type": "Phone", "label": "Phone", "value": "425-766-3352"},
                {"type": "Website", "label": "Website", "value": "www.rhtcc.org"},
                {
                    "type": "Email",
                    "label": "Email",
                    "value": "rhtccinfo@gmail.com",
                },
                {
                    "type": "Phone",
                    "label": "Acharya Pandit Santosh Tripathi Ji",
                    "value": "+1 (425) 429-0177",
                },
                {
                    "type": "Phone",
                    "label": "Acharya Pandit Manoj Tripathi Ji",
                    "value": "+1 (425) 389-5835",
                },
            ],
        )
        self.assertEqual(karwa_chauth["callsToAction"], [])
        self.assertEqual(
            karwa_chauth["footer"],
            "Join us for Samuhik Karwa Chauth Puja & Katha and seek the divine blessings "
            "of Maa Parvati and Lord Shiva for marital harmony, longevity, and prosperity.",
        )
        self.assertIn("richly festive Karwa Chauth invitation", karwa_chauth["visualSubject"])
        self.assertIn("eight to ten distinct Indian married women", karwa_chauth["visualSubject"])
        self.assertIn("one complete, clearly readable circle", karwa_chauth["visualSubject"])
        self.assertIn("rotating and passing decorated puja thalis clockwise", karwa_chauth["visualSubject"])
        self.assertIn("Lord Shiva, Maa Parvati, and Lord Ganesha", karwa_chauth["visualSubject"])
        self.assertIn("exactly four aligned session rows", karwa_chauth["visualSubject"])
        self.assertIn("moon must be centered inside the channi's circular opening", karwa_chauth["visualSubject"])
        self.assertIn("at least 18% of the full flyer width", karwa_chauth["visualSubject"])
        self.assertIn("Moonrise: 7:24 PM", karwa_chauth["visualSubject"])
        self.assertIn("one mandatory, perfectly plain, solid-white square", karwa_chauth["visualSubject"])
        self.assertIn("Acharya Pandit Santosh Tripathi Ji", karwa_chauth["visualSubject"])
        self.assertIn("Acharya Pandit Manoj Tripathi Ji", karwa_chauth["visualSubject"])
        self.assertIn("Do not show the removed phrase", karwa_chauth["visualSubject"])
        self.assertIn("Do not include any sponsorship call", karwa_chauth["visualSubject"])
        self.assertEqual(karwa_chauth["palette"], "sandalwood")
        self.assertEqual(karwa_chauth["layout"], "hero-top")
        self.assertIn("diwali-mahotsav", presets)
        skandamata_variant = presets["navratri-day-5-skandamata-manish-anika"]
        self.assertEqual(
            skandamata_variant["sponsors"],
            [{"name": "Mr. Manish Kumar, Mrs. Anika Sinha & Family"}],
        )
        self.assertEqual(
            skandamata_variant["occurrence"],
            presets["navratri-day-5-skandamata"]["occurrence"],
        )
        self.assertEqual(
            skandamata_variant["schedule"],
            presets["navratri-day-5-skandamata"]["schedule"],
        )
        self.assertEqual(
            skandamata_variant["palette"],
            presets["navratri-day-5-skandamata"]["palette"],
        )
        self.assertEqual(
            skandamata_variant["layout"],
            presets["navratri-day-5-skandamata"]["layout"],
        )
        skandamata_combined = presets["navratri-day-5-skandamata-combined"]
        self.assertEqual(
            skandamata_combined["sponsorship"]["heading"],
            "Sponsored equally by",
        )
        self.assertEqual(
            skandamata_combined["sponsors"],
            [
                {"name": "Mr. Manish Kumar, Mrs. Anika Sinha & Family"},
                {"name": "Mr. Tarun Punchi, Mrs. Surbhi Punchi & Family"},
            ],
        )
        self.assertEqual(
            skandamata_combined["contacts"],
            day_9_contacts,
        )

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

    @patch("app.generate_flyer")
    def test_fresh_generation_bypasses_matching_cache(self, generate_artwork):
        prompt_hash = "d" * 64
        generate_artwork.return_value = {
            "imageDataUrl": "data:image/png;base64,aW1hZ2U=",
            "promptHash": prompt_hash,
            "model": "test-model",
            "quality": "high",
        }

        with patch.dict(os.environ, {"OPENAI_API_KEY": "test-secret"}):
            response = self.client.post(
                "/api/generate-flyer?fresh=1",
                json={
                    "content": {
                        "event": {"title": "Fresh flyer"},
                        "occurrence": {"startDate": "2026-10-24"},
                    },
                    "palette": "kumkum-marigold",
                    "layout": "schedule-first",
                },
            )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(generate_artwork.call_args.kwargs["force"])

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
        self.assertEqual(result.json["errorCode"], "rate_limit_exceeded")
        self.assertTrue(result.json["retryable"])

    @patch("app.generate_flyer")
    def test_generate_reports_exhausted_api_quota(self, generate_artwork):
        request = httpx2.Request("POST", "https://api.openai.com/v1/images/edits")
        response = httpx2.Response(429, request=request)
        for code in ("insufficient_quota", "billing_hard_limit_reached", "credit_balance_exhausted"):
            with self.subTest(code=code):
                generate_artwork.side_effect = RateLimitError(
                    "Quota exceeded",
                    response=response,
                    body={
                        "error": {
                            "message": "You have no credits remaining.",
                            "type": "insufficient_quota",
                            "code": code,
                        }
                    },
                )
                with patch.dict(os.environ, {"OPENAI_API_KEY": "test-secret"}):
                    result = self.client.post("/api/generate-flyer", json={})
                self.assertEqual(result.status_code, 429)
                self.assertEqual(result.json["errorCode"], code)
                self.assertFalse(result.json["retryable"])
                self.assertNotIn("Retry-After", result.headers)
                self.assertNotIn("retryAfterSeconds", result.json)
                self.assertIn("credit balance", result.json["error"])

    def test_batch_does_not_retry_exhausted_credit_balance(self):
        request = httpx2.Request("POST", "https://api.openai.com/v1/images/edits")
        error = RateLimitError(
            "You have no credits remaining.",
            response=httpx2.Response(429, request=request),
            body={"error": {"code": "credit_balance_exhausted", "type": "insufficient_quota"}},
        )
        with patch("scripts.generate_navratri_batch.generate_flyer", side_effect=error) as generate_artwork, patch(
            "scripts.generate_navratri_batch.time.sleep"
        ) as sleep:
            with self.assertRaises(RateLimitError):
                generate_with_backoff({}, Mock(), Path("."), max_retries=1, fallback_delay=1)
        generate_artwork.assert_called_once()
        sleep.assert_not_called()


if __name__ == "__main__":
    unittest.main()
