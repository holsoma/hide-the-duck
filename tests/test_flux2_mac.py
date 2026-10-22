import json
import subprocess
from pathlib import Path

import pytest

from hide_duck.generation import flux2_mac as flux


def arguments(tmp_path, *extra):
    reference = tmp_path / "duck.jpg"
    reference.write_bytes(b"reference content")
    return flux.parser().parse_args(
        [
            "--reference",
            str(reference),
            "--source-id",
            "duck_ref_01",
            "--output-dir",
            str(tmp_path / "run"),
            *extra,
        ]
    )


def test_plan_records_all_five_prompts_without_creating_output(tmp_path):
    record = flux.plan(arguments(tmp_path))
    assert len(record["cases"]) == 5
    assert record["model"]["revision"] == flux.MODEL_REVISION
    assert record["reference"]["sha256"] == flux.sha256(tmp_path / "duck.jpg")
    assert not Path(record["output_dir"]).exists()


def test_custom_prompt_and_seed_are_passed_to_edit_pipeline(tmp_path):
    record = flux.plan(arguments(tmp_path, "--prompt", "Put the duck in a kitchen", "--seed", "42"))
    command = flux.build_command(record, record["cases"][0], "/cached/model", tmp_path / "out.png")
    assert command[command.index("--prompt") + 1] == "Put the duck in a kitchen"
    assert command[command.index("--seed") + 1] == "42"
    assert command[command.index("--image-paths") + 1] == str(tmp_path / "duck.jpg")
    assert "mflux.models.flux2.cli.flux2_edit_generate" in command
    assert "--low-ram" in command
    assert command[command.index("--model") + 1] == "/cached/model"
    assert command[command.index("--base-model") + 1] == "flux2-klein-4b"


@pytest.mark.parametrize(
    "extra",
    [
        ["--width", "777"],
        ["--height", "128"],
        ["--width", "2048"],
        ["--case", "missing"],
        ["--prompt", " "],
        ["--source-id", " "],
        ["--prompt", "duck", "--seed", "-1"],
    ],
)
def test_invalid_arguments_fail_before_downloading(tmp_path, extra):
    with pytest.raises(ValueError):
        flux.plan(arguments(tmp_path, *extra))


def test_existing_outputs_are_never_overwritten(tmp_path):
    args = arguments(tmp_path)
    args.output_dir.mkdir()
    with pytest.raises(ValueError, match="already exists"):
        flux.plan(args)


def test_missing_reference_is_rejected(tmp_path):
    args = arguments(tmp_path)
    args.reference.unlink()
    with pytest.raises(ValueError, match="does not exist"):
        flux.plan(args)


@pytest.mark.parametrize(
    "cases",
    [
        [],
        [{"id": "../unsafe", "seed": 1, "prompt": "duck"}],
        [{"id": "duck", "seed": True, "prompt": "duck"}],
        [{"id": 123, "seed": 1, "prompt": "duck"}],
        [{"id": "duck", "seed": 1, "prompt": "duck"}] * 2,
    ],
)
def test_bad_prompt_files_are_rejected(tmp_path, cases):
    path = tmp_path / "prompts.json"
    path.write_text(json.dumps(cases))
    with pytest.raises(ValueError):
        flux.load_cases(path)


def test_main_dry_run_never_downloads(tmp_path, monkeypatch, capsys):
    args = arguments(tmp_path)
    monkeypatch.setattr(flux, "download_model", lambda: pytest.fail("dry run downloaded weights"))
    assert flux.main(["--reference", str(args.reference), "--source-id", args.source_id]) == 0
    assert "Dry run only" in capsys.readouterr().out


@pytest.mark.parametrize("outcome", ["success", "failure", "no-image"])
def test_generation_manifest_with_stubbed_model(tmp_path, monkeypatch, outcome):
    image_module = pytest.importorskip("PIL.Image")
    args = arguments(tmp_path, "--case", "small-clutter", "--width", "256", "--height", "256")
    image_module.new("RGB", (256, 256), "yellow").save(args.reference)
    record = flux.plan(args)
    monkeypatch.setattr(flux.platform, "system", lambda: "Darwin")
    monkeypatch.setattr(flux.platform, "machine", lambda: "arm64")
    # Avoid host discovery using subprocess.run, which is stubbed below.
    monkeypatch.setattr(flux.platform, "platform", lambda: "macOS-test-arm64")
    monkeypatch.setattr(flux.importlib.metadata, "version", lambda package: flux.MFLUX_VERSION)
    monkeypatch.setattr(flux, "download_model", lambda: "/cached/pinned/model")

    def fake_run(command, check):
        assert check
        if outcome == "failure":
            raise subprocess.CalledProcessError(1, command)
        if outcome == "success":
            image_module.new("RGB", (256, 256), "blue").save(command[-1])

    monkeypatch.setattr(flux.subprocess, "run", fake_run)
    if outcome == "success":
        flux.generate(record)
    else:
        with pytest.raises((RuntimeError, subprocess.CalledProcessError)):
            flux.generate(record)
    manifest = json.loads((args.output_dir / "manifest.json").read_text())
    if outcome == "success":
        assert manifest["status"] == "generated_unreviewed"
        assert len(manifest["images"]) == 1
        path = args.output_dir / manifest["images"][0]["path"]
        assert manifest["images"][0]["sha256"] == flux.sha256(path)
    else:
        assert manifest["status"] == "failed"
        assert manifest["error"]
