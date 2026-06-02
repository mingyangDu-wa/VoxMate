"""
VoxMate V1 inference — high-fidelity voice cloning via index-tts V1.

Usage:
    python infer.py <ref_audio> <text> [--output out.wav] [--device cuda:0]

    python infer.py <ref_audio> <texts.txt> [--output_dir outs/] [--device cuda:0]

    python infer.py <ref_audio> --batch "句子1" "句子2" "句子3"

WSL:
    conda activate index-tts
    HF_ENDPOINT=https://hf-mirror.com python /mnt/d/VoxMate-Samples/infer.py ...

API:
    import infer
    tts = infer.load(model_dir="/home/voxmate/index-tts-checkpoints-v1")
    tts.synthesize("你好世界", "ref.wav", "out.wav")
"""

import os
import sys
import time
import argparse
from pathlib import Path
from typing import Optional

import torch
import warnings

warnings.filterwarnings("ignore")
os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")
os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")


def _wsl(path: str) -> str:
    """Convert Windows path to WSL path if running in WSL."""
    p = Path(path)
    if p.drive:
        return "/mnt/" + p.drive[0].lower() + p.as_posix()[2:]
    return str(p)


class VoxMateTTS:
    def __init__(
        self,
        cfg_path: str,
        model_dir: str,
        use_fp16: bool = True,
        device: Optional[str] = None,
    ):
        if device is None:
            device = "cuda:0" if torch.cuda.is_available() else "cpu"

        from indextts.infer import IndexTTS

        self._tts = IndexTTS(
            cfg_path=cfg_path,
            model_dir=model_dir,
            use_fp16=use_fp16,
            device=device,
        )
        self._device = device
        self._sample_rate = 24000

    def synthesize(
        self,
        text: str,
        ref_audio: str,
        output_path: str,
        temperature: float = 0.7,
        top_p: float = 0.8,
        top_k: int = 30,
        repetition_penalty: float = 10.0,
        max_text_tokens_per_segment: int = 120,
        verbose: bool = True,
    ) -> str:
        """
        Synthesize speech from text using a reference audio for voice cloning.

        Returns the output file path.
        """
        start = time.time()
        self._tts.infer(
            audio_prompt=_wsl(ref_audio),
            text=text,
            output_path=_wsl(output_path),
            verbose=verbose,
            temperature=temperature,
            top_p=top_p,
            top_k=top_k,
            repetition_penalty=repetition_penalty,
            max_text_tokens_per_segment=max_text_tokens_per_segment,
        )
        elapsed = time.time() - start
        if verbose:
            print(f">> Synthesized in {elapsed:.1f}s -> {output_path}")
        return output_path

    def synthesize_batch(
        self,
        texts: list[str],
        ref_audio: str,
        output_dir: str,
        prefix: str = "out",
        **kwargs,
    ) -> list[str]:
        """
        Synthesize multiple texts. Reference audio cond_mel is cached
        (same speaker used for all), so only the first call pays the
        full conditioning cost.
        """
        os.makedirs(output_dir, exist_ok=True)
        results = []
        for i, text in enumerate(texts):
            tag = f"{prefix}_{i+1:02d}"
            out = os.path.join(output_dir, f"{tag}.wav")
            self.synthesize(text, ref_audio, out, **kwargs)
            results.append(out)
        return results


# ---------------------------------------------------------------------------
# Convenience singleton
# ---------------------------------------------------------------------------
_global_tts: Optional[VoxMateTTS] = None

DEFAULT_V1_MODEL_DIR = os.environ.get(
    "VOXMATE_V1_MODEL_DIR",
    "/home/voxmate/index-tts-checkpoints-v1",
)
DEFAULT_V1_CFG = os.environ.get(
    "VOXMATE_V1_CFG",
    "/home/voxmate/index-tts-checkpoints-v1/config.yaml",
)


def load(
    cfg_path: str = DEFAULT_V1_CFG,
    model_dir: str = DEFAULT_V1_MODEL_DIR,
    use_fp16: bool = True,
    device: Optional[str] = None,
) -> VoxMateTTS:
    """Get or create the global VoxMateTTS instance."""
    global _global_tts
    if _global_tts is None:
        _global_tts = VoxMateTTS(
            cfg_path=cfg_path,
            model_dir=model_dir,
            use_fp16=use_fp16,
            device=device,
        )
    return _global_tts


def synthesize(
    text: str,
    ref_audio: str,
    output_path: str,
    **kwargs,
) -> str:
    """Quick one-shot synthesis using the global instance."""
    return load().synthesize(text, ref_audio, output_path, **kwargs)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def main():
    parser = argparse.ArgumentParser(
        description="VoxMate V1 — high-fidelity voice cloning",
    )
    parser.add_argument("ref_audio", help="Reference audio for voice cloning (wav)")
    parser.add_argument(
        "text",
        nargs="?",
        help="Text to synthesize. If a .txt file, batch mode reads lines from it.",
    )
    parser.add_argument("--output", "-o", default="voxmate_out.wav", help="Output wav path")
    parser.add_argument("--output_dir", default="voxmate_batch", help="Batch output directory")
    parser.add_argument("--batch", nargs="+", help="Batch mode: multiple texts")
    parser.add_argument("--device", default=None, help="Device (cuda:0 / cpu)")
    parser.add_argument(
        "--model_dir",
        default=DEFAULT_V1_MODEL_DIR,
        help="Path to V1 model directory",
    )
    parser.add_argument(
        "--cfg",
        default=DEFAULT_V1_CFG,
        help="Path to V1 config.yaml",
    )
    parser.add_argument("--temperature", type=float, default=0.7)
    parser.add_argument("--top_p", type=float, default=0.8)
    parser.add_argument("--top_k", type=int, default=30)
    parser.add_argument("--repetition_penalty", type=float, default=10.0)

    args = parser.parse_args()

    tts = load(cfg_path=args.cfg, model_dir=args.model_dir, device=args.device)

    gen_kwargs = dict(
        temperature=args.temperature,
        top_p=args.top_p,
        top_k=args.top_k,
        repetition_penalty=args.repetition_penalty,
    )

    # Batch mode: --batch "text1" "text2" ...
    if args.batch:
        texts = args.batch
        tts.synthesize_batch(texts, args.ref_audio, args.output_dir, **gen_kwargs)
        return

    # Text argument is a .txt file → batch mode from file
    if args.text and args.text.endswith(".txt"):
        with open(args.text, "r", encoding="utf-8") as f:
            texts = [line.strip() for line in f if line.strip()]
        tts.synthesize_batch(texts, args.ref_audio, args.output_dir, **gen_kwargs)
        return

    if not args.text:
        parser.error("text is required (or use --batch / .txt file)")

    # Single mode
    tts.synthesize(args.text, args.ref_audio, args.output, **gen_kwargs)


if __name__ == "__main__":
    main()
