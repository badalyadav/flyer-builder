from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent
DATA_DIR = ROOT_DIR / "data"
CATALOG_PATH = DATA_DIR / "flyer-catalog.json"
CALENDAR_PATTERN = "calendar-events-*.csv"

REQUIRED_CATALOG_KEYS = {"organization", "flyerTypes", "programs"}
REQUIRED_CALENDAR_COLUMNS = {"date", "id", "title", "category", "type_label"}


class CatalogError(ValueError):
    pass


def _load_configuration() -> dict[str, Any]:
    try:
        catalog = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise CatalogError(f"Could not load flyer catalog: {error}") from error
    if not isinstance(catalog, dict) or not REQUIRED_CATALOG_KEYS.issubset(catalog):
        raise CatalogError("Flyer catalog must define organization, flyerTypes, and programs.")
    return catalog


def _load_calendar_events() -> list[dict[str, Any]]:
    events: list[dict[str, Any]] = []
    for path in sorted(DATA_DIR.glob(CALENDAR_PATTERN)):
        try:
            with path.open("r", encoding="utf-8-sig", newline="") as stream:
                reader = csv.DictReader(stream)
                if not reader.fieldnames or not REQUIRED_CALENDAR_COLUMNS.issubset(reader.fieldnames):
                    raise CatalogError(f"{path.name} is missing required calendar columns.")
                for row in reader:
                    if row.get("published", "true").strip().lower() == "false":
                        continue
                    events.append(
                        {
                            "id": row["id"].strip(),
                            "date": row["date"].strip(),
                            "title": row["title"].strip(),
                            "category": row["category"].strip(),
                            "typeLabel": row["type_label"].strip(),
                            "tithi": row.get("tithi", "").strip(),
                            "description": row.get("description", "").strip(),
                            "featured": row.get("featured", "").strip().lower() == "true",
                            "scheduleStatus": row.get("schedule_status", "").strip(),
                            "scheduleMessage": row.get("schedule_message", "").strip(),
                        }
                    )
        except OSError as error:
            raise CatalogError(f"Could not load {path.name}: {error}") from error
    return sorted(events, key=lambda event: (event["date"], event["title"]))


def load_flyer_catalog() -> dict[str, Any]:
    catalog = _load_configuration()
    return {**catalog, "calendarEvents": _load_calendar_events()}
