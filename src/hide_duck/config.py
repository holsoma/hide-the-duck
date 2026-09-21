"""Load project configuration with explicit environment-file handling."""

from __future__ import annotations

import argparse
import os
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]


def resolve_from_root(value: str | Path, root: Path = REPOSITORY_ROOT) -> Path:
    """Resolve a path consistently against the repository root."""
    path = Path(value).expanduser()
    return path.resolve() if path.is_absolute() else (root / path).resolve()


def load_environment(env_file: str | Path | None = None) -> Path:
    """Explicitly load an environment file without overriding shell variables."""
    path = resolve_from_root(env_file or ".env")
    load_dotenv(dotenv_path=path, override=False)
    return path


def load_config(config_path: str | Path, env_file: str | Path | None = None) -> dict[str, Any]:
    """Load YAML and add resolved runtime paths under the ``runtime`` key."""
    load_environment(env_file)
    path = resolve_from_root(config_path)
    with path.open(encoding="utf-8") as stream:
        config = yaml.safe_load(stream) or {}

    config["runtime"] = {
        "repository_root": str(REPOSITORY_ROOT),
        "data_dir": str(resolve_from_root(os.getenv("HIDE_DUCK_DATA_DIR", "data"))),
        "output_dir": str(resolve_from_root(os.getenv("HIDE_DUCK_OUTPUT_DIR", "outputs"))),
        "wandb_entity": os.getenv("WANDB_ENTITY"),
        "wandb_project": os.getenv("WANDB_PROJECT", "hide-the-duck"),
    }
    return config


def main() -> None:
    """Print a parsed configuration as a lightweight setup check."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config", type=Path, help="YAML configuration path")
    parser.add_argument("--env-file", type=Path, default=None)
    args = parser.parse_args()
    print(yaml.safe_dump(load_config(args.config, args.env_file), sort_keys=False))


if __name__ == "__main__":
    main()

