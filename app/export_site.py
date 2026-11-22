"""Build a static Pages snapshot for an Actions deployment or a local preview."""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
from xml.etree import ElementTree
import re
import shutil
from datetime import datetime, timezone
from html import escape, unescape
from pathlib import Path
from urllib.parse import parse_qsl, unquote, urlencode, urlsplit

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("site_evidence", ROOT / "app" / "serve.py")
assert SPEC is not None and SPEC.loader is not None
evidence = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(evidence)

PUBLIC_DOCUMENTS = (
    "research-phases.md",
    "diagnostic-workflow.md",
    "diagnostic-mac.md",
    "collection-plan.md",
    "generation-rationale.md",
    "evaluation-sf55-sf100.md",
    "generator-evidence.md",
    "data-guide.md",
    "baseline.md",
    "occlusion-experiment.md",
    "synthetic-finetuning.md",
    "flux2-klein-mac.md",
    "experiments.md",
    "evaluation.md",
    "deployment.md",
    "related-work.md",
    "experiments/week1-llamagen-feasibility/results.md",
    "experiments/flux2-klein-feasibility/report.md",
    "experiments/flux2-occlusion-pilot-20261022-review/results.md",
    "experiments/llamagen-512-feasibility/results.md",
    "experiments/sdxl-image-conditioned-feasibility/results.md",
)
STATIC_SUFFIXES = {".html", ".js", ".css", ".svg", ".ttf", ".woff2", ".txt", ".json", ".png", ".jpg", ".mp4", ".vtt"}


def public_text(text: str) -> str:
    """Omit machine-specific home paths from the published documentation copy."""
    text = re.sub(r"/Users/[^/\s`\"]+", "<home>", text)
    return re.sub(r"[A-Za-z]:[/\\]Users[/\\][^/\\\s`\"]+", "<home>", text)


def write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )


