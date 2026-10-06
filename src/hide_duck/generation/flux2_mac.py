"""Reproducible, low-memory FLUX.2 Klein reference-image editing on Apple Silicon."""

from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import platform
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
PROMPTS = ROOT / "experiments/flux2-klein-feasibility/prompts.json"
MODEL_REPO = "mlx-community/flux2-klein-4b-4bit"
MODEL_REVISION = "860e87183ceb29e39627c0612ebd66d8ea66e68c"
MFLUX_VERSION = "0.21.0"
MODEL_PATTERNS = ["text_encoder/*", "tokenizer/*", "transformer/*", "vae/*"]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_cases(path: Path) -> list[dict]:
    cases = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(cases, list) or not cases:
        raise ValueError("The prompt file must contain a non-empty list.")
    seen = set()
    for case in cases:
        if (
            not isinstance(case, dict)
            or not isinstance(case.get("id"), str)
            or not re.fullmatch(r"[a-z0-9-]+", case["id"])
        ):
            raise ValueError("Every prompt needs a filename-safe lowercase id.")
        if case["id"] in seen:
            raise ValueError("Prompt ids must be unique.")
        seen.add(case["id"])
        if not isinstance(case.get("prompt"), str) or not case["prompt"].strip():
            raise ValueError("Every case needs a non-empty prompt.")
        if type(case.get("seed")) is not int or not 0 <= case["seed"] < 2**32:
            raise ValueError("Every seed must be an integer between 0 and 4294967295.")
    return cases


def parser() -> argparse.ArgumentParser:
    result = argparse.ArgumentParser(description=__doc__)
    result.add_argument("--reference", type=Path, required=True, help="Training-only duck photo.")
    result.add_argument("--source-id", required=True, help="Stable id for reference provenance.")
    selection = result.add_mutually_exclusive_group()
    selection.add_argument("--case", help="One id in the prompt file; otherwise run all five.")
    selection.add_argument("--prompt", help="A custom image-edit instruction instead of the cases.")
    result.add_argument("--seed", type=int, default=63001, help="Seed for a custom prompt only.")
    result.add_argument("--prompts", type=Path, default=PROMPTS)
    result.add_argument("--width", type=int, default=768)
    result.add_argument("--height", type=int, default=768)
    result.add_argument(
        "--output-dir", type=Path, help="New directory; existing runs are never overwritten."
    )
    result.add_argument(
        "--run", action="store_true", help="Download cached weights and generate. Default: dry run."
    )
    return result


def plan(args: argparse.Namespace) -> dict:
    reference = args.reference.expanduser().resolve()
    if not reference.is_file():
        raise ValueError(f"Reference image does not exist: {reference}")
    if not args.source_id.strip():
        raise ValueError("--source-id must not be blank.")
    for dimension in (args.width, args.height):
        if not 256 <= dimension <= 1024 or dimension % 16:
            raise ValueError("Width and height must be multiples of 16 between 256 and 1024.")
    if args.prompt is not None:
        cases = [{"id": "custom", "seed": args.seed, "prompt": args.prompt.strip()}]
        if not cases[0]["prompt"] or not 0 <= args.seed < 2**32:
            raise ValueError("Custom prompt must not be blank and seed must be in [0, 2**32).")
    else:
        cases = load_cases(args.prompts)
        if args.case:
            cases = [case for case in cases if case["id"] == args.case]
            if not cases:
                raise ValueError(f"Unknown case: {args.case}")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    output = args.output_dir or ROOT / "outputs/generator/flux2-klein-4b" / stamp
    output = output.expanduser().resolve()
    if output.exists():
        raise ValueError(f"Output directory already exists; choose a new one: {output}")
    return {
        "status": "planned",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "model": {
            "base": "black-forest-labs/FLUX.2-klein-4B",
            "repo": MODEL_REPO,
            "revision": MODEL_REVISION,
            "quantization_bits": 4,
        },
        "runtime": {
            "backend": "mlx-metal",
            "mflux": MFLUX_VERSION,
            "low_ram": True,
            "mlx_cache_limit_gb": 1,
            "steps": 4,
            "guidance": 1.0,
            "width": args.width,
            "height": args.height,
        },
        "reference": {
            "path": str(reference),
            "source_id": args.source_id.strip(),
            "sha256": sha256(reference),
            "split_requirement": "train-only",
        },
        "output_dir": str(output),
        "cases": cases,
        "images": [],
    }


def download_model() -> str:
    from huggingface_hub import snapshot_download

    return snapshot_download(
        repo_id=MODEL_REPO, revision=MODEL_REVISION, allow_patterns=MODEL_PATTERNS, max_workers=2
    )


