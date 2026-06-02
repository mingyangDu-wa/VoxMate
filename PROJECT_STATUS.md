# VoxMate Project Status — Handoff Document

## Overview

VoxMate is a playful voice reminder assistant. It reads iPhone calendar events, converts them to affectionate Chinese reminder text via DeepSeek LLM, synthesizes speech using a cloned voice (IndexTTS V1), and delivers audio reminders to the user's partner.

**User**: Partner of the developer, iPhone 16 Pro Max, iOS 26.5
**Developer**: Windows laptop (RTX 4060 8GB) + borrows Mac for Xcode builds
**Distribution**: Xcode direct-to-device (free Apple ID, 7-day re-sign)

---

## What We've Built

### 1. Voice Cloning TTS Engine
**Works perfectly.**

- Model: IndexTTS V1 (GPT 700MB + BigVGAN 525MB)
- Location: WSL Ubuntu on Windows, `~/index-tts-checkpoints-v1/`
- Reference voice: `A01.wav` (female Chinese speaker)
- Runs as persistent HTTP server (`tts_server.py`, port 8765)
- Latency: ~2s per clip, RTF 0.7 (faster than real-time)
- API: `POST /tts` with `{"text": "...", "output_path": "..."}`
- Startup: `start_services.bat` auto-launches WSL TTS + Windows FastAPI at login

### 2. LLM Text Generation
**Works.**

- Model: DeepSeek v4-pro (via DeepSeek API)
- Converts calendar events → playful Chinese reminder text
- System prompt tuned for affectionate/playful tone
- Falls back to template if API fails (graceful degradation)
- API key: `sk-b7220d672c2243a3be3523bae0f2a796` (in `start_services.bat`)

### 3. Server (FastAPI)
**Works perfectly.**

- Location: `D:\VoxMate-Samples\voxmate_server\`
- Port: 8000
- Routes:
  - `GET /health` — health check + LLM mode indicator
  - `POST /tts/synthesize` — raw TTS
  - `POST /reminder/generate` — event list → DeepSeek → TTS → audio URLs
  - `GET /reminder/upcoming` — mock calendar events
  - `WebSocket /chat/ws` — placeholder for future chat
- CORS enabled for all origins
- Background scheduler pre-generates reminders every 3 minutes
- Audio cache: same event doesn't regenerate

### 4. iOS App (SwiftUI)
**Partially working.**

- 14 Swift files, organized as: App/Views/Services/Models
- Tab-based UI: Reminders (bell) + Chat (message)
- Settings page: configurable server URL + advance minutes
- Connection test: calls `/health` and displays status
- CalendarService: reads EventKit, sends to server, receives audio URLs
- NotificationService: requests permission, schedules notifications (not yet verified working)
- AudioPlayerView: exists but not used (replaced by inline player in list)

### 5. ngrok Tunnel
**Works.**

- Exposes localhost:8000 to internet
- URL: `https://duvet-cocoa-shiny.ngrok-free.dev`
- Command: `ngrok http 8000 --request-header-add "ngrok-skip-browser-warning: 1"`
- iOS app connects through this, no hotspot needed

---

## What's Working (Verified)

| Component | Status | Notes |
|-----------|--------|-------|
| WSL TTS Server | ✅ | Model loaded, <3s per inference |
| Windows FastAPI | ✅ | All 5 routes respond correctly |
| DeepSeek LLM | ✅ | Generates playful Chinese text |
| DeepSeek → TTS pipeline | ✅ | Full chain: event → text → audio file |
| Audio cache | ✅ | Repeated events return instantly |
| ngrok tunnel | ✅ | 200 response from curl |
| iOS app builds | ✅ | Compiles without errors |
| iOS connects to server | ✅ | "Server: ok" shown |
| iOS reads calendar | ✅ | Events displayed with titles |
| iOS shows reminder text | ✅ | DeepSeek-generated text visible |
| iOS has Play button | ✅ | Visible in latest code |
| iOS audio download | ✅ | ngrok shows 200 for WAV requests |

## What's NOT Working

