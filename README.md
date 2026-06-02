# VoxMate — AI Voice Reminder Assistant

A playful AI voice assistant that reads iPhone calendar events, generates affectionate Chinese reminders via DeepSeek LLM, and delivers them in a cloned human voice. Also supports real-time voice/text chat.

**Built for**: Partner of the developer (iPhone 16 Pro Max, iOS 26.5), deployed via Xcode direct-to-device.

## Architecture

```
iPhone (SwiftUI) ──ngrok──▶ Windows FastAPI (:8000) ──▶ DeepSeek API (Cloud)
                                    │
                                    └──▶ WSL TTS Server (:8765)
                                          IndexTTS V1 (Zero-shot Voice Cloning)
```

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Voice Cloning | IndexTTS V1 (GPT 700MB + BigVGAN 525MB), zero-shot inference, RTF 0.7 |
| LLM | DeepSeek v4-pro (reminder generation + conversational chat) |
| Server | Python FastAPI + WSL Ubuntu + ngrok |
| iOS Client | SwiftUI 14+ files, AVFoundation, SFSpeechRecognizer, EventKit, UserNotifications |
| Speech Recognition | Apple SFSpeechRecognizer (on-device, free) |

## Features

### Reminders
- Reads iPhone calendar events (EventKit)
- Generates playful Chinese reminder text via DeepSeek
- Synthesizes speech in a cloned female voice (IndexTTS V1)
- Plays audio directly in-app (AVAudioPlayer)
- Schedules local notifications with **custom voice audio** as the alert sound
- Auto-refreshes on app foreground; pull-to-refresh forces regeneration
- Server-side audio caching: same event title+time → instant response

### Chat
- Text input with DeepSeek conversational AI (temperature 0.9, chat persona)
- Voice input: press & hold → SFSpeechRecognizer → auto-fill text → send
- Each assistant reply comes with a "Play" button to hear the voice response
- Graceful fallback when API is unavailable

### Server
- WSL-resident TTS engine with persistent model in GPU memory (<3s per inference)
- FastAPI with CORS, static file serving, background scheduler (pre-generates every 3 minutes)
- ngrok tunnel for public HTTPS access (no hotspot needed)
- Exponential backoff retry on API failures (removed after stabilization)

## Project Structure

```
VoxMate-Samples/
├── infer.py                    # TTS inference CLI + Python API
├── tts_server.py               # WSL persistent TTS HTTP server (:8765)
├── start_services.bat          # One-click launcher for both servers
├── voxmate_server/
│   ├── main.py                 # FastAPI app entry point
│   ├── config.py
│   ├── routers/                # health, tts, reminder, chat
│   ├── services/
│   │   ├── llm_engine.py       # DeepSeek API (reminders + chat)
│   │   ├── tts_engine.py       # TTS pipeline + iOS WAV conversion
│   │   ├── reminder.py         # Event → LLM → TTS orchestrator + cache
│   │   └── scheduler.py        # Background pre-generation (3-min interval)
│   └── models/schemas.py       # Pydantic models
├── VoxMate/
│   └── VoxMate/
│       ├── App/                # VoxMateApp.swift, ContentView.swift
│       ├── Views/
│       │   ├── Reminders/      # ReminderListView, ReminderSettingsView
│       │   └── Chat/           # ChatView, ChatBubble
│       ├── Services/           # Calendar, Network, Audio, Notification
│       └── Models/             # CalendarEvent, ReminderItem, ChatMessage
├── train_xtts.py               # XTTS v2 training (attempted → abandoned)
├── compare_models.py           # V1 vs V2 comparison script
└── PROJECT_FULL_SUMMARY.md     # Full development journal (Chinese)
```

## API Reference

### POST /reminder/generate
Generate reminder audio from calendar events.
```json
// Request
{"events": [{"id":"..","title":"Team Standup","start_time":"2026-06-01T09:00:00+08:00","type":"meeting"}], "advance_minutes": 15, "force": false}
// Response
{"audios": [{"event_id":"..","event_title":"..","text":"..","audio_url":"/static/audio/tts_xxx.wav","cached":false}]}
```

### POST /chat/send
Chat with VoxMate assistant.
```json
// Request
{"message": "今天心情不错"}
// Response
{"text": "嘿～难得见你这么开心！快跟我说说~", "audio_url": "/static/audio/tts_xxx.wav"}
```

### GET /health
```json
{"status":"ok","llm":"deepseek","llm_model":"deepseek-v4-pro"}
```

## Setup

### Prerequisites
- Windows 11 + WSL2 Ubuntu + NVIDIA GPU (RTX 4060+)
- IndexTTS V1 checkpoints in WSL `~/index-tts-checkpoints-v1/`
- DeepSeek API key
- ngrok account (free tier)
- Mac with Xcode (for iOS build)

### Quick Start

1. **Edit API key**: Replace `YOUR_DEEPSEEK_API_KEY_HERE` in `start_services.bat`
2. **Launch servers**: Double-click `start_services.bat` (waits for TTS model to load ~30s)
3. **Start ngrok**: `ngrok http 8000 --request-header-add "ngrok-skip-browser-warning: 1"`
4. **iOS**: Open Xcode project → set Server URL to ngrok Forwarding URL → Build & Run

> If TTS model crashes (CUDA error), run `_restart.bat` to fully reload the model.

## Key Challenges Solved

| Problem | Root Cause | Solution |
|---------|-----------|----------|
| iOS no audio (OSStatus -50) | AVAudioPlayer(data:) + 32-bit float WAV incompatibility | Resample 44100Hz → 16-bit PCM → `AVAudioPlayer(contentsOf:)` + `.atomic` write + cachesDirectory |
| Intermittent silent playback | Temp file not fully written before read | `.atomic` write option + `cachesDirectory` instead of `NSTemporaryDirectory` |
| Notifications never fire | iOS suppresses foreground banners by default | `UNUserNotificationCenterDelegate.willPresent` returns `.banner/.sound/.badge` |
| Notification has no custom sound | Audio not downloaded locally before scheduling | Download to `Library/Sounds/<eventId>.wav` → `UNNotificationSound(named:)` |
| TTS crashes on English text | IndexTTS V1 tokenizer produces zero tokens for Latin chars | Pre-TTS text cleaning (remove Latin, keep Chinese + digits) |
| "No audio" for some events | Server cached failed generations (empty `audio_url`) | Don't cache entries with empty `audio_url`; skip TTS for empty text |

## License

MIT
