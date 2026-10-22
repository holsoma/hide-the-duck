from __future__ import annotations

import hashlib
import io
import json
import struct
import subprocess
import sys
import threading
import time
import zlib
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace

import pytest

from hide_duck.detection import predict
from hide_duck.inference import BoundingBox, Prediction, Timing


class FakeTensor:
    def __init__(self, values):
        self.values = values

    def detach(self):
        return self

    def cpu(self):
        return self

    def tolist(self):
        return self.values


class FakeModel:
    def __init__(self, coordinates=None, confidences=None, classes=None):
        self.names = {0: "duck"}
        self.task = "detect"
        self.coordinates = [] if coordinates is None else coordinates
        self.confidences = [] if confidences is None else confidences
        self.classes = [] if classes is None else classes
        self.calls = []
        self.active = 0
        self.maximum_active = 0
        self.count_lock = threading.Lock()

    def predict(self, **kwargs):
        with self.count_lock:
            self.active += 1
            self.maximum_active = max(self.maximum_active, self.active)
        time.sleep(0.005)
        self.calls.append(kwargs)
        image = kwargs["source"]
        result = SimpleNamespace(
            orig_shape=(image.height, image.width),
            boxes=SimpleNamespace(
                xyxy=FakeTensor(self.coordinates),
                conf=FakeTensor(self.confidences),
                cls=FakeTensor(self.classes),
            ),
            speed={"preprocess": 1.0, "inference": 2.0, "postprocess": 0.5},
        )
        with self.count_lock:
            self.active -= 1
        return [result]


def image_bytes(format="PNG", size=(100, 80), mode="RGB", orientation=None):
    from PIL import Image

    image = Image.new(mode, size, 0)
    output = io.BytesIO()
    extra = {}
    if orientation is not None:
        exif = Image.Exif()
        exif[274] = orientation
        extra["exif"] = exif
    image.save(output, format=format, **extra)
    return output.getvalue()


@pytest.fixture
def checkpoint(tmp_path):
    checkpoint = tmp_path / "best.pt"
    checkpoint.write_bytes(b"fake trained weights for adapter tests")
    return checkpoint


@pytest.fixture
def factory(monkeypatch, checkpoint):
    monkeypatch.setattr(predict, "select_device", lambda requested: "cpu")

    def build(model=None, **options):
        model = model or FakeModel()
        monkeypatch.setattr(predict, "_load_model", lambda path: model)
        return predict.UltralyticsDuckDetector(checkpoint, **options), model

    return build


def test_checkpoint_is_local_and_has_content_identity(factory, checkpoint):
    detector, _ = factory()
    assert detector.checkpoint == checkpoint.resolve()
    assert detector.version == f"sha256:{hashlib.sha256(checkpoint.read_bytes()).hexdigest()}"
    checkpoint.write_bytes(b"different weights")
    changed, _ = factory()
    assert changed.version != detector.version


def test_missing_checkpoint_never_loads_or_downloads(monkeypatch, tmp_path):
    def forbidden(*args):
        pytest.fail("Missing local weights must not call the model loader")

    monkeypatch.setattr(predict, "_load_model", forbidden)
    with pytest.raises(FileNotFoundError, match="does not exist"):
        predict.UltralyticsDuckDetector(tmp_path / "yolo11n.pt")


@pytest.mark.parametrize(
    "names,task",
    [
        ({0: "person", 1: "bird"}, "detect"),
        ({0: "duck", 1: "person"}, "detect"),
        ({0: "Duck"}, "detect"),
        ({0: "duck"}, "classify"),
    ],
)
def test_generic_or_incompatible_checkpoint_rejected(factory, names, task):
    model = FakeModel()
    model.names, model.task = names, task
    with pytest.raises(ValueError, match="exactly"):
        factory(model)


@pytest.mark.parametrize(
    "options",
    [
        {"confidence": float("nan")},
        {"confidence": float("inf")},
        {"confidence": -0.1},
        {"confidence": 1.1},
        {"iou": float("nan")},
        {"iou": True},
        {"image_size": 0},
        {"image_size": 640.0},
        {"image_size": True},
    ],
)
def test_config_rejects_invalid_values_before_model_load(factory, options):
    with pytest.raises(ValueError):
        factory(**options)


@pytest.mark.parametrize(
    "data",
    [b"", b"not an image", image_bytes("BMP"), image_bytes("PNG")[:30]],
    ids=["empty", "text", "bmp", "truncated-png"],
)
def test_invalid_images_never_reach_model(factory, data):
    detector, model = factory()
    with pytest.raises(ValueError):
        detector.predict(data)
    assert model.calls == []


