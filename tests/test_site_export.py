"""Verify the static release includes only public evidence and works without an API."""

import importlib.util
import json
import re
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
    (site / "detector.html").write_text('<html data-site-mode="local"></html>', encoding="utf-8")
    (site / "annotator.html").write_text('<html data-site-mode="local"></html>', encoding="utf-8")
    training = site / "assets" / "training"
    training.mkdir(parents=True)
    (training / "summary.json").write_text('{"schema_version": 1}', encoding="utf-8")
    (site / ".env").write_text("SECRET=private", encoding="utf-8")
    (site / "model.pt").write_bytes(b"private model")
    docs = root / "docs"
    docs.mkdir()
    (docs / "research-phases.md").write_text(
        "# Phases\nExample: /Users/example/project and C:\\Users\\example\\project",
        encoding="utf-8",
    )
    (docs / "completion-plan.md").write_text("internal timetable", encoding="utf-8")
    return root


def test_static_release_has_truthful_status_and_no_private_files(source_repository, tmp_path):
    destination = exporter.export_site(tmp_path / "release", source_repository)
    assert 'data-site-mode="static"' in (destination / "index.html").read_text()
    assert 'data-site-mode="static"' in (destination / "detector.html").read_text()
    assert 'data-site-mode="static"' in (destination / "annotator.html").read_text()
    assert (destination / "assets/training/summary.json").is_file()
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
    registry = json.loads((destination / "experiment-evidence.json").read_text())
    assert len(registry["batches"]) == 5
    assert all(batch["manifest_status"] == "missing" for batch in registry["batches"])


def test_export_does_not_overwrite_existing_files(source_repository, tmp_path):
    destination = tmp_path / "release"
    destination.mkdir()
    (destination / "keep.txt").write_text("keep", encoding="utf-8")
    with pytest.raises(FileExistsError):
        exporter.export_site(destination, source_repository)
    assert (destination / "keep.txt").read_text() == "keep"


def test_export_versions_changed_assets_on_every_page_without_changing_source(
    source_repository, tmp_path
):
    site = source_repository / "app" / "site"
    html = (
        '<html data-site-mode="local"><link rel="stylesheet" href="styles.css">'
        '<script src="app.js" defer></script>'
        '<script src="https://example.com/remote.js"></script>'
        '<script src="missing.js"></script>'
        '<link rel="stylesheet" href="https://example.com/remote.css">'
        '<link rel="stylesheet" href="missing.css"></html>'
    )
    pages = ("index.html", "detector.html", "annotator.html")
    for name in pages:
        (site / name).write_text(html, encoding="utf-8")
    (site / "styles.css").write_text("body { color: green; }", encoding="utf-8")
    first = exporter.export_site(tmp_path / "first", source_repository)
    second = exporter.export_site(tmp_path / "same", source_repository)
    assert (first / "index.html").read_bytes() == (second / "index.html").read_bytes()
    (site / "app.js").write_text("/* updated site code */", encoding="utf-8")
    changed = exporter.export_site(tmp_path / "changed", source_repository)
    for name in pages:
        before = (first / name).read_text()
        after = (changed / name).read_text()
        script = re.search(r'src="(app\.js\?v=[a-f0-9]+)"', before)
        updated_script = re.search(r'src="(app\.js\?v=[a-f0-9]+)"', after)
        stylesheet = re.search(r'href="(styles\.css\?v=[a-f0-9]+)"', before)
        updated_stylesheet = re.search(r'href="(styles\.css\?v=[a-f0-9]+)"', after)
        assert script and updated_script and stylesheet and updated_stylesheet
        assert script[1] != updated_script[1]
        assert stylesheet[1] == updated_stylesheet[1]
        for unchanged in (
            'src="https://example.com/remote.js"', 'src="missing.js"',
            'href="https://example.com/remote.css"', 'href="missing.css"',
        ):
            assert unchanged in after
        assert (site / name).read_text() == html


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


def test_export_copies_only_recorded_generator_images_and_public_manifests(
    source_repository, tmp_path
):
    batch_id = "llamagen-xl-stage2-512"
    source = source_repository / "outputs" / "generator" / batch_id
    source.mkdir(parents=True)
    (source / "candidate.png").write_bytes(b"public image fixture")
    (source / "model.pt").write_bytes(b"private model")
    (source / "unlisted.png").write_bytes(b"unlisted image")
    (source / "manifest.json").write_text(
        json.dumps(
            {
                "checkpoint": {"filename": "model.pt", "path": "/Users/private/model.pt"},
                "records": [
                    {"id": "partial-occlusion", "output_path": "/Users/private/candidate.png"}
                ],
            }
        ),
        encoding="utf-8",
    )
    destination = exporter.export_site(tmp_path / "release", source_repository)
    registry = json.loads((destination / "experiment-evidence.json").read_text())
    batch = next(item for item in registry["batches"] if item["id"] == batch_id)
    assert batch["image_count"] == 1
    assert (destination / batch["records"][0]["image_url"]).read_bytes() == b"public image fixture"
    public_manifest = (destination / batch["manifest_url"]).read_text()
    assert "/Users/" not in public_manifest
    assert "private" not in public_manifest
    assert json.loads(public_manifest)["records"][0]["review_status"] == "pending"
    assert not (destination / "evidence" / "generation" / batch_id / "model.pt").exists()
    assert not (destination / "evidence" / "generation" / batch_id / "unlisted.png").exists()