def copy_image(source: Path, destination: Path) -> None:
    """Copy image pixels unchanged, omitting JPEG EXIF/XMP application metadata."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    data = source.read_bytes()
    if data[:2] != b"\xff\xd8":
        destination.write_bytes(data)
        return
    chunks = [data[:2]]
    offset = 2
    while offset < len(data):
        if data[offset] != 0xFF or offset + 3 >= len(data):
            raise ValueError(f"Invalid JPEG evidence: {source.name}")
        marker = data[offset + 1]
        if marker in (0xDA, 0xD9):
            chunks.append(data[offset:])
            break
        length = int.from_bytes(data[offset + 2 : offset + 4], "big")
        end = offset + 2 + length
        if length < 2 or end > len(data):
            raise ValueError(f"Invalid JPEG evidence: {source.name}")
        if marker != 0xE1:
            chunks.append(data[offset:end])
        offset = end
    destination.write_bytes(b"".join(chunks))


def version_page_assets(text: str, page: Path, destination: Path) -> str:
    """Change script and stylesheet URLs when their exported contents change."""
    pattern = re.compile(
        r"(<(?P<tag>script|link)\b[^>]*?\s(?P<attr>src|href)\s*=\s*)"
        r"(?P<quote>[\"'])(?P<url>.*?)(?P=quote)",
        re.IGNORECASE,
    )

    def version(match: re.Match[str]) -> str:
        tag, attribute = match["tag"].lower(), match["attr"].lower()
        if (tag, attribute) not in {("script", "src"), ("link", "href")}:
            return match[0]
        url = urlsplit(unescape(match["url"]))
        suffix = ".js" if tag == "script" else ".css"
        if url.scheme or url.netloc or url.path.startswith("/") or not url.path.endswith(suffix):
            return match[0]
        try:
            relative = (page.parent / unquote(url.path)).resolve().relative_to(destination)
        except ValueError:
            return match[0]
        asset = evidence.contained_file(destination, relative.as_posix())
        if asset is None:
            return match[0]
        digest = hashlib.sha256(asset.read_bytes()).hexdigest()[:16]
        query = [(key, value) for key, value in parse_qsl(url.query) if key != "v"]
        query.append(("v", digest))
        versioned = url._replace(query=urlencode(query)).geturl()
        quote = match["quote"]
        return f"{match[1]}{quote}{escape(versioned, quote=True)}{quote}"

    return pattern.sub(version, text)


def public_page_metadata(html: str, route: str) -> str:
    base = "https://holsoma.github.io/hide-the-duck/"
    if route == "404.html":
        return html.replace("<head>", '<head><base href="' + base + '">', 1)
    if route == "demo/index.html" or "</head>" not in html:
        return html
    canonical = base + route.removesuffix("index.html")
    title = re.search(r"<title>([^<]+)</title>", html)
    description = re.search(r'<meta name="description" content="([^"]+)"', html)
    if not title or not description:
        return html
    if 'rel="canonical"' not in html:
        html = html.replace("</head>", f'<link rel="canonical" href="{canonical}">\n</head>', 1)
    social = (f'<meta property="og:title" content="{escape(unescape(title[1]), quote=True)}">\n'
              f'<meta property="og:description" content="{escape(unescape(description[1]), quote=True)}">\n'
              f'<meta property="og:image" content="{base}evidence/raw-image.jpg">\n'
              f'<meta property="og:url" content="{canonical}">\n')
    return html.replace("</head>", social + "</head>", 1)


def export_site(destination: Path, root: Path = ROOT) -> Path:
    """Export known public files to an empty directory without model weights or data folders."""
    root = root.resolve()
    destination = destination.resolve()
    if destination.exists() and any(destination.iterdir()):
        raise FileExistsError("The output directory must be empty. Choose a new release directory.")
    site = root / "app" / "site"
    if not (site / "index.html").is_file():
        raise FileNotFoundError("The site source index is missing.")
    destination.mkdir(parents=True, exist_ok=True)
    for source in site.rglob("*"):
        if not source.is_file():
            continue
        relative = source.relative_to(site)
        if any(part.startswith(".") for part in relative.parts):
            continue
        if source.suffix.lower() not in STATIC_SUFFIXES:
            continue
        if evidence.contained_file(site, relative.as_posix()) is None:
            raise ValueError(f"A site asset resolves outside the source directory: {relative}")
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        if source.suffix.lower() in {".ttf", ".woff2", ".png", ".jpg", ".mp4"}:
            shutil.copyfile(source, target)
        else:
            target.write_text(source.read_text(encoding="utf-8"), encoding="utf-8", newline="\n")

    index = destination / "index.html"
    if 'data-site-mode="local"' not in index.read_text(encoding="utf-8"):
        raise ValueError("The source index must declare local site mode.")
    sitemap = ElementTree.Element("urlset", xmlns="http://www.sitemaps.org/schemas/sitemap/0.9")
    for page in sorted(destination.rglob("*.html")):
        html = page.read_text(encoding="utf-8").replace(
            'data-site-mode="local"', 'data-site-mode="static"'
        )
        page.write_text(
            version_page_assets(public_page_metadata(html, page.relative_to(destination).as_posix()), page, destination),
            encoding="utf-8",
            newline="\n",
        )
        route = page.relative_to(destination).as_posix()
        if route not in {"demo/index.html", "404.html", "collection-plan.html"}:
            url = ElementTree.SubElement(sitemap, "url")
            ElementTree.SubElement(url, "loc").text = "https://holsoma.github.io/hide-the-duck/" + route.removesuffix("index.html")
    ElementTree.ElementTree(sitemap).write(destination / "sitemap.xml", encoding="utf-8", xml_declaration=True)
    (destination / ".nojekyll").write_text("", encoding="utf-8")

    for route in evidence.EVIDENCE:
        source = evidence.evidence_image(root, route)
        if source:
            copy_image(source, destination / route.lstrip("/"))
    for candidate_id, relative in evidence.CANDIDATES.items():
        source = evidence.contained_file(root, relative)
        if source:
            copy_image(source, destination / "evidence" / "candidates" / f"{candidate_id}.png")
    report = evidence.read_public_report(root)
    if report:
        write_json(destination / "evidence" / "smoke-report.json", report)

    registry = evidence.experiments.experiment_registry(root)
    write_json(destination / "experiment-evidence.json", registry)
    for batch in registry["batches"]:
        manifest, _ = evidence.experiments.read_manifest(root, batch["id"])
        if manifest is not None or evidence.experiments.read_public_batch(root, batch["id"]):
            write_json(destination / batch["manifest_url"], batch)
        for record in batch["records"]:
            if not record["available"] or not record["image_url"]:
                continue
            source = evidence.experiments.generation_image(
                root, batch["id"], record["image_url"].rsplit("/", 1)[-1]
            )
            if source:
                copy_image(source, destination / record["image_url"])

    documents = []
    for name in PUBLIC_DOCUMENTS:
        source = evidence.contained_file(root, evidence.DOCUMENTS[name])
        if not source:
            continue
        relative = f"source-docs/{name}.txt"
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(
            public_text(source.read_text(encoding="utf-8")), encoding="utf-8", newline="\n"
        )
        documents.append({"path": name, "url": relative})

    status = evidence.project_status(root)
    status.update(mode="static_documentation", documents=documents)
    write_json(destination / "project-status.json", status)
    return destination


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    release = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    parser.add_argument("--output", type=Path, default=ROOT / "outputs" / f"pages-{release}")
    args = parser.parse_args()
    destination = export_site(args.output)
    print(f"Static Pages snapshot: {destination}")
    print("The Pages Actions workflow deploys this export from main. Use it locally for previews.")


if __name__ == "__main__":
    main()
