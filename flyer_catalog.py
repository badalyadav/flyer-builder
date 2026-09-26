from __future__ import annotations

import json
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent
DATA_DIR = ROOT_DIR / "data"
CATALOG_PATH = DATA_DIR / "flyer-catalog.json"
PRESET_DIR = DATA_DIR / "presets"

REQUIRED_CATALOG_KEYS = {"version", "defaultPresetId", "organization"}
REQUIRED_PRESET_KEYS = {
    "id",
    "name",
    "description",
    "flyerType",
    "event",
    "occurrence",
    "schedule",
    "visualSubject",
    "palette",
    "layout",
}


class CatalogError(ValueError):
    pass


def _load_configuration() -> dict[str, Any]:
    try:
        catalog = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise CatalogError(f"Could not load flyer catalog: {error}") from error
    if not isinstance(catalog, dict) or not REQUIRED_CATALOG_KEYS.issubset(catalog):
        raise CatalogError("Flyer catalog must define version, defaultPresetId, and organization.")
    return catalog


def _load_presets() -> list[dict[str, Any]]:
    presets: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for path in sorted(PRESET_DIR.glob("*.json")):
        try:
            preset = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as error:
            raise CatalogError(f"Could not load {path.name}: {error}") from error
        if not isinstance(preset, dict) or not REQUIRED_PRESET_KEYS.issubset(preset):
            raise CatalogError(f"{path.name} is missing required preset fields.")
        if preset["flyerType"] not in {"event", "recurring", "multi-day"}:
            raise CatalogError(f"{path.name} has an unsupported flyerType.")
        if preset["id"] in seen_ids:
            raise CatalogError(f"Duplicate preset id: {preset['id']}.")
        seen_ids.add(preset["id"])
        presets.append(preset)
    if not presets:
        raise CatalogError("No flyer preset JSON files were found.")
    return sorted(
        presets,
        key=lambda preset: (
            preset["occurrence"].get("startDate") or "9999-12-31",
            preset["flyerType"] == "multi-day",
            preset["name"],
        ),
    )


def load_flyer_catalog() -> dict[str, Any]:
    catalog = _load_configuration()
    presets = _load_presets()
    if catalog["defaultPresetId"] not in {preset["id"] for preset in presets}:
        raise CatalogError("The default flyer preset does not exist.")
    return {**catalog, "presets": presets}
