"""Verify probe profiles, cropping and provenance without importing the Mac model runtime."""

from __future__ import annotations

import hashlib
import importlib.util
import io
import json
from collections import Counter
from pathlib import Path

import pytest
from PIL import Image

SOURCE = Path(__file__).resolve().parents[1] / "scripts/generate_occlusion_probe.py"
SPEC = importlib.util.spec_from_file_location("occlusion_probe", SOURCE)
assert SPEC is not None and SPEC.loader is not None
probe = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(probe)


@pytest.fixture
def dataset(tmp_path):
    root = tmp_path / "dataset"
    records = []
    for index in range(10):
        image = Image.new("RGB", (100, 80), (20 + index, 70, 100))
        stream = io.BytesIO()
        image.save(stream, format="PNG")
        payload = stream.getvalue()
        image_id = hashlib.sha256(payload).hexdigest()
        record = {
            "id": image_id,
            "image_sha256": image_id,
            "captureGroup": f"train-group-{index % 2}",
            "split": "train",
            "annotationStatus": "labelled",
            "condition": "unobscured",
            "boxes": [[10, 10, 20 + index, 30 + index]],
            "width": 100,
            "height": 80,
            "mime": "image/png",
            "imagePath": f"images/train/duck_{image_id[:16]}.png",
        }
        path = root / record["imagePath"]
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(payload)
        records.append(record)
    write_manifest(root, {"source_kind": "real", "records": records})
    return root


def manifest(root):
    return json.loads((root / "dataset-manifest.json").read_text("utf-8"))


def write_manifest(root, value):
    (root / "dataset-manifest.json").write_text(json.dumps(value), "utf-8")


def test_plan_selects_largest_single_duck_and_computes_padded_crop(dataset, tmp_path):
    selected = manifest(dataset)["records"][-1]
    record = probe.build_plan(dataset, output_dir=tmp_path / "new-probe")
    reference = record["reference"]
    assert reference["original_sha256"] == selected["id"]
    assert reference["original_box_xyxy"] == [10, 10, 29, 39]
    assert reference["crop_xyxy"] == [7, 5, 32, 44]
    assert reference["model_input_size"] == [25, 39]
    assert reference["padding_fraction_per_side"] == 0.15
    assert len(reference["model_input_sha256"]) == 64
    assert reference["dataset_manifest_sha256"] == probe.flux.sha256(
        dataset / "dataset-manifest.json"
    )
    assert record["planned_generation_count"] == 12
    expected_counts = {"ordinary": 3, "partial": 3, "heavy": 3, "multiple": 3}
    assert Counter(case["condition"] for case in record["cases"]) == expected_counts
    assert record["condition_counts"] == expected_counts
    assert {case["seed"] for case in record["cases"]} == set(range(690001, 690013))
    assert len({case["id"] for case in record["cases"]}) == 12
    assert record["profile"] == "framing"
    assert record["version"] == 5 and record["revision"] == "occlusion-probe-v5"
    assert len({case["prompt"] for case in record["cases"]}) == 12
    assert set(record["case_intentions"]) == {case["id"] for case in record["cases"]}
    assert all(
        set(intention) == set(probe.FRAMING_INTENTION_FIELDS)
        for intention in record["case_intentions"].values()
    )
    assert not (tmp_path / "new-probe").exists()


@pytest.mark.parametrize(
    "profile,version,seed_start,count",
    [("control", 2, 660001, 6), ("varied", 3, 670001, 6), ("mixed", 4, 680001, 12)],
)
def test_previous_profiles_preserve_their_original_cases(
    dataset, profile, version, seed_start, count
):
    record = probe.build_plan(dataset, profile=profile)
    prompt_file = probe.ROOT / f"experiments/flux2-occlusion-probe-v{version}/prompts.json"
    assert record["cases"] == json.loads(prompt_file.read_text("utf-8"))
    assert {case["seed"] for case in record["cases"]} == set(range(seed_start, seed_start + count))
    assert record["profile"] == profile
    assert record["version"] == version and record["revision"] == f"occlusion-probe-v{version}"
    assert record["planned_generation_count"] == count
    expected_counts = (
        {"ordinary": 3, "partial": 3, "heavy": 3, "multiple": 2, "no-duck": 1}
        if profile == "mixed"
        else {"partial": 3, "heavy": 3}
    )
    assert record["condition_counts"] == expected_counts
    if profile == "control":
        assert record["case_intentions"] == {}
    else:
        assert len(record["case_intentions"]) == count
        expected_fields = (
            probe.MIXED_INTENTION_FIELDS if profile == "mixed" else probe.INTENTION_FIELDS
        )
        assert all(
            set(intention) == set(expected_fields)
            for intention in record["case_intentions"].values()
        )
    assert Path(record["output_dir"]).name.startswith(f"flux2-occlusion-probe-v{version}-")
    assert not Path(record["output_dir"]).exists()


