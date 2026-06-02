"""End-to-end reminder flow test."""
import sys, os, time, requests

BASE = os.environ.get("VOXMATE_BASE_URL", "http://localhost:8000")

print("1. Health check")
r = requests.get(f"{BASE}/health", timeout=5)
assert r.status_code == 200
print(f"   {r.json()}")

print("\n2. Upcoming events")
r = requests.get(f"{BASE}/reminder/upcoming", params={"hours": 8}, timeout=5)
events = r.json()["events"]
print(f"   {len(events)} events")
for e in events[:5]:
    print(f"   {e['time'][:16]}  {e['title']}")

if events:
    print("\n3. Generate reminders (force=True)")
    t0 = time.time()
    r = requests.post(f"{BASE}/reminder/generate", json={
        "events": events[:2],
        "force": True,
    }, timeout=180)
    elapsed = time.time() - t0
    assert r.status_code == 200
    data = r.json()
    print(f"   Status: {r.status_code} ({elapsed:.1f}s)")
    for item in data["audios"]:
        print(f"   [{item['event_title']}] cached={item['cached']}")
        print(f"   Text: {item['text'][:60]}...")
        print(f"   Audio: {BASE}{item['audio_url']}")

    print("\n4. Cache hit test")
    t0 = time.time()
    r = requests.post(f"{BASE}/reminder/generate", json={
        "events": events[:1],
    }, timeout=30)
    elapsed = time.time() - t0
    item = r.json()["audios"][0]
    assert item["cached"], "Expected cache hit"
    print(f"   Cached: {item['cached']} ({elapsed:.1f}s)")

print("\nALL TESTS PASSED")
