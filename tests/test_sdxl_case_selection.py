import importlib.util
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/sdxl_ip_adapter_mac.py"
SPEC = importlib.util.spec_from_file_location("sdxl_case_runner", SCRIPT)
runner = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(runner)


@pytest.fixture
def entries():
    return [
        {"id": "partial-occlusion", "seed": 62001, "prompt": "original occlusion"},
        {"id": "small-clutter", "seed": 62002, "prompt": "original clutter"},
    ]


def test_default_selection_keeps_batch(entries):
    assert runner.select_entries(entries) == entries


def test_single_case_keeps_original_seed(entries):
    selected = runner.select_entries(entries, "small-clutter")
    assert len(selected) == 1
    assert selected[0]["seed"] == 62002


def test_override_does_not_modify_original_prompts(entries):
    selected = runner.select_entries(entries, "small-clutter", " detailed desk ")
    assert selected[0]["prompt"] == "detailed desk"
    assert entries[1]["prompt"] == "original clutter"


@pytest.mark.parametrize(
    "case,prompt",
    [
        ("unknown", None),
        (None, "override"),
        ("small-clutter", " "),
    ],
)
def test_invalid_selection_rejected(entries, case, prompt):
    with pytest.raises(ValueError):
        runner.select_entries(entries, case, prompt)