def test_default_profile_has_a_separate_revision_and_output_directory(dataset):
    framing = probe.build_plan(dataset)
    mixed = probe.build_plan(dataset, profile="mixed")
    varied = probe.build_plan(dataset, profile="varied")
    control = probe.build_plan(dataset, profile="control")
    assert Path(framing["output_dir"]).name.startswith("flux2-occlusion-probe-v5-")
    assert len({record["prompt_file"] for record in (framing, mixed, varied, control)}) == 4
    all_cases = [case for record in (framing, mixed, varied, control) for case in record["cases"]]
    assert len({case["seed"] for case in all_cases}) == len(all_cases)
    assert len({case["id"] for case in all_cases}) == len(all_cases)


@pytest.mark.parametrize(
    "condition,distances",
    [
        ("ordinary", ["close", "medium", "wide"]),
        ("partial", ["close", "medium", "wide"]),
        ("heavy", ["close", "medium", "wide"]),
        ("multiple", ["close", "wide"]),
        ("no-duck", ["medium"]),
    ],
)
def test_mixed_profile_covers_distance_for_each_condition(dataset, condition, distances):
    record = probe.build_plan(dataset, profile="mixed")
    assert Counter(
        case["distance"] for case in record["cases"] if case["condition"] == condition
    ) == Counter(distances)
    assert {case["clutter"] for case in record["cases"]} == {"low", "moderate", "high"}
    assert len({case["background"] for case in record["cases"]}) >= 4
    assert any(case["distractors"] != "none" for case in record["cases"])


def test_framing_profile_covers_all_borders_and_distance_at_each_condition(dataset):
    record = probe.build_plan(dataset, profile="framing")
    cases = record["cases"]
    conditions = ("ordinary", "partial", "heavy", "multiple")
    assert [case["id"] for case in cases] == [
        f"occlusion-v5-{condition}-{index:03d}" for condition in conditions for index in range(1, 4)
    ]
    for condition in conditions:
        assert Counter(case["distance"] for case in cases if case["condition"] == condition) == {
            "close": 1,
            "medium": 1,
            "wide": 1,
        }
    assert {case["placement"] for case in cases} == {
        "left",
        "right",
        "top",
        "bottom",
        "top-left",
        "top-right",
        "bottom-left",
        "bottom-right",
    }
    assert {case["truncation"] for case in cases} == {"none"}
    assert {case["clutter"] for case in cases} == {"low", "moderate", "high"}
    assert len({case["background"] for case in cases}) >= 4
    assert any(case["distractors"] != "none" for case in cases)


@pytest.mark.parametrize(
    "fault",
    [
        "missing-framing",
        "blank-framing",
        "placement-type",
        "placement",
        "truncation",
        "placement-coverage",
        "distance-coverage",
    ],
)
def test_framing_manifest_rejects_missing_intentions_or_invalid_composition(
    dataset, tmp_path, monkeypatch, fault
):
    source = probe.ROOT / "experiments/flux2-occlusion-probe-v5/prompts.json"
    cases = json.loads(source.read_text("utf-8"))
    if fault == "missing-framing":
        cases[0].pop("framing")
    elif fault == "blank-framing":
        cases[0]["framing"] = " "
    elif fault == "placement-type":
        cases[0]["placement"] = 1
    elif fault == "placement":
        cases[0]["placement"] = "centre"
    elif fault == "truncation":
        cases[0]["truncation"] = "partial"
    elif fault == "placement-coverage":
        for case in cases:
            case["placement"] = "left"
    else:
        cases[0]["distance"] = cases[1]["distance"]
    fake_root = tmp_path / "root"
    changed_file = fake_root / "experiments/flux2-occlusion-probe-v5/prompts.json"
    changed_file.parent.mkdir(parents=True)
    changed_file.write_text(json.dumps(cases), "utf-8")
    monkeypatch.setattr(probe, "ROOT", fake_root)
    with pytest.raises(ValueError):
        probe.build_plan(dataset, output_dir=tmp_path / "probe")
    assert not (tmp_path / "probe").exists()


