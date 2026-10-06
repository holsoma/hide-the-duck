"""Serve the project documentation and recorded evidence without loading a model."""

from __future__ import annotations

import argparse
import importlib.util
import json
import mimetypes
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path, PureWindowsPath
from typing import Any
from urllib.parse import unquote, urlsplit

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
EXPERIMENT_SPEC = importlib.util.spec_from_file_location(
    "experiment_evidence", REPOSITORY_ROOT / "app" / "experiment_evidence.py"
)
assert EXPERIMENT_SPEC is not None and EXPERIMENT_SPEC.loader is not None
experiments = importlib.util.module_from_spec(EXPERIMENT_SPEC)
EXPERIMENT_SPEC.loader.exec_module(experiments)
DOCUMENTS = {
    name: f"docs/{name}"
    for name in (
        "index.md",
        "project-plan.md",
        "completion-plan.md",
        "research-phases.md",
        "generator-evidence.md",
        "weekly-plan.md",
        "week1-feasibility.md",
        "data-guide.md",
        "evaluation.md",
        "deployment.md",
        "experiments.md",
        "related-work.md",
        "repository-guide.md",
        "setup.md",
        "wandb.md",
        "sdxl-ip-adapter-mac.md",
        "llamagen-mac.md",
        "llamagen-512-mac.md",
    )
}
DOCUMENTS.update(
    {
        f"experiments/{name}": f"experiments/{name}"
        for name in (
            "README.md",
            "week1-llamagen-feasibility/results.md",
            "llamagen-512-feasibility/results.md",
            "llamagen-512-feasibility/audit.md",
            "sdxl-image-conditioned-feasibility/results.md",
        )
    }
)
EVIDENCE = {
    "/evidence/raw-image.jpg": "data/samples/duck-smoke.jpg",
    "/evidence/smoke-prediction.jpg": "outputs/smoke/detector/prediction.jpg",
}
CANDIDATES = {
    f"{index:02d}": (
        "experiments/week1-llamagen-feasibility/candidates/"
        f"candidate-{index:02d}-seed-{index + 11}.png"
    )
    for index in range(5)
}
REPORT_PATH = "outputs/smoke/detector/report.json"
PUBLIC_REPORT_FIELDS = (
    "checkpoint",
    "device_requested",
    "device_available",
    "elapsed_ms_including_initialisation",
    "detections",
    "torch_version",
    "ultralytics_version",
    "licence_review",
)


def contained_file(root: Path, relative: str) -> Path | None:
    """Return an existing file only if its resolved path stays below root."""
    if not relative or "\\" in relative or ":" in relative:
        return None
    parts = relative.split("/")
    if any(not part or part.startswith(".") for part in parts):
        return None
    root = root.resolve()
    try:
        candidate = root.joinpath(*parts).resolve()
        resolved_relative = candidate.relative_to(root)
    except (OSError, RuntimeError, ValueError):
        return None
    if any(part.startswith(".") for part in resolved_relative.parts):
        return None
    return candidate if candidate.is_file() else None