def test_image_byte_limit(factory):
    detector, model = factory()
    with pytest.raises(ValueError, match="16 MiB"):
        detector.predict(b"0" * (predict.MAX_IMAGE_BYTES + 1))
    assert model.calls == []


def test_image_pixel_limit_checked_before_decompression(factory):
    def chunk(kind, content):
        return (
            struct.pack(">I", len(content))
            + kind
            + content
            + struct.pack(">I", zlib.crc32(kind + content))
        )

    data = b"\x89PNG\r\n\x1a\n"
    data += chunk(b"IHDR", struct.pack(">IIBBBBB", 24_001, 1000, 8, 2, 0, 0, 0))
    data += chunk(b"IDAT", zlib.compress(b"\0"))
    data += chunk(b"IEND", b"")
    detector, model = factory()
    with pytest.raises(ValueError, match="24 million"):
        detector.predict(data)
    assert model.calls == []


def test_no_detections_are_a_valid_prediction_and_no_upload_saved(factory, tmp_path):
    detector, model = factory()
    result = detector.predict(image_bytes())
    assert result.boxes == []
    assert (result.image_width, result.image_height) == (100, 80)
    assert result.timing.inference_ms == 2.0
    assert result.timing.preprocessing_ms >= 1.0
    assert result.timing.postprocessing_ms >= 0.5
    assert model.calls[0]["save"] is False
    assert model.calls[0]["save_txt"] is False
    assert model.calls[0]["source"].mode == "RGB"
    assert {path.name for path in tmp_path.iterdir()} == {"best.pt"}


def test_exif_orientation_used_for_detection_and_rendering(factory):
    from PIL import Image

    detector, model = factory()
    data = image_bytes("JPEG", size=(40, 60), orientation=6)
    result = detector.predict(data)
    assert (result.image_width, result.image_height) == (60, 40)
    assert model.calls[0]["source"].size == (60, 40)
    rendered = predict.render_prediction(data, result)
    with Image.open(io.BytesIO(rendered)) as image:
        assert image.format == "PNG"
        assert image.size == (60, 40)


def test_rgba_and_grayscale_convert_to_rgb(factory):
    detector, model = factory()
    for mode in ("RGBA", "L"):
        detector.predict(image_bytes(mode=mode))
        assert model.calls[-1]["source"].mode == "RGB"


def test_box_contract_clips_to_pixels_and_keeps_multiple_ducks(factory):
    model = FakeModel([[-0.001, 10, 100.001, 80], [20, 20, 50, 60]], [0.9, 0.5], [0, 0])
    detector, _ = factory(model)
    prediction = detector.predict(image_bytes())
    assert len(prediction.boxes) == 2
    assert prediction.boxes[0] == BoundingBox(0, 10, 100, 80, "duck", 0.9)
    assert prediction.boxes[1] == BoundingBox(20, 20, 50, 60, "duck", 0.5)
    assert prediction.as_dict()["boxes"][0]["label"] == "duck"


def test_request_confidence_controls_model_and_box_filter_without_changing_default(factory):
    model = FakeModel([[1, 1, 20, 20], [30, 30, 50, 50]], [0.15, 0.8], [0, 0])
    detector, _ = factory(model)
    data = image_bytes()
    assisted = detector.predict(data, confidence=0.1)
    assert [box.confidence for box in assisted.boxes] == [0.15, 0.8]
    assert model.calls[-1]["conf"] == 0.1
    assert detector.confidence == 0.25
    ordinary = detector.predict(data)
    assert [box.confidence for box in ordinary.boxes] == [0.8]
    assert model.calls[-1]["conf"] == 0.25
    assert detector.confidence == 0.25


@pytest.mark.parametrize("confidence", [0, 1])
def test_request_confidence_accepts_unit_interval_boundaries(factory, confidence):
    detector, model = factory()
    detector.predict(image_bytes(), confidence=confidence)
    assert model.calls[-1]["conf"] == confidence


@pytest.mark.parametrize(
    "confidence",
    [float("nan"), float("inf"), float("-inf"), -0.1, 1.1, True, "", "invalid", 10**400],
)
def test_request_confidence_rejected_before_image_decode_or_model_call(factory, confidence):
    detector, model = factory()
    with pytest.raises(ValueError, match="Confidence must be a finite number between 0 and 1"):
        detector.predict(b"not an image", confidence=confidence)
    assert model.calls == []
    assert detector.confidence == 0.25