def test_invalid_profile_is_refused(dataset, tmp_path):
    with pytest.raises(ValueError, match="--profile"):
        probe.build_plan(dataset, profile="unknown", output_dir=tmp_path / "probe")
    assert not (tmp_path / "probe").exists()


def test_crop_is_clamped_to_oriented_image_bounds(dataset, tmp_path):
    value = manifest(dataset)
    value["records"][-1]["boxes"] = [[0, 0, 99, 79]]
    write_manifest(dataset, value)
    record = probe.build_plan(dataset, output_dir=tmp_path / "probe")
    assert record["reference"]["crop_xyxy"] == [0, 0, 100, 80]


def test_explicit_reference_and_full_reference_mode(dataset, tmp_path):
    chosen = manifest(dataset)["records"][0]
    record = probe.build_plan(
        dataset, reference_id=chosen["id"], full_reference=True, output_dir=tmp_path / "probe"
    )
    assert record["reference"]["source_id"] == chosen["id"]
    assert record["reference"]["crop_xyxy"] == [0, 0, 100, 80]
    assert record["reference"]["model_input_size"] == [100, 80]
    assert record["reference"]["padding_fraction_per_side"] == 0
    assert record["reference"]["mode"] == "full-reference"


def test_exif_orientation_defines_crop_coordinates(dataset, tmp_path):
    value = manifest(dataset)
    chosen = value["records"][-1]
    old_path = dataset / chosen["imagePath"]
    with Image.open(old_path) as image:
        exif = Image.Exif()
        exif[274] = 6
        buffer = io.BytesIO()
        image.save(buffer, format="PNG", exif=exif)
    payload = buffer.getvalue()
    image_id = hashlib.sha256(payload).hexdigest()
    chosen.update(
        id=image_id,
        image_sha256=image_id,
        width=80,
        height=100,
        boxes=[[10, 20, 50, 80]],
        imagePath=f"images/train/duck_{image_id[:16]}.png",
    )
    (dataset / chosen["imagePath"]).write_bytes(payload)
    old_path.unlink()
    write_manifest(dataset, value)
    record = probe.build_plan(dataset, reference_id=image_id, output_dir=tmp_path / "probe")
    assert record["reference"]["oriented_size"] == [80, 100]
    assert record["reference"]["crop_xyxy"] == [4, 11, 56, 89]
    with Image.open(io.BytesIO(probe._input_bytes(record["reference"]))) as cropped:
        assert cropped.size == (52, 78)
        assert not cropped.getexif()


@pytest.mark.parametrize("fault", ["bounds", "dimensions", "hash", "source-kind", "nontraining"])
def test_invalid_original_reference_or_metadata_is_refused(dataset, tmp_path, fault):
    value = manifest(dataset)
    chosen = value["records"][-1]
    if fault == "bounds":
        chosen["boxes"] = [[10, 10, 200, 50]]
    elif fault == "dimensions":
        chosen["width"] = 101
    elif fault == "hash":
        (dataset / chosen["imagePath"]).write_bytes(b"changed source")
    elif fault == "source-kind":
        value["source_kind"] = "synthetic"
    else:
        chosen["split"] = "val"
    write_manifest(dataset, value)
    with pytest.raises(ValueError):
        probe.build_plan(dataset, output_dir=tmp_path / "probe")
    assert not (tmp_path / "probe").exists()


@pytest.mark.parametrize("reference_id", ["short-id", "f" * 64])
def test_reference_override_is_restricted_to_selected_full_ids(dataset, reference_id):
    with pytest.raises(ValueError, match="reference-id"):
        probe.build_plan(dataset, reference_id=reference_id)