def build_command(record: dict, case: dict, model_path: str, output: Path) -> list[str]:
    runtime = record["runtime"]
    return [
        sys.executable,
        "-m",
        "mflux.models.flux2.cli.flux2_edit_generate",
        "--model",
        model_path,
        "--base-model",
        "flux2-klein-4b",
        "--image-paths",
        record["reference"]["path"],
        "--prompt",
        case["prompt"],
        "--seed",
        str(case["seed"]),
        "--steps",
        "4",
        "--guidance",
        "1.0",
        "--width",
        str(runtime["width"]),
        "--height",
        str(runtime["height"]),
        "--low-ram",
        "--mlx-cache-limit-gb",
        "1",
        "--make-conf",
        "--output",
        str(output),
    ]


def write_manifest(record: dict) -> None:
    output = Path(record["output_dir"]) / "manifest.json"
    temporary = output.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    temporary.replace(output)


def generate(record: dict) -> None:
    # Heavy dependencies are intentionally not imported for planning or unit tests.
    if platform.system() != "Darwin" or platform.machine() != "arm64":
        raise ValueError("Generation requires an Apple Silicon Mac; dry runs work elsewhere.")
    if importlib.metadata.version("mflux") != MFLUX_VERSION:
        raise ValueError("Use scripts/setup_flux2_mac.sh to install the pinned MFLUX version.")
    from PIL import Image

    with Image.open(record["reference"]["path"]) as image:
        if min(image.size) < 16:
            raise ValueError("The reference image must be at least 16 pixels on each side.")
        image.verify()
    # Leave headroom for weights, temporary downloads and macOS swap on first use.
    if shutil.disk_usage(ROOT).free < 6 * 1024**3:
        raise ValueError("Keep at least 6 GiB of free disk space before starting generation.")
    output_dir = Path(record["output_dir"])
    output_dir.mkdir(parents=True, exist_ok=False)
    record["status"] = "loading"
    record["runtime"]["python"] = platform.python_version()
    record["runtime"]["platform"] = platform.platform()
    record["runtime"]["versions"] = {
        package: importlib.metadata.version(package)
        for package in ("mflux", "mlx", "mlx-metal", "huggingface-hub", "transformers", "Pillow")
    }
    write_manifest(record)
    try:
        model_path = download_model()
        record["model"]["snapshot_path"] = model_path
        record["status"] = "generating"
        write_manifest(record)
        for case in record["cases"]:
            path = output_dir / f"{case['id']}-seed-{case['seed']}.png"
            print(f"\nGenerating {case['id']}: {case['prompt']}", flush=True)
            start = time.monotonic()
            # One subprocess per case: low-RAM mode discards encoders/transformer.
            # Reload cached weights for each prompt instead of reusing deleted modules.
            subprocess.run(build_command(record, case, model_path, path), check=True)
            if not path.is_file():
                raise RuntimeError("MFLUX stopped without saving an image; check its output above.")
            with Image.open(path) as image:
                if image.size != (record["runtime"]["width"], record["runtime"]["height"]):
                    raise RuntimeError(
                        "Generated image dimensions differ from the requested dimensions."
                    )
                image.verify()
            record["images"].append(
                {
                    "id": case["id"],
                    "seed": case["seed"],
                    "path": path.name,
                    "sha256": sha256(path),
                    "elapsed_seconds": round(time.monotonic() - start, 2),
                    "review_status": "unreviewed",
                }
            )
            write_manifest(record)
        record["status"] = "generated_unreviewed"
        write_manifest(record)
        print(f"\nDone. Images and manifest: {output_dir}", flush=True)
    except (Exception, KeyboardInterrupt) as exc:
        record["status"] = "failed"
        record["error"] = str(exc) or type(exc).__name__
        write_manifest(record)
        raise


def main(argv: list[str] | None = None) -> int:
    argument_parser = parser()
    args = argument_parser.parse_args(argv)
    try:
        record = plan(args)
        if args.run:
            generate(record)
        else:
            print(json.dumps(record, indent=2))
            print("Dry run only. Add --run to generate; no weights were downloaded.")
    except KeyboardInterrupt:
        print(
            "Generation interrupted. Completed images and manifest were preserved.", file=sys.stderr
        )
        return 130
    except (
        ValueError,
        OSError,
        RuntimeError,
        subprocess.CalledProcessError,
        importlib.metadata.PackageNotFoundError,
    ) as exc:
        argument_parser.exit(1, f"Error: {exc}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
