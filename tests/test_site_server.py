"""Check the local site's evidence boundaries and truthful status reporting."""

from __future__ import annotations

import importlib.util
import io
import json
import threading
from http.client import HTTPConnection
from pathlib import Path

import pytest

SERVER_SOURCE = Path(__file__).resolve().parents[1] / "app" / "serve.py"
SPEC = importlib.util.spec_from_file_location("site_server", SERVER_SOURCE)
assert SPEC is not None and SPEC.loader is not None
site_server = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(site_server)


@pytest.fixture
def repository(tmp_path):
    site = tmp_path / "app" / "site"
    site.mkdir(parents=True)
    (site / "index.html").write_text("<h1>Documentation</h1>", encoding="utf-8")
    (site / ".env").write_text("SECRET=hidden", encoding="utf-8")
    docs = tmp_path / "docs"
    docs.mkdir()
    (docs / "data-guide.md").write_text("# Reviewed annotations", encoding="utf-8")
    (docs / "private.md").write_text("not allowlisted", encoding="utf-8")
    (tmp_path / ".env").write_text("SECRET=hidden", encoding="utf-8")
    report_directory = tmp_path / "outputs" / "smoke" / "detector"
    report_directory.mkdir(parents=True)
    (report_directory / "report.json").write_text(
        json.dumps(
            {
                "checkpoint": "C:\\private\\models\\yolo11n.pt",
                "image": "C:\\private\\duck.jpg",
                "detections": 4,
                "unknown_private_field": "hidden",
            }
        ),
        encoding="utf-8",
    )
    return tmp_path


@pytest.fixture
def running_server(repository):
    server = site_server.SiteServer(("127.0.0.1", 0), repository)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield server
    server.shutdown()
    server.server_close()
    thread.join(timeout=2)


def request(server, path, method="GET"):
    status, headers, body = exchange(server, path, method)
    return status, headers.get("Content-Type"), body


def exchange(server, path, method="GET", body=None, headers=None):
    connection = HTTPConnection("127.0.0.1", server.server_address[1], timeout=3)
    try:
        connection.request(method, path, body=body, headers=headers or {})
        response = connection.getresponse()
        return response.status, dict(response.getheaders()), response.read()
    finally:
        connection.close()


def test_status_distinguishes_recorded_smoke_from_baseline(running_server):
    status, _, body = request(running_server, "/api/status")
    payload = json.loads(body)
    assert status == 200
    assert payload["baseline"] == {
        "configured": False,
        "state": "not_trained",
        "live_inference": False,
    }
    assert payload["smoke"]["report_available"] is True
    assert payload["smoke"]["available"] is False
    assert payload["smoke"]["raw_image_available"] is False
    assert payload["smoke"]["prediction_available"] is False
    assert all(candidate["available"] is False for candidate in payload["candidates"])


def test_report_removes_private_paths_and_unknown_fields(running_server):
    status, content_type, body = request(running_server, "/evidence/smoke-report.json")
    report = json.loads(body)
    assert status == 200
    assert content_type.startswith("application/json")
    assert report["checkpoint"] == "yolo11n.pt"
    assert report["detections"] == 4
    assert report["not_a_duck_baseline"] is True
    assert "image" not in report
    assert "unknown_private_field" not in report
    assert b"private" not in body


@pytest.mark.parametrize(
    "path",
    [
        "/.env",
        "/../.env",
        "/%2e%2e/.env",
        "/..%5c.env",
        "/docs/../.env",
        "/docs/private.md",
        "/docs/%2e%2e/.git/config",
        "/evidence/candidates/../manifest.json",
        "/evidence/candidates/05.png",
    ],
)
def test_private_and_unlisted_paths_are_not_served(running_server, path):
    status, _, body = request(running_server, path)
    assert status == 404
    assert b"hidden" not in body


def test_allowed_document_and_static_index_are_served(running_server):
    status, content_type, body = request(running_server, "/docs/data-guide.md")
    assert status == 200
    assert content_type == "text/plain; charset=utf-8"
    assert body == b"# Reviewed annotations"
    assert request(running_server, "/")[0] == 200
    assert request(running_server, "/", method="HEAD")[2] == b""


def test_missing_recorded_image_returns_not_found(running_server):
    assert request(running_server, "/evidence/raw-image.jpg")[0] == 404
    assert request(running_server, "/evidence/smoke-prediction.jpg")[0] == 404