### Critical: iOS audio playback — NO SOUND
- Play button visible, tap triggers download (ngrok logs 200 OK)
- But iPhone speaker produces NO sound
- Root cause UNKNOWN — AVFoundation audio session configured, AVAudioPlayer retained via @State, data downloaded successfully
- Suspects: audio format incompatibility (IndexTTS WAV vs iOS), or ngrok response body not actually being delivered to URLSession callback despite 200 status

### Critical: iOS local notifications — NEVER FIRE
- Even the test notification (5-second trigger on app launch) does NOT fire
- UNUserNotificationCenter.requestAuthorization returns granted=true
- `fireTestNotification()` creates a `UNTimeIntervalNotificationTrigger(timeInterval: 5)`
- But no notification appears, ever
- This is independent of calendar/network — a pure iOS issue
- Suspects: notification permissions not actually granted, app must be in background, iOS 26 changes, or something blocking UNUserNotificationCenter

### Cosmetic: Timezone on event times
- Fixed in code (`formatter.timeZone = TimeZone.current`) but may not be on device yet

---

## Key Technical Details

### Server Paths
- Windows: `D:\VoxMate-Samples\voxmate_server\`
- WSL: `/mnt/d/VoxMate-Samples/voxmate_server/`
- Reference audio: `voxmate_server/models/index_tts/reference.wav`

### TTS Architecture
- WSL Python server (`tts_server.py`) keeps IndexTTS V1 model loaded in GPU
- Windows FastAPI calls it via `localhost:8765` (WSL2 port forwarding)
- NOT subprocess per-request — persistent HTTP, ~6s latency

### DeepSeek Config
- Endpoint: `https://api.deepseek.com`
- Model: `deepseek-v4-pro`
- SDK: openai Python package (API-compatible)
- Key: `sk-b7220d672c2243a3be3523bae0f2a796`

### iOS ↔ Server Contract

POST /reminder/generate:
```json
{
  "events": [
    {
      "id": "...",
      "title": "Team Standup",
      "start_time": "2026-05-30T17:30:00+08:00",
      "type": "meeting"
    }
  ],
  "advance_minutes": 15,
  "force": false
}
```

Response:
```json
{
  "audios": [
    {
      "event_id": "...",
      "event_title": "Team Standup",
      "event_time": "...",
      "text": "下午五点半有Team Standup哦...",
      "audio_url": "/static/audio/tts_xxx.wav",
      "cached": false
    }
  ]
}
```

### Model Checkpoints (D: drive)
- V1: `D:\index-tts-models-v1` (gpt.pth 696MB, bigvgan_generator.pth 525MB)
- V2: `D:\index-tts-models-v2` (gpt.pth 3.5GB, s2mel.pth 1.2GB, qwen emo model 1.2GB)
- Training data: 95 Chinese WAVs in `D:\VoxMate-Samples\dataset\`
- V2 attempted but voice cloning quality inferior to V1 — abandoned

---

## Next Goals

1. **Fix audio playback** — the highest priority. Audio downloads but iOS doesn't play it. Investigate WAV format compatibility, try converting to M4A/CAF server-side or on-device.

2. **Fix notifications** — UNUserNotificationCenter not firing even with simple 5s trigger. Investigate iOS 26 changes, background modes, notification delegate.

3. **Custom notification sound** — once basic notifications work, embed the VoxMate voice audio as the notification sound instead of system default.

4. **Real chat** — the WebSocket endpoint and Hold button exist as placeholders. Wire up voice recording + DeepSeek streaming.

5. **Cloud deployment** — move from ngrok to a permanent server so the app works without Windows running ngrok.

6. **App Store / permanent signing** — free Apple ID requires re-sign every 7 days.

---

## Files You Should NOT Modify

These are battle-tested and working:
- `infer.py` — TTS inference wrapper
- `tts_server.py` — WSL persistent TTS server
- `start_services.bat` — auto-start script
- All `voxmate_server/services/*.py` — LLM, TTS engine, reminder pipeline, scheduler
- `voxmate_server/routers/*.py` — API routes

## Files That Need Attention

- `VoxMate/VoxMate/Views/Reminders/ReminderListView.swift` — audio playback logic
- `VoxMate/VoxMate/Services/NotificationService.swift` — notification scheduling
- `VoxMate/VoxMate/App/VoxMateApp.swift` — startup flow