def read_public_report(root: Path) -> dict[str, Any] | None:
    """Read a known smoke report and omit private paths and unknown fields."""
    report_path = contained_file(root, REPORT_PATH)
    if report_path is None:
        return None
    try:
        report = json.loads(report_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return None
    if not isinstance(report, dict):
        return None
    public = {
        key: report[key]
        for key in PUBLIC_REPORT_FIELDS
        if key in report and isinstance(report[key], (str, int, float, bool, type(None)))
    }
    if isinstance(public.get("checkpoint"), str):
        public["checkpoint"] = PureWindowsPath(public["checkpoint"]).name
    public.update(
        evidence_kind="recorded_generic_detector_smoke",
        not_a_duck_baseline=True,
    )
    return public


def project_status(root: Path) -> dict[str, Any]:
    raw_available = contained_file(root, EVIDENCE["/evidence/raw-image.jpg"]) is not None
    prediction_available = (
        contained_file(root, EVIDENCE["/evidence/smoke-prediction.jpg"]) is not None
    )
    report_available = read_public_report(root) is not None
    return {
        "mode": "documentation",
        "baseline": {
            "configured": False,
            "state": "not_trained",
            "live_inference": False,
        },
        "smoke": {
            "available": raw_available and prediction_available and report_available,
            "kind": "recorded_generic_detector_smoke",
            "raw_image_available": raw_available,
            "prediction_available": prediction_available,
            "report_available": report_available,
            "raw_image_url": "/evidence/raw-image.jpg",
            "prediction_url": "/evidence/smoke-prediction.jpg",
            "report_url": "/evidence/smoke-report.json",
        },
        "candidates": [
            {
                "id": index,
                "available": contained_file(root, path) is not None,
                "url": f"/evidence/candidates/{index}.png",
            }
            for index, path in CANDIDATES.items()
        ],
        "documents": [
            {"path": name, "url": f"/docs/{name}"}
            for name, path in DOCUMENTS.items()
            if contained_file(root, path) is not None
        ],
    }


class SiteServer(ThreadingHTTPServer):
    def __init__(self, address: tuple[str, int], repository_root: Path):
        self.repository_root = repository_root.resolve()
        self.site_root = self.repository_root / "app" / "site"
        super().__init__(address, SiteHandler)


class SiteHandler(BaseHTTPRequestHandler):
    server: SiteServer

    def do_GET(self) -> None:
        self._dispatch(send_body=True)

    def do_HEAD(self) -> None:
        self._dispatch(send_body=False)

    def do_POST(self) -> None:
        self._json(
            {"error": "method_not_allowed", "message": "Live inference is not connected."},
            405,
            True,
        )

    def _dispatch(self, send_body: bool) -> None:
        try:
            path = unquote(urlsplit(self.path).path, errors="strict")
        except (UnicodeError, ValueError):
            self._not_found(send_body)
            return
        if "\\" in path or any(ord(character) < 32 for character in path):
            self._not_found(send_body)
            return

        root = self.server.repository_root
        if path == "/api/status":
            self._json(project_status(root), 200, send_body)
            return
        if path == "/api/experiments":
            self._json(experiments.experiment_registry(root), 200, send_body)
            return
        if path.startswith("/evidence/generation/"):
            parts = path.removeprefix("/evidence/generation/").split("/")
            if len(parts) != 2:
                self._not_found(send_body)
                return
            batch_id, name = parts
            if name == "manifest.json":
                manifest, _ = experiments.read_manifest(root, batch_id)
                if manifest is None:
                    self._not_found(send_body)
                else:
                    self._json(experiments.public_batch(root, batch_id), 200, send_body)
            else:
                self._file(experiments.generation_image(root, batch_id, name), send_body)
            return
        if path == "/evidence/smoke-report.json":
            report = read_public_report(root)
            if report is None:
                self._not_found(send_body)
            else:
                self._json(report, 200, send_body)
            return
        if path in EVIDENCE:
            self._file(contained_file(root, EVIDENCE[path]), send_body)
            return
        if path.startswith("/evidence/candidates/"):
            relative = {
                f"/evidence/candidates/{index}.png": candidate
                for index, candidate in CANDIDATES.items()
            }.get(path)
            self._file(contained_file(root, relative) if relative else None, send_body)
            return
        if path.startswith("/docs/"):
            relative = DOCUMENTS.get(path[len("/docs/") :])
            self._file(
                contained_file(root, relative) if relative else None,
                send_body,
                "text/plain; charset=utf-8",
            )
            return

        relative = "index.html" if path == "/" else path.removeprefix("/")
        self._file(contained_file(self.server.site_root, relative), send_body)

    def _file(self, path: Path | None, send_body: bool, content_type: str | None = None) -> None:
        if path is None:
            self._not_found(send_body)
            return
        try:
            body = path.read_bytes()
        except OSError:
            self._not_found(send_body)
            return
        content_type = content_type or mimetypes.guess_type(path.name)[0]
        self._response(body, content_type or "application/octet-stream", 200, send_body)

    def _json(self, value: dict[str, Any], status: int, send_body: bool) -> None:
        body = json.dumps(value, ensure_ascii=False, indent=2).encode("utf-8")
        self._response(body, "application/json; charset=utf-8", status, send_body)

    def _not_found(self, send_body: bool) -> None:
        self._json(
            {"error": "not_found", "message": "This evidence is unavailable."}, 404, send_body
        )

    def _response(self, body: bytes, content_type: str, status: int, send_body: bool) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-cache")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        if send_body:
            self.wfile.write(body)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1", help="Bind address (default: 127.0.0.1).")
    parser.add_argument("--port", type=int, default=8000, help="Port (default: 8000).")
    args = parser.parse_args()
    with SiteServer((args.host, args.port), REPOSITORY_ROOT) as server:
        actual_port = server.server_address[1]
        print(f"Hide the Duck documentation: http://{args.host}:{actual_port}", flush=True)
        print("Serving recorded evidence. A trained duck baseline is not connected.", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print("\nServer stopped.")


if __name__ == "__main__":
    main()