def test_concurrent_confidence_overrides_keep_their_own_box_filters(factory):
    model = FakeModel([[1, 1, 20, 20], [30, 30, 50, 50]], [0.15, 0.8], [0, 0])
    detector, _ = factory(model)
    data = image_bytes()
    thresholds = [0.1, 0.4, 0.9, None] * 2

    def predict_at_threshold(confidence):
        return detector.predict(data, confidence=confidence)

    with ThreadPoolExecutor(max_workers=4) as executor:
        predictions = list(executor.map(predict_at_threshold, thresholds))
    assert [len(prediction.boxes) for prediction in predictions] == [2, 1, 0, 1] * 2
    assert sorted(call["conf"] for call in model.calls) == sorted([0.1, 0.4, 0.9, 0.25] * 2)
    assert model.maximum_active == 1
    assert detector.confidence == 0.25


@pytest.mark.parametrize(
    "coordinates,confidence,cls",
    [
        ([1, 1, float("nan"), 20], 0.9, 0),
        ([20, 1, 10, 20], 0.9, 0),
        ([101, 1, 120, 20], 0.9, 0),
        ([1, 1, 20, 20], float("nan"), 0),
        ([1, 1, 20, 20], 1.2, 0),
        ([1, 1, 20, 20], 0.9, 1),
    ],
)
def test_malformed_model_output_rejected(factory, coordinates, confidence, cls):
    detector, _ = factory(FakeModel([coordinates], [confidence], [cls]))
    with pytest.raises(RuntimeError):
        detector.predict(image_bytes())


def test_model_prediction_is_serialised_between_request_threads(factory):
    detector, model = factory()
    data = image_bytes()
    with ThreadPoolExecutor(max_workers=4) as executor:
        predictions = list(executor.map(detector.predict, [data] * 8))
    assert len(predictions) == 8
    assert model.maximum_active == 1


def test_renderer_checks_corresponding_image_dimensions(factory):
    detector, _ = factory()
    prediction = detector.predict(image_bytes())
    with pytest.raises(ValueError, match="dimensions"):
        predict.render_prediction(image_bytes(size=(20, 30)), prediction)
    invalid = Prediction(
        "duck", "test", 100, 80, [BoundingBox(1, 1, 110, 20, "duck", 0.7)], Timing(1, 1, 1)
    )
    with pytest.raises(ValueError, match="invalid duck box"):
        predict.render_prediction(image_bytes(), invalid)


@pytest.mark.parametrize(
    "cuda,mps,expected", [(True, True, "0"), (False, True, "mps"), (False, False, "cpu")]
)
def test_auto_device_selects_available_hardware(monkeypatch, cuda, mps, expected):
    torch = SimpleNamespace(
        cuda=SimpleNamespace(is_available=lambda: cuda, device_count=lambda: int(cuda)),
        backends=SimpleNamespace(mps=SimpleNamespace(is_available=lambda: mps)),
    )
    monkeypatch.setitem(sys.modules, "torch", torch)
    assert predict.select_device() == expected
    if not mps:
        with pytest.raises(ValueError, match="unavailable"):
            predict.select_device("mps")
    with pytest.raises(ValueError, match="unavailable"):
        predict.select_device("cuda:2")


def test_import_and_cli_help_need_no_ml_dependencies():
    code = (
        "import sys; from hide_duck.detection import predict; "
        "assert not any(name in sys.modules for name in ['torch', 'ultralytics', 'PIL']); "
        "sys.argv=['predict','--help']; predict.main()"
    )
    result = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, check=False
    )
    assert result.returncode == 0, result.stderr
    assert "--output" in result.stdout


def test_batch_cli_preserves_multiple_files_and_refuses_existing_output(
    factory,
    checkpoint,
    tmp_path,
):
    _, model = factory(FakeModel([[10, 10, 30, 40]], [0.8], [0]))
    source = tmp_path / "photos"
    source.mkdir()
    (source / "duck.jpg").write_bytes(image_bytes("JPEG"))
    (source / "duck.png").write_bytes(image_bytes())
    (source / "copy.png").write_bytes(image_bytes())
    output = tmp_path / "predictions"
    summary = predict.run_predictions(checkpoint, source, output)
    assert len(summary["images"]) == 3
    assert len(list(output.glob("*.png"))) == 3
    assert len(list(output.glob("*.json"))) == 3
    assert len(model.calls) == 3
    reports = [json.loads(path.read_text()) for path in output.glob("*.json")]
    assert {report["source_filename"] for report in reports} == {"duck.jpg", "duck.png", "copy.png"}
    assert all(report["version"].startswith("sha256:") for report in reports)
    assert all(report["boxes"][0]["label"] == "duck" for report in reports)
    original = {path.name: path.read_bytes() for path in output.iterdir()}
    with pytest.raises(ValueError, match="new or empty"):
        predict.run_predictions(checkpoint, source, output)
    assert original == {path.name: path.read_bytes() for path in output.iterdir()}