def test_invalid_report_is_unavailable(repository):
    (repository / site_server.REPORT_PATH).write_text("not JSON", encoding="utf-8")
    assert site_server.read_public_report(repository) is None
    assert site_server.project_status(repository)["smoke"]["report_available"] is False


def test_containment_rejects_file_outside_root(tmp_path):
    root = tmp_path / "site"
    root.mkdir()
    outside = tmp_path / "secret.txt"
    outside.write_text("secret", encoding="utf-8")
    assert site_server.contained_file(root, "../secret.txt") is None
    assert site_server.contained_file(root, str(outside)) is None


def test_experiment_registry_and_sanitised_manifest(running_server, repository):
    batch_id = "sdxl-ip-adapter-feasibility-retry1"
    directory = repository / "outputs" / "generator" / batch_id
    directory.mkdir(parents=True)
    (directory / "candidate.png").write_bytes(b"image fixture")
    (directory / "manifest.json").write_text(
        json.dumps(
            {
                "status": "generated_unreviewed",
                "checkpoint": "C:\\private\\model.pt",
                "records": [{"id": "partial-occlusion", "file": "candidate.png", "seed": 9}],
            }
        ),
        encoding="utf-8",
    )
    status, _, body = request(running_server, "/api/experiments")
    assert status == 200
    batch = next(item for item in json.loads(body)["batches"] if item["id"] == batch_id)
    assert batch["image_count"] == 1
    assert batch["records"][0]["review_status"] == "pending"
    status, content_type, body = request(
        running_server, f"/evidence/generation/{batch_id}/manifest.json"
    )
    assert status == 200
    assert content_type.startswith("application/json")
    assert b"private" not in body
    assert (
        request(running_server, f"/evidence/generation/{batch_id}/candidate.png")[2]
        == b"image fixture"
    )


@pytest.mark.parametrize(
    "path",
    [
        "/evidence/generation/unknown/manifest.json",
        "/evidence/generation/llamagen-xl-stage2-512/manifest.json",
        "/evidence/generation/../.env",
        "/evidence/generation/llamagen-xl-stage2-512/%2e%2e/%2e%2e/.env",
    ],
)
def test_missing_and_traversed_generation_routes_return_not_found(running_server, path):
    assert request(running_server, path)[0] == 404


def test_clean_checkout_serves_tracked_public_evidence(running_server, repository):
    site = repository / "app" / "site"
    directory = site / "evidence"
    directory.mkdir()
    (directory / "raw-image.jpg").write_bytes(b"public raw image")
    (directory / "smoke-prediction.jpg").write_bytes(b"public prediction")
    (directory / "smoke-report.json").write_text(
        json.dumps(
            {
                "checkpoint": "yolo11n.pt",
                "detections": 4,
                "evidence_kind": "recorded_generic_detector_smoke",
                "not_a_duck_baseline": True,
            }
        ),
        encoding="utf-8",
    )
    (repository / site_server.REPORT_PATH).unlink()
    assert request(running_server, "/evidence/raw-image.jpg")[2] == b"public raw image"
    assert request(running_server, "/evidence/smoke-prediction.jpg")[2] == b"public prediction"
    status = json.loads(request(running_server, "/api/status")[2])
    assert status["smoke"]["available"] is True
    assert status["baseline"]["live_inference"] is False
    report = json.loads(request(running_server, "/evidence/smoke-report.json")[2])
    assert report["checkpoint"] == "yolo11n.pt"
    assert report["not_a_duck_baseline"] is True

    batch_id = "sdxl-ip-adapter-feasibility-retry1"
    route = f"evidence/generation/{batch_id}"
    batch = site / route
    batch.mkdir(parents=True)
    (batch / "candidate.png").write_bytes(b"public candidate")
    summary = {
        "id": batch_id,
        "family": "sdxl",
        "title": "SDXL / retry 1",
        "manifest_status": "generated_unreviewed",
        "manifest_url": f"{route}/manifest.json",
        "image_count": 1,
        "record_count": 1,
        "settings": {},
        "metadata": {},
        "records": [
            {
                "id": "partial-occlusion",
                "available": True,
                "image_url": f"{route}/candidate.png",
                "review_status": "pending",
            }
        ],
    }
    (batch / "manifest.json").write_text(json.dumps(summary), encoding="utf-8")
    assert request(running_server, f"/{route}/manifest.json")[0] == 200
    assert request(running_server, f"/{route}/candidate.png")[2] == b"public candidate"
    registry = json.loads(request(running_server, "/api/experiments")[2])
    assert next(item for item in registry["batches"] if item["id"] == batch_id) == summary


