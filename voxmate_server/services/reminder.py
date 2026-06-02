"""
Event → DeepSeek → TTS → Cache pipeline orchestrator.
"""
import json
import hashlib
import os
import time
from datetime import datetime

from config import AUDIO_STORAGE_PATH
from services.llm_engine import event_to_reminder_text
from services.tts_engine import synthesize as tts_synthesize

CACHE_DIR = os.path.join(os.path.dirname(AUDIO_STORAGE_PATH), "cache")
CACHE_FILE = os.path.join(CACHE_DIR, "reminders.json")


def _load_cache() -> dict:
    os.makedirs(CACHE_DIR, exist_ok=True)
    if not os.path.exists(CACHE_FILE):
        return {}
    with open(CACHE_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def _save_cache(cache: dict):
    os.makedirs(CACHE_DIR, exist_ok=True)
    with open(CACHE_FILE, "w", encoding="utf-8") as f:
        json.dump(cache, f, ensure_ascii=False, indent=2)


def _event_time(event: dict) -> str:
    """Normalize time field: iOS sends 'start_time', others may send 'time'."""
    return event.get("time") or event.get("start_time") or ""


def _cache_key(event: dict) -> str:
    raw = f'{event["title"]}|{_event_time(event)}|{event.get("type", "")}'
    return hashlib.md5(raw.encode()).hexdigest()[:16]


def generate_reminder(event: dict, force: bool = False) -> dict:
    """
    Generate a reminder audio for a single event.

    Returns: {"event_id": ..., "text": ..., "audio_url": ..., "cached": bool}
    """
    cache = _load_cache()
    key = _cache_key(event)

    if not force and key in cache:
        entry = cache[key]
        audio_url = entry.get("audio_url", "")
        if audio_url:
            audio_path = os.path.join(AUDIO_STORAGE_PATH, os.path.basename(audio_url))
            if os.path.exists(audio_path):
                return {**entry, "cached": True}
        # Cached entry is broken (empty URL or deleted file) — remove it
        cache.pop(key, None)
        _save_cache(cache)

    # Step 1: DeepSeek → reminder text
    event_time = _event_time(event)
    text = event_to_reminder_text(
        title=event["title"],
        start_time=event_time,
        event_type=event.get("type", ""),
    )

    # Step 2: TTS → audio (skip if text is empty)
    audio_url = ""
    if text.strip():
        try:
            audio_url = tts_synthesize(text)
        except Exception as e:
            # TTS failed but we keep the text — return partial result
            return {
                "event_id": event.get("id", key),
                "event_title": event["title"],
                "event_time": event_time,
                "text": text,
                "audio_url": "",
                "cached": False,
                "error": f"TTS: {e}",
            }

    # Step 3: Save to cache (only if we have audio)
    entry = {
        "event_id": event.get("id", key),
        "event_title": event["title"],
        "event_time": event_time,
        "text": text,
        "audio_url": audio_url,
        "generated_at": datetime.now().isoformat(),
    }
    if audio_url:
        cache[key] = entry
        _save_cache(cache)

    return {**entry, "cached": False}


def generate_reminders(events: list[dict], force: bool = False) -> list[dict]:
    """Batch generate reminders for multiple events."""
    results = []
    for event in events:
        try:
            result = generate_reminder(event, force=force)
            results.append(result)
        except Exception as e:
            results.append(
                {
                    "event_id": event.get("id", ""),
                    "event_title": event["title"],
                    "event_time": _event_time(event),
                    "text": "",
                    "audio_url": "",
                    "cached": False,
                    "error": f"Pipeline: {e}",
                }
            )
    return results
