"""Download and verify the public diagnostic release into data/diagnostic/v1."""

from __future__ import annotations

import hashlib
import sys
import urllib.request
import zipfile
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
TAG = "diagnostic-80-v1"
BASE = f"https://github.com/holsoma/hide-the-duck/releases/download/{TAG}"


def main() -> None:
    destination = ROOT / "data/diagnostic"
    if (destination / "v1").exists():
        raise SystemExit("data/diagnostic/v1 already exists. Audit it; do not overwrite it.")
    downloads = ROOT / "outputs/downloads" / TAG
    downloads.mkdir(parents=True, exist_ok=True)
    checksum = urllib.request.urlopen(BASE + "/SHA256SUMS.txt", timeout=60).read().decode()
    expected, filename = checksum.strip().split()
    if filename != TAG + ".zip" or len(expected) != 64:
        raise ValueError("Unexpected release checksum record.")
    archive = downloads / filename
    urllib.request.urlretrieve(BASE + "/" + filename, archive)
    with archive.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    if digest != expected:
        raise ValueError("Downloaded diagnostic archive failed SHA-256 verification.")
    with zipfile.ZipFile(archive) as source:
        for entry in source.infolist():
            path = PurePosixPath(entry.filename)
            if (path.is_absolute() or ".." in path.parts or "\\" in entry.filename
                    or ":" in entry.filename or entry.file_size > 20 * 1024 * 1024):
                raise ValueError("Unsafe release member.")
            if not (entry.filename.startswith("v1/") or entry.filename in
                    {"README.md", "diagnostic-inventory.json", "review-attestation.json"}):
                raise ValueError("Unexpected release member.")
        if sum(e.file_size for e in source.infolist()) > 1024**3:
            raise ValueError("Diagnostic release exceeds 1 GiB.")
        source.extractall(destination)
    print(f"Verified and extracted {filename}: {destination / 'v1/data.yaml'}")
    print("Run the diagnostic audit before inference. Annotation review status is retained.")


if __name__ == "__main__":
    if sys.version_info < (3, 11):
        raise SystemExit("Use Python 3.11 or newer.")
    main()