def post_image(
    server, body=b"photo", content_type="image/png", extra_headers=None, *, path="/api/predict"
):
    connection = HTTPConnection("127.0.0.1", server.server_address[1], timeout=5)
    try:
        connection.request(
            "POST",
            path,
            body=body,
            headers={"Content-Type": content_type, **(extra_headers or {})},
        )
        response = connection.getresponse()
        return response.status, json.loads(response.read())
    finally:
        connection.close()


def test_detector_endpoint_reports_disconnected_and_refuses_upload(running_server):
    status, _, body = request(running_server, "/api/detector")
    assert status == 200
    assert json.loads(body)["configured"] is False
    assert json.loads(body)["server_available"] is True
    assert json.loads(body)["checkpoint_loaded"] is False
    assert post_image(running_server)[0] == 503


@pytest.fixture
def live_server(repository):
    from hide_duck.inference import BoundingBox, Prediction, Timing

    class TestDetector:
        checkpoint = Path("private/checkpoint/best.pt")
        version = "sha256:fixture"
        device = "cpu"
        confidence = 0.25
        iou = 0.7
        image_size = 640

        def predict(self, image):
            from PIL import Image

            with Image.open(io.BytesIO(image)) as photo:
                width, height = photo.size
            return Prediction(
                "test-only detector",
                self.version,
                width,
                height,
                [BoundingBox(1, 1, 20, 20, "duck", 0.8)],
                Timing(1, 2, 3),
            )

    server = site_server.SiteServer(("127.0.0.1", 0), repository, detector=TestDetector())
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield server
    server.shutdown()
    server.server_close()
    thread.join(timeout=2)


def test_live_prediction_returns_png_identity_settings_and_no_stored_upload(
    live_server, repository
):
    import base64

    from PIL import Image

    buffer = io.BytesIO()
    Image.new("RGB", (32, 24), "grey").save(buffer, format="PNG")
    before = set(repository.rglob("*"))
    status, payload = post_image(live_server, buffer.getvalue())
    assert status == 200
    prediction = payload["prediction"]
    assert prediction["checkpoint"] == "best.pt"
    assert prediction["settings"]["confidence"] == 0.25
    assert prediction["device"] == "cpu"
    assert len(prediction["input_sha256"]) == 64
    assert prediction["boxes"][0]["label"] == "duck"
    assert prediction["timing"] == {
        "preprocessing_ms": 1,
        "inference_ms": 2,
        "postprocessing_ms": 3,
    }
    assert all(value >= 0 for value in prediction["server_timing"].values())
    assert prediction["server_timing"]["total_ms"] >= sum(
        prediction["server_timing"][key]
        for key in ("upload_read_ms", "prediction_ms", "rendering_ms")
    )
    assert base64.b64decode(payload["annotated_png"]).startswith(b"\x89PNG")
    assert set(repository.rglob("*")) == before
    assert b"private" not in request(live_server, "/api/detector")[2]
    assert json.loads(request(live_server, "/api/detector")[2])["checkpoint_loaded"] is True
    assert json.loads(request(live_server, "/api/status")[2])["baseline"]["live_inference"]


def test_annotation_confidence_is_passed_per_request_and_reported(live_server):
    from PIL import Image

    buffer = io.BytesIO()
    Image.new("RGB", (32, 24), "grey").save(buffer, format="PNG")
    original_predict = live_server.detector.predict
    supplied_confidences = []

    def predict(image, *, confidence=None):
        supplied_confidences.append(confidence)
        return original_predict(image)

    live_server.detector.predict = predict
    status, payload = post_image(
        live_server, buffer.getvalue(), path="/api/predict?confidence=0.10"
    )
    assert status == 200
    assert supplied_confidences == [0.1]
    assert payload["prediction"]["settings"]["confidence"] == 0.1
    assert live_server.detector.confidence == 0.25
    assert json.loads(request(live_server, "/api/detector")[2])["confidence"] == 0.25
    status, payload = post_image(live_server, buffer.getvalue())
    assert status == 200
    assert supplied_confidences == [0.1, None]
    assert payload["prediction"]["settings"]["confidence"] == 0.25


