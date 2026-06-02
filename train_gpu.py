"""
XTTS v2 fine-tuning script — GPU optimized for RTX 4060 8GB.
Usage (in WSL):
    conda activate coqui
    cd ~/xtts_train
    python /mnt/d/VoxMate-Samples/train_gpu.py
"""
import os
import gc

from trainer import Trainer, TrainerArgs
from TTS.config.shared_configs import BaseDatasetConfig
from TTS.tts.datasets import load_tts_samples
from TTS.tts.layers.xtts.trainer.gpt_trainer import (
    GPTArgs,
    GPTTrainer,
    GPTTrainerConfig,
    XttsAudioConfig,
)

# ── Paths ──
MODEL_DIR = os.path.expanduser("~/.local/share/tts/tts_models--multilingual--multi-dataset--xtts_v2")
DATA_DIR = os.path.expanduser("~/xtts_train")
OUT_DIR = os.path.join(DATA_DIR, "run", "training")

# ── Dataset ──
config_dataset = BaseDatasetConfig(
    formatter="coqui",
    dataset_name="voxmate",
    path=DATA_DIR,
    meta_file_train="metadata_full_hdr.csv",
    language="zh-cn",
)

# ── Model args ──
model_args = GPTArgs(
    max_conditioning_length=132300,
    min_conditioning_length=66150,
    debug_loading_failures=False,
    max_wav_length=255995,
    max_text_length=200,
    mel_norm_file=os.path.join(MODEL_DIR, "mel_stats.pth"),
    dvae_checkpoint=os.path.join(MODEL_DIR, "dvae.pth"),
    xtts_checkpoint=os.path.join(MODEL_DIR, "model.pth"),
    tokenizer_file=os.path.join(MODEL_DIR, "vocab.json"),
    gpt_num_audio_tokens=1026,
    gpt_start_audio_token=1024,
    gpt_stop_audio_token=1025,
    gpt_use_masking_gt_prompt_approach=True,
    gpt_use_perceiver_resampler=True,
    gpt_loss_text_ce_weight=0.3,
    gpt_loss_mel_ce_weight=1.0,
)

audio_config = XttsAudioConfig(
    sample_rate=22050,
    dvae_sample_rate=22050,
    output_sample_rate=24000,
)

# ── Training config ──
config = GPTTrainerConfig(
    epochs=100,
    output_path=OUT_DIR,
    model_args=model_args,
    run_name="XTTS_FT_VoxMate_v2",
    project_name="voxmate_xtts",
    run_description="XTTS v2 GPU fine-tune on 95 Chinese samples (RTX 4060 8GB)",
    dashboard_logger="tensorboard",
    audio=audio_config,
    batch_size=2,
    batch_group_size=8,
    eval_batch_size=4,
    num_loader_workers=2,
    eval_split_max_size=15,
    print_step=5,
    plot_step=100,
    log_model_step=100,
    save_step=200,
    save_n_checkpoints=3,
    save_checkpoints=True,
    print_eval=False,
    optimizer="AdamW",
    optimizer_wd_only_on_weights=True,
    optimizer_params={"betas": [0.9, 0.96], "eps": 1e-8, "weight_decay": 1e-2},
    lr=5e-06,
    lr_scheduler="CosineAnnealingLR",
    lr_scheduler_params={"T_max": 100, "eta_min": 1e-07},
    compute_f0=True,
    compute_energy=True,
    test_sentences=[
        ["东方红，太阳升，中国出了个毛泽东。"],
        ["宝贝该起床啦，今天天气真好呀。"],
        ["四是四，十是十，十四是十四，四十是四十。"],
    ],
)

# ── Init model ──
print("Initializing XTTS model from pretrained...")
model = GPTTrainer.init_from_config(config)

# ── Load data ──
print("Loading dataset...")
train_samples, eval_samples = load_tts_samples(
    [config_dataset],
    eval_split=True,
    eval_split_max_size=15,
    eval_split_size=0.15,
)
print(f"Train: {len(train_samples)}, Eval: {len(eval_samples)}")

# ── Trainer ──
trainer = Trainer(
    TrainerArgs(
        restore_path=None,
        skip_train_epoch=False,
        start_with_eval=False,
        grad_accum_steps=12,
    ),
    config,
    output_path=OUT_DIR,
    model=model,
    train_samples=train_samples,
    eval_samples=eval_samples,
)

print(f"Starting GPU training... output: {OUT_DIR}")
trainer.fit()

# ── Cleanup ──
trainer_out_path = trainer.output_path
del model, trainer, train_samples, eval_samples
gc.collect()
print(f"\nDone! Model saved to: {trainer_out_path}")
