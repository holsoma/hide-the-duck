"""Run the upstream LlamaGen text-to-image checkpoint on CUDA, MPS or CPU."""

from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import os
import platform
import sys
import time
from pathlib import Path

import torch


def choose_device(requested: str | None) -> str:
    if requested:
        if requested == "cuda" and not torch.cuda.is_available():
            raise RuntimeError("CUDA was requested but is unavailable")
        if requested == "mps" and not torch.backends.mps.is_available():
            raise RuntimeError("MPS was requested but is unavailable")
        return requested
    if torch.cuda.is_available():
        return "cuda"
    if hasattr(torch.backends, "mps") and torch.backends.mps.is_available():
        return "mps"
    return "cpu"


def main() -> None:
    parser = argparse.ArgumentParser()
    for name in ("llamagen-dir", "vq-ckpt", "gpt-ckpt", "t5-path", "output-dir", "prompts-file"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    parser.add_argument("--seed", type=int, default=11)
    parser.add_argument("--device", choices=("auto", "cuda", "mps", "cpu"), default="auto")
    args = parser.parse_args()
    sys.path.insert(0, str(args.llamagen_dir.resolve()))

    from autoregressive.models.generate import generate
    from autoregressive.models.gpt import GPT_models
    from language.t5 import T5Embedder
    from tokenizer.tokenizer_image.vq_model import VQ_models
    from torchvision.utils import save_image

    device = choose_device(None if args.device == "auto" else args.device)
    precision = torch.float16 if device != "cpu" else torch.float32
    prompts = [line.strip() for line in args.prompts_file.read_text(encoding="utf-8").splitlines() if line.strip()]
    args.output_dir.mkdir(parents=True, exist_ok=True)
    torch.manual_seed(args.seed)
    vq_model = VQ_models["VQ-16"](codebook_size=16384, codebook_embed_dim=8).to(device).eval()
    vq_model.load_state_dict(torch.load(args.vq_ckpt, map_location="cpu")["model"])
    gpt_model = GPT_models["GPT-XL"](block_size=16**2, cls_token_num=120, model_type="t2i").to(device=device, dtype=precision).eval()
    checkpoint = torch.load(args.gpt_ckpt, map_location="cpu")
    gpt_model.load_state_dict(checkpoint.get("model", checkpoint.get("state_dict", checkpoint)), strict=False)
    t5_model = T5Embedder(device=device, local_cache=True, cache_dir=str(args.t5_path), dir_or_name="flan-t5-xl", torch_dtype=precision, model_max_length=120)

    records = []
    for index, prompt in enumerate(prompts):
        seed = args.seed + index
        torch.manual_seed(seed)
        started = time.perf_counter()
        embeddings, masks = t5_model.get_text_embeddings([prompt])
        # This left-padding step is part of the official LlamaGen text-to-image sample.
        new_masks = torch.flip(masks, dims=[-1])
        new_embeddings = []
        for embedding, mask in zip(embeddings, masks):
            valid_tokens = int(mask.sum().item())
            new_embeddings.append(torch.cat([embedding[valid_tokens:], embedding[:valid_tokens]]))
        embeddings = torch.stack(new_embeddings)
        c_indices = embeddings * new_masks[:, :, None]
        latent_size = 256 // 16
        sampled = generate(gpt_model, c_indices, latent_size**2, new_masks, cfg_scale=7.5, temperature=1.0, top_k=1000, top_p=1.0, sample_logits=True)
        image = vq_model.decode_code(sampled, [1, 8, latent_size, latent_size])
        path = args.output_dir / f"candidate-{index:02d}-seed-{seed}.png"
        save_image(image, path, normalize=True, value_range=(-1, 1))
        memory_mb = None
        if device == "cuda":
            torch.cuda.synchronize()
            memory_mb = round(torch.cuda.max_memory_allocated() / 1024**2, 1)
        records.append({"index": index, "prompt": prompt, "seed": seed, "path": str(path), "generation_seconds": round(time.perf_counter() - started, 3), "peak_gpu_memory_mb": memory_mb})

    prompt_hash = hashlib.sha256(args.prompts_file.read_bytes()).hexdigest()
    manifest = {
        "generator": "FoundationVision/LlamaGen",
        "checkpoint": str(args.gpt_ckpt),
        "tokenizer_checkpoint": str(args.vq_ckpt),
        "text_encoder": "google/flan-t5-xl",
        "device": device,
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "torch_version": torch.__version__,
        "transformers_version": importlib.metadata.version("transformers"),
        "upstream_checkout": str(args.llamagen_dir),
        "prompt_file_sha256": prompt_hash,
        "image_size": 256,
        "seed_start": args.seed,
        "cfg_scale": 7.5,
        "temperature": 1.0,
        "top_k": 1000,
        "top_p": 1.0,
        "left_padding": True,
        "mps_fallback": os.getenv("PYTORCH_ENABLE_MPS_FALLBACK") == "1",
        "records": records,
    }
    (args.output_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