@pytest.mark.parametrize(
    "query",
    [
        "confidence=nan",
        "confidence=inf",
        "confidence=-inf",
        "confidence=-0.01",
        "confidence=1.01",
        "confidence=",
        "confidence=invalid",
        "confidence",
        "confidence=%FF",
        "confidence=%",
        "confidence=0.1&confidence=0.2",
        "confidence=0.1&unknown=private-value",
        "unknown=private-value",
        "confidence=0.1&",
    ],
)
def test_prediction_rejects_invalid_duplicate_or_unknown_settings(live_server, query):
    def forbidden(_):
        pytest.fail("Invalid prediction settings must not reach the detector")

    live_server.detector.predict = forbidden
    status, payload = post_image(live_server, path=f"/api/predict?{query}")
    assert status == 400
    assert payload == {
        "error": "invalid_settings",
        "message": "Supply only one confidence value between 0 and 1.",
    }
    assert "private-value" not in json.dumps(payload)
    assert live_server.detector.confidence == 0.25
    assert live_server.prediction_slot.acquire(blocking=False)
    live_server.prediction_slot.release()


@pytest.mark.parametrize("confidence", ["0", "1"])
def test_prediction_confidence_parser_accepts_unit_interval_boundaries(confidence):
    assert site_server.prediction_confidence(f"confidence={confidence}") == float(confidence)


def test_live_upload_rejects_wrong_type_oversize_and_external_origin(live_server):
    assert post_image(live_server, content_type="text/plain")[0] == 415
    assert (
        post_image(live_server, extra_headers={"Content-Length": str(17 * 1024 * 1024)})[0] == 413
    )
    assert post_image(live_server, extra_headers={"Origin": "https://unrelated.example"})[0] == 403
    assert post_image(live_server, extra_headers={"Host": "unrelated.example"})[0] == 403


def test_live_upload_busy_is_retryable(live_server):
    live_server.prediction_slot.acquire()
    try:
        assert post_image(live_server)[0] == 429
    finally:
        live_server.prediction_slot.release()


def test_prediction_error_is_safe_and_releases_busy_slot(live_server):
    def fail(_):
        raise RuntimeError("private/checkpoint/internal-details")

    live_server.detector.predict = fail
    status, payload = post_image(live_server)
    assert status == 500
    assert "private" not in json.dumps(payload)
    assert live_server.prediction_slot.acquire(blocking=False)
    live_server.prediction_slot.release()


def test_pages_origin_can_check_checkpoint_and_run_prediction(live_server):
    from PIL import Image

    origin = site_server.GITHUB_PAGES_ORIGIN
    status, headers, body = exchange(live_server, "/api/detector", headers={"Origin": origin})
    assert status == 200
    assert json.loads(body)["checkpoint_loaded"] is True
    assert headers["Access-Control-Allow-Origin"] == origin
    assert headers["Vary"] == "Origin"
    assert "Access-Control-Allow-Credentials" not in headers
    buffer = io.BytesIO()
    Image.new("RGB", (32, 24), "grey").save(buffer, format="PNG")
    status, headers, body = exchange(
        live_server,
        "/api/predict",
        "POST",
        buffer.getvalue(),
        {"Origin": origin, "Content-Type": "image/png"},
    )
    assert status == 200
    assert json.loads(body)["prediction"]["boxes"][0]["label"] == "duck"
    assert headers["Access-Control-Allow-Origin"] == origin


@pytest.mark.parametrize(
    ("path", "method", "requested_headers"),
    [("/api/detector", "GET", ""), ("/api/predict", "POST", "content-type")],
)
def test_pages_preflight_allows_expected_api_requests(live_server, path, method, requested_headers):
    origin = site_server.GITHUB_PAGES_ORIGIN
    status, headers, body = exchange(
        live_server,
        path,
        "OPTIONS",
        headers={
            "Origin": origin,
            "Access-Control-Request-Method": method,
            "Access-Control-Request-Headers": requested_headers,
            "Access-Control-Request-Private-Network": "true",
        },
    )
    assert status == 204
    assert body == b""
    assert headers["Access-Control-Allow-Origin"] == origin
    assert method in headers["Access-Control-Allow-Methods"]
    assert headers["Access-Control-Allow-Headers"] == "Content-Type"
    assert headers["Access-Control-Allow-Private-Network"] == "true"