@pytest.mark.parametrize("profile", [None, "framing", "mixed", "varied", "control"])
def test_dry_run_cli_has_no_output_writes_or_model_calls(
    dataset, tmp_path, monkeypatch, capsys, profile
):
    def forbidden(*args):
        pytest.fail("Planning must not call the generator, model planner or downloader")

    for name in ("plan", "generate", "download_model"):
        monkeypatch.setattr(probe.flux, name, forbidden)
    before = {str(path): path.read_bytes() for path in tmp_path.rglob("*") if path.is_file()}
    output = tmp_path / "probe"
    args = ["--dataset", str(dataset), "--output-dir", str(output)]
    if profile is not None:
        args.extend(["--profile", profile])
    assert probe.main(args) == 0
    record = json.loads(capsys.readouterr().out)
    assert record["status"] == "planned" and record["profile"] == (profile or "framing")
    assert not output.exists()
    assert before == {
        str(path): path.read_bytes() for path in tmp_path.rglob("*") if path.is_file()
    }


def fake_generate(record, *, fail=False):
    root = Path(record["output_dir"])
    root.mkdir()
    for case in record["cases"]:
        path = root / f"{case['id']}-seed-{case['seed']}.png"
        Image.new("RGB", (16, 16), "yellow").save(path, format="PNG")
        record["images"].append(
            {"id": case["id"], "path": path.name, "review_status": "unreviewed"}
        )
        if fail:
            record["status"] = "failed"
            probe.flux.write_manifest(record)
            raise RuntimeError("controlled probe failure")
    record["status"] = "generated_unreviewed"
    probe.flux.write_manifest(record)


@pytest.mark.parametrize("full_reference", [False, True])
@pytest.mark.parametrize("profile", ["framing", "mixed", "varied", "control"])
def test_run_saves_derived_reference_and_profile_cases_with_original_provenance(
    dataset, tmp_path, monkeypatch, full_reference, profile
):
    calls = []

    def generate(record):
        calls.append(record)
        fake_generate(record)

    monkeypatch.setattr(probe.flux, "generate", generate)
    record = probe.build_plan(
        dataset, profile=profile, full_reference=full_reference, output_dir=tmp_path / "probe"
    )
    reference = record["reference"]
    original = Path(reference["original_path"]).read_bytes()
    probe.run_probe(record)
    assert Path(reference["original_path"]).read_bytes() == original
    output = Path(record["output_dir"])
    assert probe.flux.sha256(output / "reference-input.png") == reference["model_input_sha256"]
    with Image.open(output / "reference-input.png") as image:
        assert list(image.size) == reference["model_input_size"]
    saved = json.loads((output / "probe-plan.json").read_text())
    generated = json.loads((output / "images/manifest.json").read_text())
    assert saved["status"] == generated["status"] == "generated_unreviewed"
    expected_count = 12 if profile in {"framing", "mixed"} else 6
    assert len(calls) == 1 and len(calls[0]["cases"]) == expected_count
    assert len(generated["images"]) == expected_count
    assert generated["reference"]["source_id"] == reference["original_sha256"]
    assert generated["reference"]["sha256"] == reference["model_input_sha256"]
    assert generated["reference"]["derived_from"] == reference
    assert generated["runtime"]["steps"] == 4 and generated["runtime"]["guidance"] == 1
    assert generated["probe"]["profile"] == profile
    assert generated["probe"]["version"] == record["version"]
    assert generated["probe"]["revision"] == record["revision"]
    assert generated["probe"]["planned_generation_count"] == expected_count
    assert generated["probe"]["condition_counts"] == record["condition_counts"]
    assert generated["probe"]["case_intentions"] == record["case_intentions"]
    assert generated["cases"] == record["cases"]
    if profile == "framing":
        for case in generated["cases"]:
            for field in ("placement", "framing", "truncation"):
                assert generated["probe"]["case_intentions"][case["id"]][field] == case[field]


