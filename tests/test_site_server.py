"""Check the local site's evidence boundaries and truthful status reporting."""

from __future__ import annotations

import importlib.util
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
    connection = HTTPConnection("127.0.0.1", server.server_address[1], timeout=3)
    try:
        connection.request(method, path)
        response = connection.getresponse()
        return response.status, response.getheader("Content-Type"), response.read()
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
