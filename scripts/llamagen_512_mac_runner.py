"""Generate the isolated LlamaGen XL stage-two 512 px feasibility batch."""

from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import os
import platform
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path


IMAGE_SIZE = 512
DOWNSAMPLE_SIZE = 16
LATENT_SIZE = IMAGE_SIZE // DOWNSAMPLE_SIZE
CODEBOOK_EMBED_DIM = 8
PROMPTS_DEFAULT = Path("experiments/llamagen-512-feasibility/prompts.json")


def load_prompts(path: Path) -> list[dict]:
    prompts = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(prompts, list) or not prompts:
        raise ValueError("Prompt file must contain a non-empty JSON list")
    required = {"id", "hard_case", "prompt", "seed"}
    seen_ids: set[str] = set()
    seen_seeds: set[int] = set()
    for item in prompts:
        if not isinstance(item, dict) or not required.issubset(item):
            raise ValueError(f"Each prompt must contain {sorted(required)}")
        if not isinstance(item["seed"], int) or isinstance(item["seed"], bool):
            raise ValueError(f"Seed must be an integer: {item!r}")
        if item["id"] in seen_ids or item["seed"] in seen_seeds:
            raise ValueError("Prompt ids and seeds must be unique")
        if not all(isinstance(item[k], str) and item[k].strip() for k in ("id", "hard_case", "prompt")):
            raise ValueError(f"Prompt text and labels must be non-empty strings: {item!r}")
        seen_ids.add(item["id"])
        seen_seeds.add(item["seed"])
    return prompts


