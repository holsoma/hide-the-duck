"""Serve project documentation and optionally a local duck detector."""

from __future__ import annotations

import argparse
import base64
import hashlib
import importlib.util
import json
import logging
import math
import mimetypes
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path, PureWindowsPath
from typing import Any
from urllib.parse import parse_qsl, unquote, urlsplit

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
        "diagnostic-workflow.md",
        "diagnostic-mac.md",
        "collection-plan.md",
        "generation-rationale.md",
        "evaluation-sf55-sf100.md",
        "generator-evidence.md",
        "weekly-plan.md",
        "week1-feasibility.md",
        "data-guide.md",
        "baseline.md",
        "occlusion-experiment.md",
        "synthetic-finetuning.md",
        "flux2-klein-mac.md",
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
            "flux2-klein-feasibility/report.md",
            "flux2-occlusion-pilot-20261022-review/results.md",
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
GITHUB_PAGES_ORIGIN = "https://holsoma.github.io"
API_METHODS = {
    "/api/demo": ("GET", "HEAD"),
    "/api/demo/diagnostic": ("POST",),
    "/api/demo/validation": ("POST",),
    "/api/status": ("GET", "HEAD"),
    "/api/detector": ("GET", "HEAD"),
    "/api/experiments": ("GET", "HEAD"),
    "/api/predict": ("POST",),
}


def prediction_confidence(query: str) -> float | None:
    """Read the sole supported prediction override without changing server defaults."""
    if not query:
        return None
    try:
        parameters = parse_qsl(
            query,
            keep_blank_values=True,
            strict_parsing=True,
            errors="strict",
            max_num_fields=1,
        )
        if len(parameters) != 1 or parameters[0][0] != "confidence":
            raise ValueError("Unknown prediction setting")
        confidence = float(parameters[0][1])
        if not math.isfinite(confidence) or not 0 <= confidence <= 1:
            raise ValueError("Confidence is outside the finite unit interval")
    except (ValueError, UnicodeError, OverflowError) as error:
        raise ValueError("Supply only one confidence value between 0 and 1.") from error
    return confidence


def normalise_origin(value: str) -> str:
    """Validate an HTTP origin, without accepting credentials, paths or wildcards."""
    try:
        parsed = urlsplit(value)
        port = parsed.port
    except ValueError as error:
        raise ValueError("Allowed origins must be complete HTTP or HTTPS origins") from error
    if (
        parsed.scheme not in {"http", "https"}
        or not parsed.hostname
        or parsed.username is not None
        or parsed.password is not None
        or parsed.path
        or parsed.query
        or parsed.fragment
        or any(character.isspace() for character in value)
        or "*" in value
    ):
        raise ValueError("Allowed origins must contain only a scheme, host and optional port")
    hostname = parsed.hostname.lower()
    if ":" in hostname:
        hostname = f"[{hostname}]"
    default_port = 80 if parsed.scheme == "http" else 443
    suffix = f":{port}" if port is not None and port != default_port else ""
    return f"{parsed.scheme}://{hostname}{suffix}"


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
        report_path = contained_file(root, "app/site/evidence/smoke-report.json")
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


def evidence_image(root: Path, route: str) -> Path | None:
    """Prefer original local evidence, then a tracked copy of a fixed public route."""
    relative = EVIDENCE.get(route)
    if relative is None:
        return None
    return contained_file(root, relative) or contained_file(root, f"app/site/{route.lstrip('/')}")


def project_status(root: Path) -> dict[str, Any]:
    raw_available = evidence_image(root, "/evidence/raw-image.jpg") is not None
    prediction_available = evidence_image(root, "/evidence/smoke-prediction.jpg") is not None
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
    def __init__(
        self,
        address: tuple[str, int],
        repository_root: Path,
        detector=None,
        allowed_origins: tuple[str, ...] = (),
        demo=None,
    ):
        self.repository_root = repository_root.resolve()
        self.site_root = self.repository_root / "app" / "site"
        self.detector = detector
        self.demo = demo
        self.allowed_origins = frozenset(
            normalise_origin(origin) for origin in (GITHUB_PAGES_ORIGIN, *allowed_origins)
        )
        self.prediction_slot = threading.BoundedSemaphore(1)
        super().__init__(address, SiteHandler)

    def detector_status(self) -> dict[str, Any]:
        """Return serving settings without exposing a model's private path."""
        if self.detector is None:
            return {
                "server_available": True,
                "checkpoint_loaded": False,
                "configured": False,
                "state": "not_connected",
                "live_inference": False,
                "backend": "local",
            }
        return {
            "server_available": True,
            "checkpoint_loaded": True,
            "configured": True,
            "state": "checkpoint_loaded",
            "live_inference": True,
            "backend": "local",
            "model": self.detector.checkpoint.name,
            "version": self.detector.version,
            "device": self.detector.device,
            "confidence": self.detector.confidence,
            "iou": self.detector.iou,
            "image_size": self.detector.image_size,
            "maximum_image_bytes": 16 * 1024 * 1024,
            "maximum_image_pixels": 24000000,
        }