def test_run_uses_the_prompt_file_recorded_in_the_plan(dataset, tmp_path, monkeypatch):
    record = probe.build_plan(dataset, profile="control", output_dir=tmp_path / "probe")
    fake_root = tmp_path / "root"
    selected_prompt_file = fake_root / "experiments/flux2-occlusion-probe-v2/prompts.json"
    selected_prompt_file.parent.mkdir(parents=True)
    selected_prompt_file.write_bytes(Path(record["prompt_file"]).read_bytes())
    record["prompt_file"] = str(selected_prompt_file)
    monkeypatch.setattr(probe, "ROOT", fake_root)
    runner_plan = probe.flux.plan
    used_files = []

    def capture_plan(args):
        used_files.append(args.prompts)
        return runner_plan(args)

    monkeypatch.setattr(probe.flux, "plan", capture_plan)
    monkeypatch.setattr(probe.flux, "generate", fake_generate)
    probe.run_probe(record)
    assert used_files == [selected_prompt_file]


def test_changed_selected_prompt_file_is_refused_before_generation(dataset, tmp_path, monkeypatch):
    record = probe.build_plan(dataset, profile="varied", output_dir=tmp_path / "probe")
    fake_root = tmp_path / "root"
    selected_prompt_file = fake_root / "experiments/flux2-occlusion-probe-v3/prompts.json"
    selected_prompt_file.parent.mkdir(parents=True)
    selected_prompt_file.write_text("[]", "utf-8")
    record["prompt_file"] = str(selected_prompt_file)
    monkeypatch.setattr(probe, "ROOT", fake_root)

    def forbidden(*args):
        pytest.fail("Changed prompts must not reach the model planner or generator")

    monkeypatch.setattr(probe.flux, "plan", forbidden)
    monkeypatch.setattr(probe.flux, "generate", forbidden)
    with pytest.raises(ValueError, match="prompts changed after planning"):
        probe.run_probe(record)
    saved = json.loads((Path(record["output_dir"]) / "probe-plan.json").read_text())
    assert saved["status"] == "failed"
    assert not (Path(record["output_dir"]) / "images").exists()


@pytest.mark.parametrize("field", ["profile", "version", "revision", "prompt_file"])
def test_run_refuses_a_plan_with_mismatched_profile_provenance(dataset, tmp_path, field):
    output = tmp_path / "probe"
    record = probe.build_plan(dataset, output_dir=output)
    record[field] = {
        "profile": "control",
        "version": 2,
        "revision": "occlusion-probe-v2",
        "prompt_file": str(probe.ROOT / "experiments/flux2-occlusion-probe-v2/prompts.json"),
    }[field]
    with pytest.raises(ValueError, match="registered profile"):
        probe.run_probe(record)
    assert not output.exists()


@pytest.mark.parametrize(
    "fault", ["count", "id", "condition", "seed", "intention", "blank-intention"]
)
def test_varied_manifest_rejects_mismatched_cases_or_missing_intentions(
    dataset, tmp_path, monkeypatch, fault
):
    source = probe.ROOT / "experiments/flux2-occlusion-probe-v3/prompts.json"
    cases = json.loads(source.read_text("utf-8"))
    if fault == "count":
        cases.pop()
    elif fault == "id":
        cases[0]["id"] = "occlusion-v3-partial-999"
    elif fault == "condition":
        cases[0]["condition"] = "heavy"
    elif fault == "seed":
        cases[0]["seed"], cases[1]["seed"] = cases[1]["seed"], cases[0]["seed"]
    elif fault == "intention":
        cases[0].pop("pose")
    else:
        cases[0]["visible_parts"] = " "
    fake_root = tmp_path / "root"
    changed_file = fake_root / "experiments/flux2-occlusion-probe-v3/prompts.json"
    changed_file.parent.mkdir(parents=True)
    changed_file.write_text(json.dumps(cases), "utf-8")
    monkeypatch.setattr(probe, "ROOT", fake_root)
    with pytest.raises(ValueError):
        probe.build_plan(dataset, profile="varied", output_dir=tmp_path / "probe")
    assert not (tmp_path / "probe").exists()