def upstream_revision(repo: Path) -> dict[str, str | bool | None]:
    try:
        revision = subprocess.check_output(
            ["git", "-C", str(repo), "rev-parse", "HEAD"], text=True, stderr=subprocess.DEVNULL
        ).strip()
        dirty = bool(subprocess.check_output(
            ["git", "-C", str(repo), "status", "--porcelain"], text=True
        ).strip())
        return {"commit": revision, "working_tree_dirty": dirty}
    except (OSError, subprocess.CalledProcessError):
        return {"commit": None, "working_tree_dirty": None}


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(8 * 1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def make_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--llamagen-dir", type=Path, required=True)
    parser.add_argument("--vq-ckpt", type=Path, required=True)
    parser.add_argument("--gpt-ckpt", type=Path, required=True)
    parser.add_argument("--t5-path", type=Path, required=True,
                        help="Parent directory containing flan-t5-xl/")
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--prompts-file", type=Path, default=PROMPTS_DEFAULT)
    parser.add_argument("--device", choices=("auto", "mps", "cpu"), default="auto")
    parser.add_argument("--check-config", action="store_true",
                        help="Validate prompt file and print resolved official 512 settings, without loading torch")
    return parser


def main() -> None:
    args = make_parser().parse_args()
    prompts = load_prompts(args.prompts_file)
    cfg = {
        "image_size": IMAGE_SIZE,
        "downsample_size": DOWNSAMPLE_SIZE,
        "latent_size": LATENT_SIZE,
        "gpt_block_size": LATENT_SIZE**2,
        "generated_image_tokens": LATENT_SIZE**2,
        "vq_decoder_shape_per_image": [1, CODEBOOK_EMBED_DIM, LATENT_SIZE, LATENT_SIZE],
        "vq_codebook_size": 16384,
        "vq_codebook_embed_dim": CODEBOOK_EMBED_DIM,
        "vq_model": "VQ-16",
        "gpt_model": "GPT-XL",
        "gpt_type": "t2i",
        "class_token_num": 120,
        "text_encoder_max_length": 120,
        "cfg_scale": 7.5,
        "temperature": 1.0,
        "top_k": 1000,
        "top_p": 1.0,
        "sample_logits": True,
        "left_padding": True,
        "precision_policy": "float16 on MPS; float32 on CPU",
    }
    if args.check_config:
        print(json.dumps({"settings": cfg, "prompt_count": len(prompts)}, indent=2))
        return

    import torch

    if not (args.llamagen_dir / ".git").exists():
        raise FileNotFoundError(f"Not an upstream Git checkout: {args.llamagen_dir}")
    for model_file in (args.vq_ckpt, args.gpt_ckpt):
        if not model_file.is_file():
            raise FileNotFoundError(model_file)
    if not (args.t5_path / "flan-t5-xl" / "config.json").is_file():
        raise FileNotFoundError(f"Missing local Flan-T5-XL files under {args.t5_path / 'flan-t5-xl'}")

    if args.device == "mps":
        if not torch.backends.mps.is_available():
            raise RuntimeError("MPS was requested but is unavailable in this PyTorch build")
        device = "mps"
    elif args.device == "cpu":
        device = "cpu"
    else:
        device = "mps" if hasattr(torch.backends, "mps") and torch.backends.mps.is_available() else "cpu"
    cfg["precision"] = "float16" if device == "mps" else "float32"

    sys.path.insert(0, str(args.llamagen_dir.resolve()))
    from autoregressive.models.generate import generate
    from autoregressive.models.gpt import GPT_models
    from language.t5 import T5Embedder
    from tokenizer.tokenizer_image.vq_model import VQ_models
    from torchvision.utils import save_image

    torch.set_grad_enabled(False)
    torch.backends.cudnn.deterministic = True
    torch.backends.cudnn.benchmark = False
    precision = torch.float16 if device == "mps" else torch.float32
    if args.output_dir.exists() and any(args.output_dir.iterdir()):
        raise FileExistsError(
            f"Output directory is not empty: {args.output_dir}. Choose a fresh OUTPUT_DIR to preserve prior run files."
        )
    args.output_dir.mkdir(parents=True, exist_ok=True)
    checkpoint = str(args.gpt_ckpt.resolve())
    vq_checkpoint = str(args.vq_ckpt.resolve())
    upstream = upstream_revision(args.llamagen_dir.resolve())
    prompt_hash = hashlib.sha256(args.prompts_file.read_bytes()).hexdigest()
    fallback_enabled = os.getenv("PYTORCH_ENABLE_MPS_FALLBACK") == "1"
    manifest = {
        "trial": "llamagen-xl-stage2-512",
        "generator": "FoundationVision/LlamaGen",
        "checkpoint": {
            "repository": "peizesun/llamagen_t2i", "filename": Path(checkpoint).name,
            "path": checkpoint, "sha256": sha256_file(args.gpt_ckpt),
        },
        "tokenizer_checkpoint": {
            "repository": "peizesun/llamagen_t2i", "filename": Path(vq_checkpoint).name,
            "path": vq_checkpoint, "sha256": sha256_file(args.vq_ckpt),
        },
        "text_encoder": {"repository": "google/flan-t5-xl", "path": str((args.t5_path / "flan-t5-xl").resolve())},
        "upstream_checkout": str(args.llamagen_dir.resolve()),
        "upstream_code_revision": upstream,
        "device_requested": args.device,
        "device_used": device,
        "mps_fallback_enabled": fallback_enabled,
        "mps_fallback_environment": os.getenv("PYTORCH_ENABLE_MPS_FALLBACK"),
        "memory_measurement": {
            "peak_mps_memory_bytes": None,
            "status": "not_measured_by_runner",
            "reason": "PyTorch does not expose a reliable process peak unified-memory measurement for MPS.",
        },
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "torch_version": torch.__version__,
        "torchvision_version": importlib.metadata.version("torchvision"),
        "transformers_version": importlib.metadata.version("transformers"),
        "huggingface_hub_version": importlib.metadata.version("huggingface_hub"),
        "accelerate_version": importlib.metadata.version("accelerate"),
        "sentencepiece_version": importlib.metadata.version("sentencepiece"),
        "ftfy_version": importlib.metadata.version("ftfy"),
        "beautifulsoup4_version": importlib.metadata.version("beautifulsoup4"),
        "prompt_file": str(args.prompts_file.resolve()),
        "prompt_file_sha256": prompt_hash,
        "settings": cfg,
        "run_started_utc": utc_now(),
        "records": [],
    }
    manifest_path = args.output_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    vq_model = VQ_models["VQ-16"](
        codebook_size=cfg["vq_codebook_size"], codebook_embed_dim=CODEBOOK_EMBED_DIM
    ).to(device).eval()
    vq_model.load_state_dict(torch.load(args.vq_ckpt, map_location="cpu")["model"])
    gpt_model = GPT_models["GPT-XL"](
        block_size=cfg["gpt_block_size"], cls_token_num=cfg["class_token_num"], model_type="t2i"
    ).to(device=device, dtype=precision).eval()
    raw_checkpoint = torch.load(args.gpt_ckpt, map_location="cpu")
    if "model" in raw_checkpoint:
        weights = raw_checkpoint["model"]
    elif "module" in raw_checkpoint:
        weights = raw_checkpoint["module"]
    elif "state_dict" in raw_checkpoint:
        weights = raw_checkpoint["state_dict"]
    else:
        raise ValueError("Unrecognised checkpoint structure: expected model, module or state_dict")
    gpt_model.load_state_dict(weights, strict=False)
    del raw_checkpoint, weights
    t5_model = T5Embedder(
        device=device, local_cache=True, cache_dir=str(args.t5_path), dir_or_name="flan-t5-xl",
        torch_dtype=precision, model_max_length=cfg["text_encoder_max_length"],
    )

    for index, item in enumerate(prompts):
        seed = item["seed"]
        torch.manual_seed(seed)
        started_utc = utc_now()
        started = time.perf_counter()
        embeddings, masks = t5_model.get_text_embeddings([item["prompt"]])
        new_masks = torch.flip(masks, dims=[-1])
        valid_tokens = int(masks.sum().item())
        embeddings = torch.stack([torch.cat([embedding[valid_tokens:], embedding[:valid_tokens]]) for embedding in embeddings])
        c_indices = embeddings * new_masks[:, :, None]
        sampled = generate(
            gpt_model, c_indices, LATENT_SIZE**2, new_masks,
            cfg_scale=cfg["cfg_scale"], temperature=cfg["temperature"],
            top_k=cfg["top_k"], top_p=cfg["top_p"], sample_logits=True,
        )
        image = vq_model.decode_code(sampled, [1, CODEBOOK_EMBED_DIM, LATENT_SIZE, LATENT_SIZE])
        relative_path = f"candidate-{index:02d}-{item['id']}-seed-{seed}.png"
        output_path = args.output_dir / relative_path
        save_image(image, output_path, normalize=True, value_range=(-1, 1))
        record = {
            "index": index,
            "id": item["id"],
            "hard_case": item["hard_case"],
            "prompt": item["prompt"],
            "seed": seed,
            "checkpoint": checkpoint,
            "upstream_code_revision": upstream,
            "sampling_settings": cfg,
            "device_used": device,
            "mps_fallback_enabled": fallback_enabled,
            "output_path": str(output_path.resolve()),
            "generation_started_utc": started_utc,
            "generation_finished_utc": utc_now(),
            "generation_seconds": round(time.perf_counter() - started, 3),
        }
        manifest["records"].append(record)
        manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    manifest["run_finished_utc"] = utc_now()
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
