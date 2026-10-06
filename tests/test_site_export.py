"""Verify the static release includes only public evidence and works without an API."""

import importlib.util
import json
from pathlib import Path

import pytest

SOURCE = Path(__file__).resolve().parents[1] / "app" / "export_site.py"
SPEC = importlib.util.spec_from_file_location("site_export", SOURCE)
assert SPEC is not None and SPEC.loader is not None
exporter = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(exporter)


@pytest.fixture
def source_repository(tmp_path):
    root = tmp_path / "source"
    site = root / "app" / "site"
    site.mkdir(parents=True)
    (site / "index.html").write_text('<html data-site-mode="local"></html>', encoding="utf-8")
    (site / "app.js").write_text("/* site code */", encoding="utf-8")
    (site / ".env").write_text("SECRET=private", encoding="utf-8")
    (site / "model.pt").write_bytes(b"private model")
    docs = root / "docs"
    docs.mkdir()
    (docs / "research-phases.md").write_text(
        "# Phases\nExample: /Users/example/project and C:\\Users\\example\\project", encoding="utf-8"
    )
    (docs / "completion-plan.md").write_text("internal timetable", encoding="utf-8")
    return root


def test_static_release_has_truthful_status_and_no_private_files(source_repository, tmp_path):
    destination = exporter.export_site(tmp_path / "release", source_repository)
    assert 'data-site-mode="static"' in (destination / "index.html").read_text()
    assert (destination / ".nojekyll").is_file()
    assert not (destination / ".env").exists()
    assert not (destination / "model.pt").exists()
    assert not (destination / "source-docs" / "completion-plan.md.txt").exists()
    status = json.loads((destination / "project-status.json").read_text())
    assert status["mode"] == "static_documentation"
    assert status["baseline"]["live_inference"] is False
    assert status["smoke"]["available"] is False
    assert status["documents"] == [
        {"path": "research-phases.md", "url": "source-docs/research-phases.md.txt"}
    ]
    document = (destination / "source-docs" / "research-phases.md.txt").read_text()
    assert "example" not in document
    assert "<home>" in document


def test_export_does_not_overwrite_existing_files(source_repository, tmp_path):
    destination = tmp_path / "release"
    destination.mkdir()
    (destination / "keep.txt").write_text("keep", encoding="utf-8")
    with pytest.raises(FileExistsError):
        exporter.export_site(destination, source_repository)
    assert (destination / "keep.txt").read_text() == "keep"


def test_jpeg_export_removes_metadata_without_changing_pixel_stream(tmp_path):
    source = tmp_path / "raw.jpg"
    exif = b"\xff\xe1\x00\x08Exifxx"
    app0 = b"\xff\xe0\x00\x04ok"
    pixels = b"\xff\xda\x00\x02pixel-stream\xff\xd9"
    source.write_bytes(b"\xff\xd8" + exif + app0 + pixels)
    destination = tmp_path / "public" / "raw.jpg"
    exporter.copy_image(source, destination)
    assert destination.read_bytes() == b"\xff\xd8" + app0 + pixels


def test_corrupt_jpeg_is_rejected(tmp_path):
    source = tmp_path / "raw.jpg"
    source.write_bytes(b"\xff\xd8broken")
    with pytest.raises(ValueError):
        exporter.copy_image(source, tmp_path / "public.jpg")
