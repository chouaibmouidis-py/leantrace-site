#!/usr/bin/env python3
"""Backfill translations that the primary Google endpoint failed to fetch.

The main generator caches translations in scripts/translations-<lang>.json.
When the public Google endpoint answers 429 (rate limit), strings stay missing
and the localized pages keep English text. This helper finds every source
string with no cached translation, translates it through the secondary
clients5 endpoint (same Google engine, separate quota) with MyMemory as a
fallback, and stores the results in scripts/overrides-<lang>.json. The
generator prefers overrides over the cache, so reruns stay deterministic.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
import time
import urllib.parse
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
ROOT = SCRIPT_DIR.parent
sys.path.insert(0, str(SCRIPT_DIR))

import translate_pages as tp  # noqa: E402


def collect_source_strings() -> set[str]:
    strings: set[str] = set()
    temporary: dict[str, str] = {}
    for page_file, _ in tp.PAGES:
        _, collected = tp.parse_page(page_file, "en", temporary, collect_only=True)
        strings.update(collected)
    return strings


def split_chunks(text: str, limit: int = 380) -> list[str]:
    if len(text) <= limit:
        return [text]
    chunks: list[str] = []
    current = ""
    sentences = re.split(r"(?<=[.!?;])\s+", text)
    for sentence in sentences:
        while len(sentence) > limit:
            cut = sentence.rfind(" ", 1, limit)
            cut = cut if cut > 0 else limit
            chunks.append(sentence[:cut].strip())
            sentence = sentence[cut:].strip()
        if len(current) + len(sentence) + 1 > limit and current:
            chunks.append(current.strip())
            current = sentence
        else:
            current = f"{current} {sentence}".strip()
    if current.strip():
        chunks.append(current.strip())
    return [chunk for chunk in chunks if chunk]


def fetch_clients5(chunk: str, lang: str) -> str | None:
    url = (
        "https://clients5.google.com/translate_a/t"
        "?client=dict-chrome-ex"
        f"&sl=en&tl={lang}&q={urllib.parse.quote(chunk)}"
    )
    result = subprocess.run(
        ["curl", "-fsSL", "--max-time", "30", url],
        capture_output=True, text=True, timeout=45,
    )
    if result.returncode != 0:
        return None
    try:
        payload = json.loads(result.stdout)
    except json.JSONDecodeError:
        return None
    if isinstance(payload, list) and payload and isinstance(payload[0], str):
        return payload[0]
    if isinstance(payload, list) and payload and isinstance(payload[0], list):
        inner = payload[0]
        if inner and isinstance(inner[0], str):
            return inner[0]
    return None


def fetch_mymemory(chunk: str, lang: str) -> str | None:
    url = (
        "https://api.mymemory.translated.net/get"
        f"?langpair=en|{lang}&q={urllib.parse.quote(chunk)}"
    )
    result = subprocess.run(
        ["curl", "-fsSL", "--max-time", "30", url],
        capture_output=True, text=True, timeout=45,
    )
    if result.returncode != 0:
        return None
    try:
        payload = json.loads(result.stdout)
    except json.JSONDecodeError:
        return None
    text_value = (payload.get("responseData") or {}).get("translatedText")
    return text_value if isinstance(text_value, str) and text_value.strip() else None


def translate_string(text: str, lang: str) -> str | None:
    pieces = []
    for chunk in split_chunks(text):
        translated = None
        for fetch in (fetch_clients5, fetch_mymemory):
            translated = fetch(chunk, lang)
            if translated and translated.strip() and "MYMEMORY WARNING" not in translated:
                break
            translated = None
        if not translated:
            return None
        pieces.append(translated.strip())
        time.sleep(0.15)
    return " ".join(pieces)


def main() -> None:
    source_strings = collect_source_strings()
    manual_keys = set(tp.MANUAL_TRANSLATIONS)
    for lang in ("fr", "ar"):
        cache_path = SCRIPT_DIR / f"translations-{lang}.json"
        cache = json.loads(cache_path.read_text(encoding="utf-8")) if cache_path.exists() else {}
        overrides_path = SCRIPT_DIR / f"overrides-{lang}.json"
        overrides = json.loads(overrides_path.read_text(encoding="utf-8")) if overrides_path.exists() else {}
        covered = set(cache) | manual_keys
        missing = sorted(
            value for value in source_strings
            if value not in covered and value not in overrides
        )
        print(f"{lang}: {len(missing)} strings to backfill")
        failures = []
        for value in missing:
            translated = translate_string(value, lang)
            if translated:
                overrides[value] = translated
            else:
                failures.append(value)
            time.sleep(0.1)
        overrides_path.write_text(
            json.dumps(overrides, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        print(f"{lang}: wrote {len(overrides)} overrides, {len(failures)} failures")
        for value in failures[:10]:
            print("  FAILED:", value[:110].replace("\n", " "))


if __name__ == "__main__":
    main()
