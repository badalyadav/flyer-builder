from __future__ import annotations

import argparse
import shutil
import sys
import time
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from openai import OpenAI, RateLimitError

ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR))

from flyer_catalog import load_flyer_catalog
from flyer_service import NON_RETRYABLE_QUOTA_CODES, compile_prompt, generate_flyer

DEITIES = (
    "shailaputri",
    "brahmacharini",
    "chandraghanta",
    "kushmanda",
    "skandamata",
    "katyayani",
    "kalaratri",
    "mahagauri",
    "siddhidatri",
)


def build_payload(preset: dict[str, Any], organization: dict[str, Any]) -> dict[str, Any]:
    preset_sponsorship = preset.get("sponsorship", {})
    sponsorship = {
        **organization["sponsorship"],
        **preset_sponsorship,
        "mode": preset_sponsorship.get("mode")
        or organization["sponsorship"].get("mode")
        or "open",
    }
    contacts = preset.get("contacts", organization["contacts"])
    if sponsorship["mode"] == "open":
        contacts = [
            contact
            for contact in contacts
            if "phone" not in f"{contact.get('type', '')} {contact.get('label', '')}".casefold()
        ]
    content = {
        "organizers": organization["organizers"],
        "event": preset["event"],
        "occurrence": preset["occurrence"],
        "venue": preset.get("venue", organization["venue"]),
        "schedule": preset["schedule"],
        "dayDetails": preset.get("dayDetails", []),
        "eventFeatures": preset.get("eventFeatures", []),
        "registration": preset.get("registration", {}),
        "registrationFees": preset.get("registrationFees", []),
        "vendorRegistration": preset.get("vendorRegistration", {}),
        "vendors": preset.get("vendors", []),
        "activities": preset.get("activities", []),
        "highlights": preset.get("highlights", []),
        "sponsorship": sponsorship,
        "sponsors": preset.get("sponsors", [{"name": ""}]),
        "contacts": contacts,
        "callsToAction": preset.get("callsToAction", []),
        "footer": preset.get("footer", ""),
        "includeDetailsInFooter": bool(preset.get("includeDetailsInFooter")),
        "contactsInFootnote": bool(preset.get("contactsInFootnote")),
        "organicComposition": bool(preset.get("organicComposition")),
        "qrCodeScale": preset.get("qrCodeScale", 1),
        "organizerLogoScale": preset.get("organizerLogoScale", 1),
    }
    return {
        "content": content,
        "flyerType": preset["flyerType"],
        "visualSubject": preset["visualSubject"],
        "palette": preset["palette"],
        "layout": preset["layout"],
        "outputSize": preset.get("outputSize", "standard"),
        "includeLogo": True,
    }


def rate_limit_code(error: RateLimitError) -> str | None:
    details = error.body.get("error", {}) if isinstance(error.body, dict) else {}
    return details.get("code") or error.code


def retry_delay(error: RateLimitError, fallback: int) -> int:
    if error.response is None:
        return fallback
    value = error.response.headers.get("retry-after", "")
    return int(value) if value.isdigit() else fallback


def generate_with_backoff(
    payload: dict[str, Any],
    client: OpenAI,
    cache_dir: Path,
    max_retries: int,
    fallback_delay: int,
) -> dict[str, Any]:
    for attempt in range(max_retries + 1):
        try:
            return generate_flyer(payload, client, cache_dir)
        except RateLimitError as error:
            code = rate_limit_code(error)
            if code in NON_RETRYABLE_QUOTA_CODES or attempt == max_retries:
                raise
            delay = retry_delay(error, fallback_delay)
            print(f"  Rate limited; retrying in {delay} seconds ({attempt + 1}/{max_retries})", flush=True)
            time.sleep(delay)
    raise RuntimeError("Rate-limit retry loop ended unexpectedly.")


def output_name(day: int, preset: dict[str, Any]) -> str:
    deity = DEITIES[day - 1]
    return f"navratri-day-{day}-{deity}-{preset['palette']}.png"


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate one cached flyer for each 2026 Navratri day preset.")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=ROOT_DIR / "generated-flyers" / "navratri-2026",
    )
    parser.add_argument("--max-rate-limit-retries", type=int, default=6)
    parser.add_argument("--retry-delay", type=int, default=120)
    args = parser.parse_args()

    if args.max_rate_limit_retries < 0:
        parser.error("--max-rate-limit-retries must be zero or greater")
    if args.retry_delay < 1:
        parser.error("--retry-delay must be at least one second")

    load_dotenv(ROOT_DIR / ".env")
    catalog = load_flyer_catalog()
    presets = {preset["id"]: preset for preset in catalog["presets"]}
    cache_dir = ROOT_DIR / ".generated_cache"
    args.output_dir.mkdir(parents=True, exist_ok=True)
    client = OpenAI(max_retries=0)

    completed = 0
    for day, deity in enumerate(DEITIES, 1):
        preset = presets[f"navratri-day-{day}-{deity}"]
        payload = build_payload(preset, catalog["organization"])
        compiled = compile_prompt(payload)
        destination = args.output_dir / output_name(day, preset)
        cache_path = cache_dir / f"{compiled['promptHash']}.png"

        if destination.is_file():
            print(f"Day {day}: already exported to {destination}", flush=True)
            completed += 1
            continue

        sponsors = ", ".join(
            sponsor["name"] for sponsor in preset.get("sponsors", []) if sponsor.get("name")
        ) or "no named sponsor"
        print(
            f"Day {day}: {preset['event']['title']} | {preset['palette']} | {sponsors}",
            flush=True,
        )
        try:
            result = generate_with_backoff(
                payload,
                client,
                cache_dir,
                args.max_rate_limit_retries,
                args.retry_delay,
            )
        except RateLimitError as error:
            code = rate_limit_code(error) or "rate_limit_exceeded"
            print(f"Day {day}: stopped by OpenAI ({code}).", file=sys.stderr, flush=True)
            return 2

        if not cache_path.is_file():
            raise RuntimeError(f"Generated cache file is missing: {cache_path}")
        shutil.copy2(cache_path, destination)
        print(f"  {'Reused cache' if result['cached'] else 'Generated'}: {destination}", flush=True)
        completed += 1

    print(f"Completed {completed}/9 Navratri flyers in {args.output_dir}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