@pytest.mark.parametrize("field", probe.MIXED_INTENTION_FIELDS)
@pytest.mark.parametrize("value", [None, "", " ", 2])
def test_mixed_manifest_requires_all_nonempty_string_intentions(
    dataset, tmp_path, monkeypatch, field, value
):
    source = probe.ROOT / "experiments/flux2-occlusion-probe-v4/prompts.json"
    cases = json.loads(source.read_text("utf-8"))
    if value is None:
        cases[0].pop(field)
    else:
        cases[0][field] = value
    fake_root = tmp_path / "root"
    changed_file = fake_root / "experiments/flux2-occlusion-probe-v4/prompts.json"
    changed_file.parent.mkdir(parents=True)
    changed_file.write_text(json.dumps(cases), "utf-8")
    monkeypatch.setattr(probe, "ROOT", fake_root)
    with pytest.raises(ValueError, match="intentions|intention fields"):
        probe.build_plan(dataset, profile="mixed", output_dir=tmp_path / "probe")
    assert not (tmp_path / "probe").exists()


@pytest.mark.parametrize(
    "fault", ["count", "id", "condition", "seed", "distance", "clutter", "distance-coverage"]
)
def test_mixed_manifest_rejects_changed_case_identity_or_scenario_matrix(
    dataset, tmp_path, monkeypatch, fault
):
    source = probe.ROOT / "experiments/flux2-occlusion-probe-v4/prompts.json"
    cases = json.loads(source.read_text("utf-8"))
    if fault == "count":
        cases.pop()
    elif fault == "id":
        cases[0]["id"] = "occlusion-v4-ordinary-999"
    elif fault == "condition":
        cases[0]["condition"] = "heavy"
    elif fault == "seed":
        cases[0]["seed"], cases[1]["seed"] = cases[1]["seed"], cases[0]["seed"]
    elif fault == "distance":
        cases[0]["distance"] = "zoomed"
    elif fault == "clutter":
        cases[0]["clutter"] = "lots"
    else:
        cases[0]["distance"] = cases[1]["distance"]
    fake_root = tmp_path / "root"
    changed_file = fake_root / "experiments/flux2-occlusion-probe-v4/prompts.json"
    changed_file.parent.mkdir(parents=True)
    changed_file.write_text(json.dumps(cases), "utf-8")
    monkeypatch.setattr(probe, "ROOT", fake_root)
    with pytest.raises(ValueError):
        probe.build_plan(dataset, profile="mixed", output_dir=tmp_path / "probe")
    assert not (tmp_path / "probe").exists()


@pytest.mark.parametrize(
    "field", ["planned_generation_count", "condition_counts", "case_intentions"]
)
@pytest.mark.parametrize("profile", ["framing", "mixed"])
def test_run_refuses_changed_profile_metadata_before_writing(dataset, tmp_path, field, profile):
    output = tmp_path / "probe"
    record = probe.build_plan(dataset, profile=profile, output_dir=output)
    record[field] = {
        "planned_generation_count": 6,
        "condition_counts": {"partial": 3, "heavy": 3},
        "case_intentions": {},
    }[field]
    with pytest.raises(ValueError, match="counts and intentions"):
        probe.run_probe(record)
    assert not output.exists()


def test_failed_probe_keeps_completed_image_reference_and_manifests(
    dataset, tmp_path, monkeypatch, capsys
):
    monkeypatch.setattr(probe.flux, "generate", lambda record: fake_generate(record, fail=True))
    output = tmp_path / "failed-probe"
    assert probe.main(["--dataset", str(dataset), "--output-dir", str(output), "--run"]) == 1
    assert "controlled probe failure" in capsys.readouterr().err
    assert (output / "reference-input.png").is_file()
    assert len(list((output / "images").glob("*.png"))) == 1
    assert json.loads((output / "probe-plan.json").read_text())["status"] == "failed"
    assert json.loads((output / "images/manifest.json").read_text())["status"] == "failed"


def test_existing_probe_is_never_overwritten(dataset, tmp_path):
    output = tmp_path / "existing-probe"
    output.mkdir()
    keep = output / "keep.txt"
    keep.write_text("keep previous evidence")
    with pytest.raises(ValueError, match="already exists"):
        probe.build_plan(dataset, output_dir=output)
    assert keep.read_text() == "keep previous evidence"


def test_source_change_after_plan_is_refused_before_creating_output(dataset, tmp_path):
    output = tmp_path / "probe"
    record = probe.build_plan(dataset, output_dir=output)
    Path(record["reference"]["original_path"]).write_bytes(b"changed original")
    with pytest.raises(ValueError, match="SHA-256 changed"):
        probe.run_probe(record)
    assert not output.exists()