@pytest.mark.parametrize(
    "origin",
    [
        "https://unrelated.example",
        "https://holsoma.github.io.unrelated.example",
        "https://holsoma.github.io/other-project/",
        "http://holsoma.github.io",
        "null",
        "https://user:password@holsoma.github.io",
    ],
)
@pytest.mark.parametrize(
    ("path", "method"),
    [
        ("/api/detector", "GET"),
        ("/api/predict", "POST"),
        ("/api/predict", "OPTIONS"),
    ],
)
def test_unapproved_origins_cannot_read_api_upload_or_preflight(live_server, origin, path, method):
    status, headers, body = exchange(
        live_server,
        path,
        method,
        headers={"Origin": origin, "Access-Control-Request-Method": "POST"},
    )
    assert status == 403
    assert json.loads(body)["error"] == "wrong_origin"
    assert "Access-Control-Allow-Origin" not in headers
    assert "Access-Control-Allow-Private-Network" not in headers


@pytest.mark.parametrize("method", ["GET", "OPTIONS"])
def test_checkpoint_api_preserves_loopback_host_check(live_server, method):
    status, headers, _ = exchange(
        live_server,
        "/api/detector",
        method,
        headers={
            "Origin": site_server.GITHUB_PAGES_ORIGIN,
            "Host": "unrelated.example",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert status == 403
    assert "Access-Control-Allow-Origin" not in headers


def test_configured_preview_origin_and_same_origin_are_allowed(running_server):
    preview = "http://127.0.0.1:8080"
    running_server.allowed_origins = frozenset({preview, site_server.GITHUB_PAGES_ORIGIN})
    for origin in (preview, f"http://127.0.0.1:{running_server.server_address[1]}"):
        status, headers, _ = exchange(running_server, "/api/detector", headers={"Origin": origin})
        assert status == 200
        assert headers["Access-Control-Allow-Origin"] == origin


@pytest.mark.parametrize(
    ("requested_method", "requested_headers"),
    [("DELETE", "content-type"), ("POST", "authorization"), ("POST", "content-type,x-custom")],
)
def test_preflight_rejects_unexpected_methods_and_headers(
    live_server, requested_method, requested_headers
):
    status, _, body = exchange(
        live_server,
        "/api/predict",
        "OPTIONS",
        headers={
            "Origin": site_server.GITHUB_PAGES_ORIGIN,
            "Access-Control-Request-Method": requested_method,
            "Access-Control-Request-Headers": requested_headers,
        },
    )
    assert status == 403
    assert json.loads(body)["error"] == "preflight_rejected"


@pytest.mark.parametrize(
    "origin",
    [
        "*",
        "null",
        "https://example.com/page",
        "https://user@example.com",
        "https://example.com?q=1",
    ],
)
def test_allowed_origin_configuration_rejects_non_origins(repository, origin):
    with pytest.raises(ValueError, match="Allowed origins"):
        site_server.SiteServer(("127.0.0.1", 0), repository, allowed_origins=(origin,))


def test_server_keeps_pages_and_configured_preview_origins(repository):
    with site_server.SiteServer(
        ("127.0.0.1", 0), repository, allowed_origins=("http://127.0.0.1:8080",)
    ) as server:
        assert server.allowed_origins == {
            site_server.GITHUB_PAGES_ORIGIN,
            "http://127.0.0.1:8080",
        }


def test_presenter_directory_links_and_unconfigured_scoring(repository, running_server):
    for name in ("demo", "guide"):
        section = repository / "app/site" / name
        section.mkdir()
        (section / "index.html").write_text(f"<h1>{name}</h1>")
        status, headers, _ = exchange(running_server, "/" + name)
        assert status == 301 and headers["Location"] == "/" + name + "/"
        assert request(running_server, "/" + name + "/")[0] == 200
    status, _, body = request(running_server, "/api/demo")
    assert status == 200 and not any(json.loads(body)["available"].values())
    status, _, _ = exchange(running_server, "/api/demo/validation", "POST", headers={"Content-Type":"application/json"})
    assert status == 503


def test_presenter_serves_registered_actions_only(running_server):
    class Demo:
        def start(self, stage):
            assert stage == "diagnostic"
            return {"id":"demo-job", "stage":stage, "state":"running"}
    running_server.demo = Demo()
    route = "/api/demo/diagnostic"
    assert exchange(running_server, route, "POST", headers={"Content-Type":"text/plain"})[0] == 415
    assert exchange(running_server, route, "POST", b"{}", {"Content-Type":"application/json"})[0] == 400
    status, _, body = exchange(running_server, route, "POST", headers={"Content-Type":"application/json"})
    assert status == 202 and json.loads(body)["id"] == "demo-job"
