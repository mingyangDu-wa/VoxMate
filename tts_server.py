"""
IndexTTS V1 persistent server — runs inside WSL, keeps model loaded in GPU.
Start once, serve many requests via HTTP.

Usage (in WSL):
    conda activate index-tts
    export HF_ENDPOINT=https://hf-mirror.com
    python /mnt/d/VoxMate-Samples/tts_server.py --port 8765
"""
import os
import sys
import time
import uuid
from pathlib import Path

os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")
os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")

import uvicorn
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

# ── Model paths (inside WSL) ──────────────────────────────────────────
MODEL_DIR = os.environ.get(
    "VOXMATE_V1_MODEL_DIR",
    "/home/voxmate/index-tts-checkpoints-v1",
)
CFG_PATH = os.environ.get(
    "VOXMATE_V1_CFG",
    f"{MODEL_DIR}/config.yaml",
)
REFERENCE_WAV = os.environ.get(
    "VOXMATE_REF_WAV",
    os.path.expanduser("~/xtts_train/wavs/A01.wav"),
)

# ── Load model once at startup ────────────────────────────────────────
print("Loading IndexTTS V1 model...", flush=True)
import warnings
warnings.filterwarnings("ignore")

import torch

from indextts.infer import IndexTTS

_model = IndexTTS(
    cfg_path=CFG_PATH,
    model_dir=MODEL_DIR,
    use_fp16=True,
    device="cuda:0" if torch.cuda.is_available() else "cpu",
)
print(f">> Model loaded (device={_model.device})", flush=True)

# ── FastAPI app ───────────────────────────────────────────────────────
app = FastAPI(title="IndexTTS V1 Server")


class TTSRequest(BaseModel):
    text: str
    output_path: str
    temperature: float = 0.7
    top_p: float = 0.8
    top_k: int = 30
    repetition_penalty: float = 10.0


class TTSResponse(BaseModel):
    audio_path: str
    inference_time: float
    audio_length: float


@app.post("/tts", response_model=TTSResponse)
def tts(req: TTSRequest):
    t0 = time.time()
    try:
        _model.infer(
            audio_prompt=REFERENCE_WAV,
            text=req.text,
            output_path=req.output_path,
            verbose=False,
            temperature=req.temperature,
            top_p=req.top_p,
            top_k=req.top_k,
            repetition_penalty=req.repetition_penalty,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

    elapsed = time.time() - t0
    if not os.path.exists(req.output_path):
        raise HTTPException(status_code=500, detail="Output file not created")

    import soundfile as sf
    info = sf.info(req.output_path)
    return TTSResponse(
        audio_path=req.output_path,
        inference_time=round(elapsed, 2),
        audio_length=round(info.duration, 2),
    )


@app.get("/health")
def health():
    return {"status": "ok", "model_loaded": True, "reference": REFERENCE_WAV}


@app.post("/set_reference")
def set_reference(path: str):
    global REFERENCE_WAV
    if not os.path.exists(path):
        raise HTTPException(status_code=400, detail=f"File not found: {path}")
    REFERENCE_WAV = path
    _model.cache_cond_mel = None  # invalidate cache
    _model.cache_audio_prompt = None
    return {"status": "ok", "reference": REFERENCE_WAV}


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--host", default="0.0.0.0")
    args = parser.parse_args()

    uvicorn.run(app, host=args.host, port=args.port)
