import os
import re
import subprocess
import time
import uuid
import wave

import numpy as np
import requests
import soundfile as sf

from config import AUDIO_STORAGE_PATH

# ── Text cleaning for IndexTTS V1 (Chinese-only model) ─────────────────

# Characters to keep: Chinese, standard CJK punctuation, digits, whitespace
_RE_CJK = re.compile(r"[一-鿿　-〿＀-￯0-9\s]")
# Characters to remove: Latin letters, emoji, other scripts IndexTTS can't pronounce
_RE_NON_CJK = re.compile(r"[a-zA-ZÀ-ɏ]+")


def _clean_text_for_tts(text: str) -> str:
    """Strip non-Chinese text that causes IndexTTS V1 to produce zero tokens."""
    # Remove Latin words (English event names etc.) — keep Chinese + digits
    cleaned = _RE_NON_CJK.sub("", text)
    # If cleaning removed everything (e.g. all-English input), return original —
    # the caller should handle the error upstream
    if not _RE_CJK.search(cleaned):
        return text
    # Collapse multiple spaces
    cleaned = re.sub(r"\s+", "", cleaned)
    return cleaned.strip()

TTS_SERVER_URL = os.environ.get("VOXMATE_TTS_SERVER", "http://localhost:8765")

# WSL startup command for the TTS server
_WSL_START_CMD = (
    "source ~/miniconda3/etc/profile.d/conda.sh && "
    "conda activate index-tts && "
    "export HF_ENDPOINT=https://hf-mirror.com && "
    "exec python /mnt/d/VoxMate-Samples/tts_server.py --port 8765"
)

_wsl_process = None


def _ensure_server():
    """Check if the WSL TTS server is running; start it if not."""
    global _wsl_process

    # Quick health check
    try:
        r = requests.get(f"{TTS_SERVER_URL}/health", timeout=2)
        if r.status_code == 200:
            return  # already running
    except requests.RequestException:
        pass

    # Start WSL TTS server as a detached background process
    _wsl_process = subprocess.Popen(
        ["wsl", "bash", "-c", _WSL_START_CMD],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )

    # Wait for it to become ready (model loading takes a few seconds)
    for _ in range(60):
        try:
            r = requests.get(f"{TTS_SERVER_URL}/health", timeout=2)
            if r.status_code == 200:
                return
        except requests.RequestException:
            pass
        time.sleep(1)

    raise RuntimeError("WSL TTS server did not start within 60s")


def synthesize(text: str, temperature: float = 0.7) -> str:
    """
    Send TTS request to the WSL-resident IndexTTS V1 server.
    Auto-starts the server on first call if needed.

    Returns the URL path to the generated audio file.
    """
    _ensure_server()

    os.makedirs(AUDIO_STORAGE_PATH, exist_ok=True)

    filename = f"tts_{uuid.uuid4().hex[:12]}.wav"
    win_output = os.path.join(AUDIO_STORAGE_PATH, filename)

    # Convert Windows path to WSL path
    wsl_output = win_output.replace("\\", "/")
    if len(wsl_output) >= 2 and wsl_output[1] == ":":
        wsl_output = "/mnt/" + wsl_output[0].lower() + wsl_output[2:]

    # Clean text for IndexTTS V1: remove Latin/English that produces empty tokens
    cleaned_text = _clean_text_for_tts(text)

    resp = requests.post(
        f"{TTS_SERVER_URL}/tts",
        json={
            "text": cleaned_text,
            "output_path": wsl_output,
            "temperature": temperature,
        },
        timeout=120,
    )

    if resp.status_code != 200:
        detail = resp.json().get("detail", resp.text)
        raise RuntimeError(f"TTS server error ({resp.status_code}): {detail}")

    if not os.path.exists(win_output):
        raise FileNotFoundError(f"Output file not generated: {win_output}")

    _convert_to_ios_compatible(win_output)

    return f"/static/audio/{filename}"


def _convert_to_ios_compatible(path: str) -> None:
    """
    Re-encode WAV for iOS compatibility:
    - Resample to 44100 Hz, 16-bit PCM mono
    - Write with stdlib wave module (WAVEFORMATEX header, no extensible chunk)
    """
    data, sr = sf.read(path)
    if data.ndim > 1:
        data = data.mean(axis=1)
    if sr != 44100:
        duration = len(data) / sr
        target_len = int(duration * 44100)
        data = np.interp(
            np.linspace(0, len(data) - 1, target_len),
            np.arange(len(data)),
            data,
        ).astype(np.float32)
        sr = 44100
    samples = np.clip(data, -1.0, 1.0)
    samples = (samples * 32767).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(samples.tobytes())
