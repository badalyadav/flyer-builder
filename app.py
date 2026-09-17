from __future__ import annotations

import os
import re
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask, abort, jsonify, render_template, request, send_from_directory, url_for
from openai import APIConnectionError, BadRequestError, OpenAI, OpenAIError, RateLimitError
from werkzeug.exceptions import BadRequest, RequestEntityTooLarge, UnsupportedMediaType

from flyer_catalog import CatalogError, load_flyer_catalog
from flyer_service import MODEL, OUTPUT_SIZES, PROMPT_VERSION, QUALITY, SIZE, ValidationError, compile_prompt, generate_flyer

load_dotenv()

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 32 * 1024
CACHE_DIR = Path(__file__).resolve().parent / ".generated_cache"
PROMPT_HASH_PATTERN = re.compile(r"[0-9a-f]{64}")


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


@app.get("/generated-flyers/<prompt_hash>.png")
def generated_flyer(prompt_hash: str):
    if not PROMPT_HASH_PATTERN.fullmatch(prompt_hash):
        abort(404)
    return send_from_directory(CACHE_DIR, f"{prompt_hash}.png")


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
        result = generate_flyer(payload, OpenAI(), CACHE_DIR)
        result["imageUrl"] = url_for("generated_flyer", prompt_hash=result["promptHash"])
        return jsonify(result)
    except ValidationError as error:
        return jsonify(error=str(error)), 400
    except BadRequestError as error:
        app.logger.exception("OpenAI rejected the image request")
        return jsonify(error=f"OpenAI rejected the image request: {error.message}"), 400
    except RateLimitError:
        app.logger.exception("OpenAI image rate limit reached")
        return jsonify(error="OpenAI's image rate limit was reached. Wait a minute and try again."), 429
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
