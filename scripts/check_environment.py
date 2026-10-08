"""Print setup evidence and return non-zero when core Week 1 tools are missing."""

from __future__ import annotations

import json

from hide_duck.config import load_environment
from hide_duck.environment import inspect_environment


def main() -> int:
    load_environment()
    report = inspect_environment()
    print(json.dumps(report.as_dict(), indent=2))
    required = (report.torch, report.ultralytics, report.wandb)
    if not all(required):
        print("Missing one or more training dependencies. See docs/setup.md.")
        return 1
    if not report.wandb_entity_set:
        print("WANDB_ENTITY is not configured.")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
