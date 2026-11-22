"""Download and verify the authenticated diagnostic release into data/diagnostic/v2."""

from __future__ import annotations

import hashlib
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
TAG = "diagnostic-80-v2"
REPOSITORY = "holsoma/hide-the-duck"


def main() -> None:
    destination = ROOT / "data/diagnostic"
    if (destination / "v2").exists():
        raise SystemExit("data/diagnostic/v2 already exists. Run the diagnostic audit.")
    downloads = ROOT / "outputs/downloads" / TAG
    downloads.mkdir(parents=True, exist_ok=True)
    gh = shutil.which("gh")
    if gh is None:
        raise SystemExit("Install the GitHub CLI, then run gh auth login with repository access.")
    # This repository is private. Let gh use its credential store, never pass tokens
    # in arguments or write them to files. Only this script's download cache is replaced.
    subprocess.run([gh, "release", "download", TAG, "--repo", REPOSITORY,
                    "--pattern", "SHA256SUMS.txt", "--pattern", TAG + ".zip",
                    "--dir", str(downloads), "--clobber"], check=True)
    checksum = (downloads / "SHA256SUMS.txt").read_text("utf-8")
    expected, filename = checksum.strip().split()
    if filename != TAG + ".zip" or len(expected) != 64:
        raise ValueError("Unexpected release checksum record.")
    archive = downloads / filename
    with archive.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    if digest != expected:
        raise ValueError("Downloaded diagnostic archive failed SHA-256 verification.")
    with zipfile.ZipFile(archive) as source:
        for entry in source.infolist():
            path = PurePosixPath(entry.filename)
            if (path.is_absolute() or ".." in path.parts or "\\" in entry.filename
                    or ":" in entry.filename or entry.file_size > 32 * 1024 * 1024):
                raise ValueError("Unsafe release member.")
            if not (entry.filename.startswith("v2/") or entry.filename in
                    {"README.md", "diagnostic-inventory.json", "review-attestation.json"}):
                raise ValueError("Unexpected release member.")
        if sum(e.file_size for e in source.infolist()) > 1024**3:
            raise ValueError("Diagnostic release exceeds 1 GiB.")
        source.extractall(destination, members=[name for name in source.namelist() if name.startswith("v2/")])
    print(f"Verified and extracted {filename}: {destination / 'v2/data.yaml'}")
    print("Run the diagnostic audit before inference. Annotation review status is retained.")


if __name__ == "__main__":
    if sys.version_info < (3, 11):
        raise SystemExit("Use Python 3.11 or newer.")
    main()
