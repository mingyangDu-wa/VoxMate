"""
Verify XTTS v2 fine-tuned model with Chinese voice cloning test.
Run in WSL: conda activate coqui && python3 /mnt/d/VoxMate-Samples/verify_ft_model.py
"""
import sys
import os
import time
import glob

import torch
import soundfile as sf
from TTS.tts.configs.xtts_config import XttsConfig
from TTS.tts.models.xtts import Xtts

# ── Paths ──────────────────────────────────────────────────────────
MODEL_DIR = "/home/voxmate/.local/share/tts/tts_models--multilingual--multi-dataset--xtts_v2"
TRAIN_DIR = "/home/voxmate/xtts_train"

# Find latest training run
training_dirs = sorted(glob.glob(os.path.join(TRAIN_DIR, "run", "training", "XTTS_FT_VoxMate-*")))
if not training_dirs:
    print("ERROR: No training output found. Check training run path.")
    sys.exit(1)

FT_DIR = training_dirs[-1]
FT_CHECKPOINT = os.path.join(FT_DIR, "best_model.pth")
print(f"Using checkpoint: {FT_CHECKPOINT}")

# Pick a long-ish training wav as speaker reference (model has seen it)
train_wavs = sorted(glob.glob(os.path.join(TRAIN_DIR, "wavs", "*.wav")))
# Prefer a wav 4-6 seconds: pick from the middle of the pack
speaker_wav = train_wavs[len(train_wavs) // 2] if train_wavs else None
if not speaker_wav or not os.path.exists(speaker_wav):
    print("ERROR: No speaker reference wav found")
    sys.exit(1)
print(f"Speaker reference: {speaker_wav}")

# ── Load config ────────────────────────────────────────────────────
print("Loading XTTS config...")
config = XttsConfig()
config.load_json(os.path.join(MODEL_DIR, "config.json"))

# ── Init model ─────────────────────────────────────────────────────
print("Initializing XTTS model...")
model = Xtts.init_from_config(config)

# ── Load fine-tuned checkpoint ─────────────────────────────────────
print(f"Loading fine-tuned checkpoint...")
model.load_checkpoint(
    config,
    checkpoint_dir=FT_DIR,
    checkpoint_path=FT_CHECKPOINT,
    vocab_path=os.path.join(MODEL_DIR, "vocab.json"),
    speaker_file_path="/tmp/nonexistent_speakers.pth",
    use_deepspeed=False,
)

# ── Get speaker conditioning ───────────────────────────────────────
print(f"Extracting speaker conditioning from: {speaker_wav}")
gpt_cond_latent, speaker_embedding = model.get_conditioning_latents(
    audio_path=speaker_wav,
    gpt_cond_len=config.gpt_cond_len,
    max_ref_length=config.max_ref_len,
    sound_norm_refs=config.sound_norm_refs,
)

# ── Generate test sentences ────────────────────────────────────────
test_texts = [
    "你好，这是用微调模型生成的声音测试。",
    "八百标兵奔北坡，炮兵并排北边跑。",
    "东方红，太阳升，中国出了个毛泽东。",
]

for i, text in enumerate(test_texts):
    print(f"\n[{i+1}/{len(test_texts)}] Generating: {text}")
    t0 = time.time()
    out = model.inference(
        text=text,
        language="zh-cn",
        gpt_cond_latent=gpt_cond_latent,
        speaker_embedding=speaker_embedding,
        temperature=config.temperature,
        length_penalty=config.length_penalty,
        repetition_penalty=config.repetition_penalty,
        top_k=config.top_k,
        top_p=config.top_p,
    )
    elapsed = time.time() - t0

    out_path = f"/tmp/ft_test_{i+1}.wav"
    wav_np = out["wav"]
    sf.write(out_path, wav_np, 24000)
    rtf = elapsed / (len(wav_np) / 24000)
    print(f"  -> {out_path}  ({elapsed:.1f}s, RTF: {rtf:.2f}x)")

print("\nALL TESTS PASSED")
