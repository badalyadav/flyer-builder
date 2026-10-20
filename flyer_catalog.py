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
        if preset["flyerType"] not in {"event", "recurring", "multi-day", "information"}:
            raise CatalogError(f"{path.name} has an unsupported flyerType.")
        if "outputSize" in preset and (
            not isinstance(preset["outputSize"], str) or preset["outputSize"] not in {"standard", "large"}
        ):
            raise CatalogError(f"{path.name} outputSize must be standard or large.")
        samples = preset.get("generationSamples")
        if samples is not None and (
            not isinstance(samples, list)
            or len(samples) != 6
            or any(
                not isinstance(sample, dict)
                or not isinstance(sample.get("palette"), str)
                or not sample["palette"]
                or sample.get("layout") not in {"balanced", "hero-top", "hero-left", "centered", "schedule-first"}
                for sample in samples
            )
        ):
            raise CatalogError(f"{path.name} generationSamples must define six palette/layout combinations.")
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


def _apply_preset_overrides(
    presets: list[dict[str, Any]],
    overrides: object,
) -> list[dict[str, Any]]:
    if overrides is None:
        return presets
    if not isinstance(overrides, list):
        raise CatalogError("Flyer catalog presetOverrides must be a list.")
    updated = []
    for preset in presets:
        merged = preset
        for rule in overrides:
            if not isinstance(rule, dict):
                raise CatalogError("Each preset override must be an object.")
            prefixes = rule.get("idPrefixes")
            values = rule.get("values")
            if (
                not isinstance(prefixes, list)
                or not all(isinstance(prefix, str) and prefix for prefix in prefixes)
                or not isinstance(values, dict)
            ):
                raise CatalogError(
                    "Each preset override must define idPrefixes and values."
                )
            if any(preset["id"].startswith(prefix) for prefix in prefixes):
                merged = {**merged, **values}
        updated.append(merged)
    return updated


def load_flyer_catalog() -> dict[str, Any]:
    catalog = _load_configuration()
    preset_overrides = catalog.pop("presetOverrides", None)
    presets = _apply_preset_overrides(_load_presets(), preset_overrides)
    if catalog["defaultPresetId"] not in {preset["id"] for preset in presets}:
        raise CatalogError("The default flyer preset does not exist.")
    return {**catalog, "presets": presets}
