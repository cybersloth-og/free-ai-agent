#!/usr/bin/env python3
"""
model_router.py – Hermes skill that redirects a request to the appropriate
NIM / LLM endpoint based on a tag embedded in the user message.

Usage (from Hermes CLI):
    hermes ask --image https://example.com/img.png "Read the text"
    hermes ask "Explain 6G"
    hermes ask --code-gen "write a python function that sorts a list"

The skill:
  1. Parses the user prompt for a known tag:  --tag-name  or  #tag-name
  2. Looks up the tag in model_map.json
  3. If found, forwards the request (including any attached media) to the
       chosen model endpoint, injecting the `model` field in the payload.
  4. If not found, simply uses the environment variable DEFAULT_MODEL.
"""

import os
import json
import re
import sys
import requests
from pathlib import Path

# ----------------------------------------------------------------------
# Configuration
# ----------------------------------------------------------------------
BASE_DIR = Path(__file__).parent                # ~/.hermes/skills/model-router
MODEL_MAP_PATH = BASE_DIR / "model_map.json"
DEFAULT_MODEL = os.getenv("DEFAULT_MODEL", "nvidia/nemotron-3.5-lightning-30b-a3b")

with MODEL_MAP_PATH.open() as f:
    MODEL_MAP = json.load(f)


# ----------------------------------------------------------------------
# Helper: extract a tag from the user message
# ----------------------------------------------------------------------
def extract_tag(user_msg: str) -> str | None:
    """
    Look for a tag like --text-chat or #image-ocr anywhere in the message.
    Returns the tag name without the prefix, or None.
    """
    m = re.search(r"(?:--|#)([\w-]+)", user_msg, flags=re.I)
    if m:
        return m.group(1).lower()
    return None


# ----------------------------------------------------------------------
# Helper: build the payload for the chosen model
# ----------------------------------------------------------------------
def build_payload(tag: str, user_msg: str, media_path: str | None = None) -> tuple[dict, str]:
    """
    Return a dict that can be posted to the NIM / LLM endpoint.
    The exact shape depends on the provider; here we support the generic
    OpenAI‑compatible chat‑completions API that NIM implements.
    """
    model_name = MODEL_MAP.get(tag, DEFAULT_MODEL)

    # Base chat payload
    payload = {
        "model": model_name,
        "messages": [{"role": "user", "content": user_msg}],
        "temperature": 0.2,
        "max_tokens": 512,
    }

    # If the user attached an image (path or URL) and the tag is an vision tag,
    # add the image part.  NIM vision endpoints accept a "images" list of URLs or
    # base64‑encoded strings.  For simplicity we just forward the raw path/URL.
    if media_path and tag in ("image-ocr", "image-caption"):
        payload["images"] = [media_path]   # NIM will fetch/display it

    return payload, model_name


# ----------------------------------------------------------------------
# Core: call the selected model endpoint
# ----------------------------------------------------------------------
def call_model(payload: dict) -> str:
    """POST to a generic NIM chat endpoint. Adjust the URL if your NIM is hosted differently."""
    api_url = os.getenv("NIM_API_URL", "https://integrate.api.nvidia.com/v1/chat/completions")
    headers = {
        "Authorization": f"Bearer {os.getenv('NIM_API_KEY', '')}",
        "Content-Type": "application/json",
    }
    try:
        resp = requests.post(api_url, headers=headers, json=payload, timeout=30)
        resp.raise_for_status()
        data = resp.json()
        # Return the assistant message content (first choice)
        return data["choices"][0]["message"]["content"]
    except Exception as e:
        return f"⚠️ Model call failed: {e}"


# ----------------------------------------------------------------------
# Skill entry point – Hermes calls this function with (user_msg, media_path)
# ----------------------------------------------------------------------
def run(user_msg: str, media_path: str | None = None) -> str:
    """
    Hermes invokes the skill as `skill_run(user_msg, media_path)`.
    media_path is None when there is no attached file/image.
    """
    tag = extract_tag(user_msg)

    # If we have a known tag, route to the mapped model; otherwise use default.
    if tag and tag in MODEL_MAP:
        payload, model_name = build_payload(tag, user_msg, media_path)
        result = call_model(payload)
        # OPTIONAL: prepend which model was used – handy for debugging.
        return f"(model {model_name}) {result}"
    else:
        # Fallback – just call DEFAULT_MODEL with the original prompt.
        fallback_payload = {
            "model": DEFAULT_MODEL,
            "messages": [{"role": "user", "content": user_msg}],
            "temperature": 0.2,
            "max_tokens": 512,
        }
        return call_model(fallback_payload)


# ----------------------------------------------------------------------
# When run directly (e.g., for testing) – prints the result to stdout
# ----------------------------------------------------------------------
if __name__ == "__main__":
    import sys
    msg = " ".join(sys.argv[1:])
    # Detect if a tag prefix is present
    tag = extract_tag(msg)
    media = None
    if tag in ("image-ocr", "image-caption"):
        # Anything after the tag that looks like a URL or file path is treated as media
        parts = msg.split()
        media = parts[-1] if parts else None
        msg = " ".join(parts[:-1]) if media else msg
    print(run(msg, media))