class SiteHandler(BaseHTTPRequestHandler):
    server: SiteServer

    def do_GET(self) -> None:
        self._dispatch(send_body=True)

    def do_HEAD(self) -> None:
        self._dispatch(send_body=False)

    def do_OPTIONS(self) -> None:
        """Approve only explicit API methods and image-upload headers."""
        path = urlsplit(self.path).path
        methods = API_METHODS.get(path)
        if methods is None:
            self._not_found(True)
            return
        if not self._check_api_access(True):
            return
        requested_method = self.headers.get("Access-Control-Request-Method")
        requested_headers = {
            header.strip().lower()
            for header in self.headers.get("Access-Control-Request-Headers", "").split(",")
            if header.strip()
        }
        if requested_method not in methods or not requested_headers.issubset({"content-type"}):
            self._json(
                {"error": "preflight_rejected", "message": "This API request is not allowed."},
                403,
                True,
            )
            return
        extra_headers = {
            "Allow": ", ".join((*methods, "OPTIONS")),
            "Access-Control-Allow-Methods": ", ".join(methods),
            "Access-Control-Allow-Headers": "Content-Type",
            "Access-Control-Max-Age": "600",
        }
        if self.headers.get("Access-Control-Request-Private-Network") == "true":
            extra_headers["Access-Control-Allow-Private-Network"] = "true"
        self._response(b"", "application/json", 204, False, extra_headers)

    def do_POST(self) -> None:
        target = urlsplit(self.path)
        if target.path in ("/api/demo/diagnostic", "/api/demo/validation"):
            if not self._check_api_access(True):
                return
            if self.headers.get("Content-Type") != "application/json":
                self._json({"message": "Use the presenter dashboard to start scoring."}, 415, True)
                return
            if self.server.demo is None:
                self._json({"message": "No scoring run is configured."}, 503, True)
                return
            if target.query or self.headers.get("Transfer-Encoding") or self.headers.get("Content-Length", "0") != "0":
                self._json({"message": "This action uses the locally configured run."}, 400, True)
                return
            try:
                job = self.server.demo.start(target.path.rsplit("/", 1)[1])
            except (ValueError, RuntimeError) as error:
                self._json({"message": str(error)}, 409, True)
                return
            self._json(job, 202, True)
            return
        if target.path != "/api/predict":
            self._json(
                {"error": "method_not_allowed", "message": "Unknown upload endpoint."}, 405, True
            )
            return
        if not self._check_api_access(True):
            return
        try:
            confidence_override = prediction_confidence(target.query)
        except ValueError:
            self._json(
                {
                    "error": "invalid_settings",
                    "message": "Supply only one confidence value between 0 and 1.",
                },
                400,
                True,
            )
            return
        if self.server.detector is None:
            self._json(
                {
                    "error": "not_connected",
                    "message": "Start the local server with a duck checkpoint.",
                },
                503,
                True,
            )
            return
        if self.headers.get("Content-Type", "").split(";")[0] not in {"image/jpeg", "image/png"}:
            self._json({"error": "image_type", "message": "Choose a JPEG or PNG image."}, 415, True)
            return
        try:
            size = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            size = 0
        if not 0 < size <= 16 * 1024 * 1024 or self.headers.get("Transfer-Encoding"):
            self._json(
                {
                    "error": "image_size",
                    "message": "Choose a non-empty image no larger than 16 MB.",
                },
                413,
                True,
            )
            return
        if not self.server.prediction_slot.acquire(blocking=False):
            self._json(
                {
                    "error": "busy",
                    "message": "The detector is processing another image. Try again shortly.",
                },
                429,
                True,
            )
            return
        try:
            request_started = time.perf_counter()
            self.connection.settimeout(20)
            image = self.rfile.read(size)
            if len(image) != size:
                raise ValueError("The image upload was incomplete. Choose the image again.")
            upload_read_ms = (time.perf_counter() - request_started) * 1000
            prediction_started = time.perf_counter()
            confidence = (
                self.server.detector.confidence
                if confidence_override is None
                else confidence_override
            )
            if confidence_override is None:
                prediction = self.server.detector.predict(image)
            else:
                prediction = self.server.detector.predict(image, confidence=confidence_override)
            prediction_ms = (time.perf_counter() - prediction_started) * 1000
            from hide_duck.detection.predict import render_prediction

            rendering_started = time.perf_counter()
            annotated = render_prediction(image, prediction)
            rendering_ms = (time.perf_counter() - rendering_started) * 1000
            record = prediction.as_dict()
            record.update(
                checkpoint=self.server.detector.checkpoint.name,
                input_sha256=hashlib.sha256(image).hexdigest(),
                backend="local",
                device=self.server.detector.device,
                settings={
                    "confidence": confidence,
                    "iou": self.server.detector.iou,
                    "image_size": self.server.detector.image_size,
                },
                timing_note="Decoding plus model processing; excludes loading, queueing and PNG rendering.",
                server_timing={
                    "upload_read_ms": upload_read_ms,
                    "prediction_ms": prediction_ms,
                    "rendering_ms": rendering_ms,
                    "total_ms": (time.perf_counter() - request_started) * 1000,
                },
                server_timing_note=(
                    "Server total includes upload reading, prediction and PNG rendering; "
                    "excludes checkpoint loading, queueing, response encoding and transfer."
                ),
            )
            self._json(
                {
                    "prediction": record,
                    "annotated_png": base64.b64encode(annotated).decode("ascii"),
                },
                200,
                True,
            )
        except TimeoutError:
            self._json(
                {
                    "error": "upload_timeout",
                    "message": "The image upload timed out. Try a smaller image.",
                },
                408,
                True,
            )
        except ValueError as error:
            self._json({"error": "invalid_image", "message": str(error)}, 422, True)
        except Exception:
            logging.getLogger(__name__).exception("Duck prediction failed")
            self._json(
                {
                    "error": "prediction_failed",
                    "message": "Prediction failed. Check the local server and model settings.",
                },
                500,
                True,
            )
        finally:
            self.server.prediction_slot.release()

    def _dispatch(self, send_body: bool) -> None:
        try:
            path = unquote(urlsplit(self.path).path, errors="strict")
        except (UnicodeError, ValueError):
            self._not_found(send_body)
            return
        if "\\" in path or any(ord(character) < 32 for character in path):
            self._not_found(send_body)
            return

        if path.startswith("/api/") and not self._check_api_access(send_body):
            return

        root = self.server.repository_root
        if path == "/api/demo":
            status = self.server.demo.status() if self.server.demo else {
                "run_id": None, "available": {"diagnostic": False, "validation": False}, "job": None
            }
            self._json(status, 200, send_body)
            return
        if path == "/api/status":
            status = project_status(root)
            if self.server.detector is not None:
                status["mode"] = "local_detector"
                status["baseline"] = self.server.detector_status()
            self._json(status, 200, send_body)
            return
        if path == "/api/detector":
            self._json(self.server.detector_status(), 200, send_body)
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
                manifest, availability = experiments.read_manifest(root, batch_id)
                published = (
                    experiments.read_public_batch(root, batch_id)
                    if availability == "missing"
                    else None
                )
                if manifest is None and published is None:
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
            self._file(evidence_image(root, path), send_body)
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

        if path in ("/demo", "/guide"):
            self._response(b"", "text/plain", 301, False, {"Location": path + "/"})
            return
        relative = path.removeprefix("/")
        if path in ("/", "/demo/", "/guide/"):
            relative += "index.html"
        self._file(contained_file(self.server.site_root, relative), send_body)

    def _check_api_access(self, send_body: bool) -> bool:
        """Keep loopback Host checks and allow only this site or explicit web origins."""
        self._cors_origin = None
        try:
            hosts = self.headers.get_all("Host", [])
            if len(hosts) != 1:
                raise ValueError("Invalid Host header")
            host_origin = normalise_origin(f"http://{hosts[0]}")
            host_name = urlsplit(host_origin).hostname
            if self.server.server_address[0] in {"127.0.0.1", "::1"} and host_name not in {
                "localhost",
                "127.0.0.1",
                "::1",
            }:
                raise ValueError("Non-loopback Host header")
            origins = self.headers.get_all("Origin", [])
            if len(origins) > 1:
                raise ValueError("Multiple Origin headers")
            if origins:
                origin = normalise_origin(origins[0])
                if origin != host_origin and origin not in self.server.allowed_origins:
                    raise ValueError("Unapproved web origin")
                self._cors_origin = origins[0]
        except ValueError:
            self._json(
                {
                    "error": "wrong_origin",
                    "message": "Use the project website or an explicitly allowed local preview.",
                },
                403,
                send_body,
            )
            return False
        return True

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
        body = json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False).encode("utf-8")
        self._response(body, "application/json; charset=utf-8", status, send_body)

    def _not_found(self, send_body: bool) -> None:
        self._json(
            {"error": "not_found", "message": "This evidence is unavailable."}, 404, send_body
        )

    def _response(
        self,
        body: bytes,
        content_type: str,
        status: int,
        send_body: bool,
        extra_headers: dict[str, str] | None = None,
    ) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-cache")
        self.send_header("X-Content-Type-Options", "nosniff")
        if urlsplit(self.path).path.startswith("/api/"):
            self.send_header("Vary", "Origin")
            if getattr(self, "_cors_origin", None):
                self.send_header("Access-Control-Allow-Origin", self._cors_origin)
        for name, value in (extra_headers or {}).items():
            self.send_header(name, value)
        self.end_headers()
        if send_body:
            self.wfile.write(body)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1", help="Bind address (default: 127.0.0.1).")
    parser.add_argument("--port", type=int, default=8000, help="Port (default: 8000).")
    parser.add_argument(
        "--checkpoint", type=Path, help="Local trained duck checkpoint for the upload demo."
    )
    parser.add_argument("--device", default="auto", help="auto, mps, cpu or CUDA device number")
    parser.add_argument("--demo-config", type=Path, help="Local presenter run and dataset registration JSON")
    parser.add_argument("--conf", type=float, default=0.25, help="Deployment confidence threshold")
    parser.add_argument(
        "--iou", type=float, default=0.7, help="Non-maximum suppression IoU threshold"
    )
    parser.add_argument("--imgsz", type=int, default=640, help="Prediction image size")
    parser.add_argument(
        "--allowed-origin",
        action="append",
        default=[],
        type=normalise_origin,
        help=(
            "Additional exact HTTP(S) origin allowed to use the local detector, for example "
            "http://127.0.0.1:8080. Repeat for several origins. The project Pages origin is allowed."
        ),
    )
    args = parser.parse_args()
    demo = None
    if args.demo_config:
        from demo_scoring import DemoRuns
        try:
            demo = DemoRuns(args.demo_config, args.device)
        except (ValueError, TypeError, KeyError, OSError) as error:
            parser.exit(2, f"Cannot register the presenter run: {error}\n")
    detector = None
    if args.checkpoint:
        from hide_duck.detection.predict import UltralyticsDuckDetector

        try:
            detector = UltralyticsDuckDetector(
                args.checkpoint,
                device=args.device,
                confidence=args.conf,
                iou=args.iou,
                image_size=args.imgsz,
            )
        except (ValueError, RuntimeError, FileNotFoundError) as error:
            parser.exit(2, f"Cannot start the detector: {error}\n")
    with SiteServer(
        (args.host, args.port),
        REPOSITORY_ROOT,
        detector=detector,
        allowed_origins=tuple(args.allowed_origin),
        demo=demo,
    ) as server:
        actual_port = server.server_address[1]
        print(f"Hide the Duck documentation: http://{args.host}:{actual_port}", flush=True)
        if detector:
            print(f"Local detector: http://{args.host}:{actual_port}/detector.html", flush=True)
            print("Uploaded images are processed in memory and are not stored.", flush=True)
        else:
            print(
                "Serving recorded evidence. A trained duck baseline is not connected.", flush=True
            )
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print("\nServer stopped.")


if __name__ == "__main__":
    main()
