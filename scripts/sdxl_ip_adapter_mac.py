"""SDXL IP-Adapter feasibility run (all five cases or one). Downloads only with --run."""

import argparse
import hashlib
import importlib.metadata
import json
import platform
import time
from datetime import datetime, timezone
from pathlib import Path

PROMPTS = Path("experiments/sdxl-image-conditioned-feasibility/prompts.json")
MODEL = "stabilityai/stable-diffusion-xl-base-1.0"
ADAPTER = "h94/IP-Adapter"
WEIGHT = "ip-adapter-plus_sdxl_vit-h.safetensors"


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def select_entries(entries, case=None, prompt=None):
    selected = [dict(entry) for entry in entries if case is None or entry["id"] == case]
    if not selected:
        raise ValueError(f"Unknown case: {case}")
    if prompt is not None:
        if case is None:
            raise ValueError("--prompt requires --case so only one image is generated")
        if not prompt.strip():
            raise ValueError("--prompt must not be blank")
        selected[0]["prompt"] = prompt.strip()
    return selected


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--reference", type=Path, required=True)
    p.add_argument("--source-id", required=True)
    p.add_argument("--case", help="Generate only this case id from the prompt file")
    p.add_argument("--prompt", help="Override the selected case prompt; requires --case")
    p.add_argument("--model-revision", required=True, help="Full Hugging Face commit SHA")
    p.add_argument("--adapter-revision", required=True, help="Full Hugging Face commit SHA")
    p.add_argument("--device", choices=("mps", "cpu"), default="mps")
    p.add_argument("--ip-adapter-scale", type=float, default=0.6,
                   help="Image-prompt influence from 0.0 to 1.0 (default: 0.6)")
    p.add_argument("--output-dir", type=Path, default=Path("outputs/generator/sdxl-ip-adapter-feasibility"))
    p.add_argument("--run", action="store_true", help="Permit model download and generation")
    a = p.parse_args()
    entries = json.loads(PROMPTS.read_text(encoding="utf-8"))
    assert len(entries) == 5 and len({e["seed"] for e in entries}) == 5
    try:
        entries = select_entries(entries, a.case, a.prompt)
    except ValueError as exc:
        p.error(str(exc))
    assert a.reference.is_file(), "Reference file missing"
    assert a.source_id.strip()
    assert len(a.model_revision) == len(a.adapter_revision) == 40
    assert all(c in "0123456789abcdef" for c in a.model_revision + a.adapter_revision)
    if not 0.0 <= a.ip_adapter_scale <= 1.0:
        p.error("--ip-adapter-scale must be between 0.0 and 1.0")
    assert not a.output_dir.exists(), "Use a fresh output directory"
    if not a.run:
        print("Configuration valid. No models loaded or downloaded.")
        print(json.dumps(entries, indent=2))
        return

    import torch
    from diffusers import AutoPipelineForText2Image
    from huggingface_hub import hf_hub_download
    from PIL import Image
    from transformers import CLIPVisionModelWithProjection

    if a.device == "mps" and not torch.backends.mps.is_available():
        raise RuntimeError("MPS requested but unavailable; rerun with --device cpu")
    reference = Image.open(a.reference).convert("RGB")
    # This reference is an image prompt, not an img2img starting scene.
    dtype = torch.float16 if a.device == "mps" else torch.float32
    weight_path = hf_hub_download(ADAPTER, f"sdxl_models/{WEIGHT}", revision=a.adapter_revision)
    image_encoder = CLIPVisionModelWithProjection.from_pretrained(
        ADAPTER, subfolder="models/image_encoder", revision=a.adapter_revision,
        torch_dtype=dtype
    )
    pipe = AutoPipelineForText2Image.from_pretrained(
        MODEL, revision=a.model_revision, torch_dtype=dtype, use_safetensors=True,
        image_encoder=image_encoder
    )
    pipe.load_ip_adapter(ADAPTER, subfolder="sdxl_models", weight_name=WEIGHT,
                         revision=a.adapter_revision)
    pipe.set_ip_adapter_scale(a.ip_adapter_scale)
    pipe.to(a.device)
    a.output_dir.mkdir(parents=True)
    manifest = {
        "status": "running", "model": MODEL, "model_revision": a.model_revision,
        "adapter": ADAPTER, "adapter_revision": a.adapter_revision,
        "adapter_weight": WEIGHT, "adapter_weight_sha256": digest(Path(weight_path)),
        "reference_source_id": a.source_id, "reference_sha256": digest(a.reference),
        "prompt_file_sha256": digest(PROMPTS),
        "case_selected": a.case, "prompt_source": "cli_override" if a.prompt else "prompt_file",
        "device_requested": a.device, "device_used": str(pipe.device),
        "settings": {"width": 1024, "height": 1024, "steps": 30,
                     "guidance_scale": 7.0, "ip_adapter_scale": a.ip_adapter_scale,
                     "dtype": str(dtype), "batch_size": 1},
        "python": platform.python_version(), "platform": platform.platform(),
        "versions": {x: importlib.metadata.version(x) for x in
                     ("torch", "diffusers", "transformers", "huggingface-hub", "Pillow")},
        "mps_peak_memory_bytes": None,
        "mps_peak_memory_note": "Unavailable: no reliable process peak sampled by this runner",
        "records": [], "started_utc": datetime.now(timezone.utc).isoformat(),
    }
    path = a.output_dir / "manifest.json"
    path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    for entry in entries:
        start = time.monotonic()
        generator = torch.Generator(device="cpu").manual_seed(entry["seed"])
        result = pipe(prompt=entry["prompt"], ip_adapter_image=reference,
                      generator=generator, width=1024, height=1024,
                      num_inference_steps=30, guidance_scale=7.0).images[0]
        image_path = a.output_dir / f'{entry["id"]}-seed-{entry["seed"]}.png'
        result.save(image_path)
        manifest["records"].append({"id": entry["id"], "prompt": entry["prompt"],
                                    "seed": entry["seed"], "file": image_path.name,
                                    "sha256": digest(image_path), "size": list(result.size),
                                    "generation_seconds": round(time.monotonic() - start, 3),
                                    "mps_allocated_bytes_after_generation":
                                    torch.mps.current_allocated_memory() if a.device == "mps" else None})
        path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    manifest["status"] = "generated_unreviewed"
    manifest["ended_utc"] = datetime.now(timezone.utc).isoformat()
    path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
