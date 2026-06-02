"""
A/B comparison: original XTTS v2 vs fine-tuned model.
Same text, same reference audio — compare quality side by side.
"""
import sys
import os
import time

sys.path.insert(0, '/mnt/d/VoxMate-Samples')
import patch_tts

import soundfile as sf
from TTS.tts.configs.xtts_config import XttsConfig
from TTS.tts.models.xtts import Xtts

MODEL_DIR  = "/home/voxmate/.local/share/tts/tts_models--multilingual--multi-dataset--xtts_v2"
FT_CHECKPOINT = "/home/voxmate/xtts_train/run/training/XTTS_FT_VoxMate-May-28-2026_07+39PM-0000000/best_model.pth"
SPEAKER_WAV = "/home/voxmate/tts_data/A01.wav"

config = XttsConfig()
config.load_json(os.path.join(MODEL_DIR, "config.json"))

test_text = "东方红，太阳升，中国出了个毛泽东。"

# ── Original model ──
print("=" * 50)
print("ORIGINAL XTTS v2")
model_orig = Xtts.init_from_config(config)
model_orig.load_checkpoint(
    config,
    checkpoint_dir=MODEL_DIR,
    speaker_file_path="/tmp/nonexistent_speakers.pth",
)
gpt_cond, spk_emb = model_orig.get_conditioning_latents(
    audio_path=SPEAKER_WAV,
    gpt_cond_len=config.gpt_cond_len,
    max_ref_length=config.max_ref_len,
    sound_norm_refs=config.sound_norm_refs,
)
t0 = time.time()
out_orig = model_orig.inference(
    text=test_text, language="zh-cn",
    gpt_cond_latent=gpt_cond, speaker_embedding=spk_emb,
    temperature=config.temperature, length_penalty=config.length_penalty,
    repetition_penalty=config.repetition_penalty, top_k=config.top_k, top_p=config.top_p,
)
t_orig = time.time() - t0
sf.write("/tmp/compare_original.wav", out_orig["wav"], 24000)
sz_orig = os.path.getsize("/tmp/compare_original.wav")
print(f"Original -> {sz_orig} bytes, {t_orig:.1f}s, RTF: {t_orig/len(out_orig['wav'])*24000:.2f}x")

del model_orig

# ── Fine-tuned model ──
print("=" * 50)
print("FINE-TUNED XTTS v2")
model_ft = Xtts.init_from_config(config)
model_ft.load_checkpoint(
    config,
    checkpoint_dir=os.path.dirname(FT_CHECKPOINT),
    checkpoint_path=FT_CHECKPOINT,
    vocab_path=os.path.join(MODEL_DIR, "vocab.json"),
    speaker_file_path="/tmp/nonexistent_speakers.pth",
)
gpt_cond_ft, spk_emb_ft = model_ft.get_conditioning_latents(
    audio_path=SPEAKER_WAV,
    gpt_cond_len=config.gpt_cond_len,
    max_ref_length=config.max_ref_len,
    sound_norm_refs=config.sound_norm_refs,
)
t0 = time.time()
out_ft = model_ft.inference(
    text=test_text, language="zh-cn",
    gpt_cond_latent=gpt_cond_ft, speaker_embedding=spk_emb_ft,
    temperature=config.temperature, length_penalty=config.length_penalty,
    repetition_penalty=config.repetition_penalty, top_k=config.top_k, top_p=config.top_p,
)
t_ft = time.time() - t0
sf.write("/tmp/compare_finetuned.wav", out_ft["wav"], 24000)
sz_ft = os.path.getsize("/tmp/compare_finetuned.wav")
print(f"Fine-tuned -> {sz_ft} bytes, {t_ft:.1f}s, RTF: {t_ft/len(out_ft['wav'])*24000:.2f}x")

print("=" * 50)
print(f"Comparison files:")
print(f"  Original:   /tmp/compare_original.wav ({sz_orig} bytes)")
print(f"  Fine-tuned: /tmp/compare_finetuned.wav ({sz_ft} bytes)")
