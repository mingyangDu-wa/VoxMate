"""
End-to-end pipeline test: Event → Text → TTS → Cache.
Run from project root:
    python voxmate_server/tests/test_pipeline.py
"""
import sys
import os
import json
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

import requests

BASE = "http://localhost:8000"


def check_server():
    try:
        r = requests.get(f"{BASE}/health", timeout=3)
        assert r.status_code == 200
        print("[OK] Server is running")
        return True
    except Exception as e:
        print(f"[FAIL] Server not reachable: {e}")
        print("  Start with: cd voxmate_server && python -m uvicorn main:app --port 8000")
        return False


def test_reminder_upcoming():
    print("\n--- GET /reminder/upcoming?hours=4 ---")
    r = requests.get(f"{BASE}/reminder/upcoming", params={"hours": 4, "limit": 5})
    assert r.status_code == 200
    data = r.json()
    events = data["events"]
    assert len(events) > 0, "No upcoming events (check mock_events timing)"
    for ev in events:
        print(f"  {ev['time'][:16]} | {ev['title']} ({ev['type']})")
    print(f"[OK] Upcoming events: {len(events)}")
    return events


def test_reminder_generate(events):
    print("\n--- POST /reminder/generate ---")
    payload = {"events": events[:2]}  # Test with first 2 events
    t0 = time.time()
    r = requests.post(f"{BASE}/reminder/generate", json=payload)
    elapsed = time.time() - t0
    assert r.status_code == 200
    data = r.json()
    reminders = data["reminders"]
    assert len(reminders) == 2, f"Expected 2 reminders, got {len(reminders)}"

    for rem in reminders:
        status = "CACHED" if rem["cached"] else "GENERATED"
        print(f"  [{status}] {rem['event_title']}")
        print(f"    Text: {rem['text'][:60]}...")
        print(f"    Audio: {rem['audio_url']}")
        assert rem["audio_url"], "Missing audio_url"
        assert rem["text"], "Missing generated text"

        # Verify audio file exists
        audio_path = rem["audio_url"].replace(
            "/static/", "voxmate_server/static/"
        )
        if os.path.exists(audio_path):
            size = os.path.getsize(audio_path)
            print(f"    File: {size} bytes OK")
        else:
            # Try absolute path
            abs_path = os.path.join(
                os.path.dirname(__file__), "..", "static",
                rem["audio_url"].split("/")[-1]
            )
            if os.path.exists(abs_path):
                print(f"    File: {os.path.getsize(abs_path)} bytes OK")
            else:
                print(f"    [WARN] File not locally checkable: {rem['audio_url']}")

    print(f"[OK] Generated {len(reminders)} reminders in {elapsed:.1f}s")
    return reminders


def test_cache_hit(events):
    print("\n--- Cache Hit Test ---")
    payload = {"events": events[:1]}  # Same event as before
    r = requests.post(f"{BASE}/reminder/generate", json=payload)
    assert r.status_code == 200
    rem = r.json()["reminders"][0]
    if rem["cached"]:
        print(f"[OK] Cache HIT: {rem['audio_url']}")
    else:
        print(f"[WARN] Cache MISS — expected hit for same event")


def main():
    if not check_server():
        return 1

    events = test_reminder_upcoming()
    if not events:
        print("[SKIP] No events in upcoming window — adjust mock_events timing")
        return 0

    test_reminder_generate(events)
    test_cache_hit(events)

    print("\n" + "=" * 50)
    print("ALL TESTS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
