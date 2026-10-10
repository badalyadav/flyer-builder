from __future__ import annotations

import os
import re
import unicodedata
from io import BytesIO
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask, abort, jsonify, render_template, request, send_file, send_from_directory, url_for
from openai import APIConnectionError, BadRequestError, OpenAI, OpenAIError, RateLimitError
from werkzeug.exceptions import BadRequest, RequestEntityTooLarge, UnsupportedMediaType

from flyer_catalog import CatalogError, load_flyer_catalog
from flyer_service import (
    MODEL,
    OUTPUT_SIZES,
    PROMPT_VERSION,
    QUALITY,
    SIZE,
    ValidationError,
    compile_prompt,
    create_qr_image,
    generate_flyer,
)

load_dotenv()

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 32 * 1024
CACHE_DIR = Path(__file__).resolve().parent / ".generated_cache"
PROMPT_HASH_PATTERN = re.compile(r"[0-9a-f]{64}")
DOWNLOAD_NAME_PATTERN = re.compile(r"[\w-]{1,180}")
NON_RETRYABLE_QUOTA_CODES = {"billing_hard_limit_reached", "insufficient_quota"}


def _filename_part(value: object, fallback: str) -> str:
    if not isinstance(value, str):
        return fallback
    normalized = unicodedata.normalize("NFKD", value)
    without_marks = "".join(character for character in normalized if not unicodedata.combining(character))
    return re.sub(r"[\W_]+", "-", without_marks.casefold()).strip("-") or fallback


def _flyer_download_name(payload: object) -> str:
    content = payload.get("content") if isinstance(payload, dict) else None
    event = content.get("event") if isinstance(content, dict) else None
    occurrence = content.get("occurrence") if isinstance(content, dict) else None
    title = event.get("title") if isinstance(event, dict) else None
    start_date = occurrence.get("startDate") if isinstance(occurrence, dict) else None
    recurrence = occurrence.get("recurrence") if isinstance(occurrence, dict) else None
    day_label = occurrence.get("dayLabel") if isinstance(occurrence, dict) else None
    palette = payload.get("palette") if isinstance(payload, dict) else None
    layout = payload.get("layout") if isinstance(payload, dict) else None
    return "-".join(
        (
            _filename_part(start_date or recurrence or day_label, "undated"),
            _filename_part(title, "flyer"),
            _filename_part(palette, "palette"),
            _filename_part(layout, "layout"),
        )
    )


@app.get("/")
def index():
    return render_template("index.html")


@app.get("/api/health")
def health():
    return jsonify(
        localOnly=True,
        openAiConfigured=bool(os.getenv("OPENAI_API_KEY", "").strip()),
        model=MODEL,
        promptVersion=PROMPT_VERSION,
        quality=QUALITY,
        size=SIZE,
        outputSizes={key: f"{width}x{height}" for key, (width, height) in OUTPUT_SIZES.items()},
    )


@app.get("/api/flyer-catalog")
def flyer_catalog():
    try:
        return jsonify(load_flyer_catalog())
    except CatalogError as error:
        app.logger.exception("Could not load flyer catalog")
        return jsonify(error=str(error)), 500


@app.get("/api/qr-code")
def qr_code():
    try:
        image = create_qr_image(request.args.get("url", ""))
    except ValidationError as error:
        return jsonify(error=str(error)), 400
    stream = BytesIO()
    image.save(stream, format="PNG")
    stream.seek(0)
    return send_file(stream, mimetype="image/png", max_age=3600)


@app.get("/generated-flyers/<prompt_hash>.png", defaults={"download_name": None})
@app.get("/generated-flyers/<prompt_hash>/<download_name>.png")
def generated_flyer(prompt_hash: str, download_name: str | None):
    if not PROMPT_HASH_PATTERN.fullmatch(prompt_hash):
        abort(404)
    if download_name is not None and not DOWNLOAD_NAME_PATTERN.fullmatch(download_name):
        abort(404)
    return send_from_directory(
        CACHE_DIR,
        f"{prompt_hash}.png",
        download_name=f"{download_name or prompt_hash}.png",
    )


@app.post("/api/build-prompt")
def build_prompt():
    try:
        return jsonify(compile_prompt(request.get_json(silent=False)))
    except ValidationError as error:
        return jsonify(error=str(error)), 400


@app.post("/api/generate-flyer")
def generate():
    if not os.getenv("OPENAI_API_KEY", "").strip():
        return jsonify(error="Add OPENAI_API_KEY to .env and restart Flyer Studio."), 503
    try:
        payload = request.get_json(silent=False)
        result = generate_flyer(
            payload,
            OpenAI(),
            CACHE_DIR,
            force=request.args.get("fresh") == "1",
        )
        result["imageUrl"] = url_for(
            "generated_flyer",
            prompt_hash=result["promptHash"],
            download_name=_flyer_download_name(payload),
        )
        return jsonify(result)
    except ValidationError as error:
        return jsonify(error=str(error)), 400
    except BadRequestError as error:
        app.logger.exception("OpenAI rejected the image request")
        return jsonify(error=f"OpenAI rejected the image request: {error.message}"), 400
    except RateLimitError as error:
        app.logger.exception("OpenAI image rate limit reached")
        error_details = error.body.get("error", {}) if isinstance(error.body, dict) else {}
        error_code = error_details.get("code") or error.code
        if error_code in NON_RETRYABLE_QUOTA_CODES:
            return jsonify(
                error=(
                    "OpenAI API quota is unavailable. Check the API project's credit balance, "
                    "billing setup, and spending limit; waiting or replacing the key with one "
                    "from the same project will not resolve this."
                ),
                errorCode=error_code,
                retryable=False,
            ), 429
        retry_after = 60
        if error.response is not None:
            raw_retry_after = error.response.headers.get("retry-after")
            if raw_retry_after and raw_retry_after.isdigit():
                retry_after = min(max(int(raw_retry_after), 1), 120)
        response = jsonify(
            error="OpenAI's image rate limit was reached.",
            errorCode=error_code or "rate_limit_exceeded",
            retryAfterSeconds=retry_after,
            retryable=True,
        )
        response.headers["Retry-After"] = str(retry_after)
        return response, 429
    except APIConnectionError:
        app.logger.exception("Could not connect to OpenAI")
        return jsonify(error="Could not reach OpenAI. Check your internet connection and try again."), 503
    except OpenAIError:
        app.logger.exception("OpenAI artwork generation failed")
        return jsonify(error="OpenAI could not generate the artwork. Check your project access and billing."), 502
    except RuntimeError as error:
        return jsonify(error=str(error)), 502


@app.errorhandler(RequestEntityTooLarge)
def request_too_large(_: RequestEntityTooLarge):
    return jsonify(error="The request is too large."), 413


@app.errorhandler(BadRequest)
@app.errorhandler(UnsupportedMediaType)
def invalid_json(_: BadRequest | UnsupportedMediaType):
    return jsonify(error="Send a valid JSON request."), 400


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.getenv("PORT", "8787")), debug=False)
