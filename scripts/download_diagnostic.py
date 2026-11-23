"""Install a checksum-verified diagnostic or real B1 dataset from its GitHub release."""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
TAG = "diagnostic-80-v2"
REPOSITORY = "holsoma/hide-the-duck"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--b1", action="store_true", help="Install the reviewed B1 train/val release.")
    parser.add_argument("--archive", type=Path, help="Use a local copy of the selected ZIP.")
    args = parser.parse_args()
    if args.b1:
        release = json.loads((ROOT / "experiments/b1-labelled-v1/release.json").read_text("utf-8"))
        tag, filename = release["tag"], "b1-labelled-175-v1.zip"
        expected = release["assets"][filename]["sha256"]
        destination, folder, extras = ROOT / "data", Path(filename).stem, set()
    else:
        tag, filename = TAG, TAG + ".zip"
        checksum = (ROOT / "experiments/diagnostic-v2/SHA256SUMS.txt").read_text("utf-8")
        expected, recorded_name = checksum.strip().split()
        if recorded_name != filename:
            raise ValueError("Unexpected diagnostic filename.")
        destination, folder = ROOT / "data/diagnostic", "v2"
        extras = {"README.md", "diagnostic-inventory.json", "review-attestation.json"}
    if len(expected) != 64:
        raise ValueError("Unexpected release checksum record.")
    target = destination / folder
    if target.exists():
        raise SystemExit(f"{target} already exists. Audit the installed dataset before training.")
    archive = args.archive or ROOT / "outputs/releases" / tag / filename
    if not args.archive and not archive.exists():
        downloads = ROOT / "outputs/downloads" / tag
        downloads.mkdir(parents=True, exist_ok=True)
        gh = shutil.which("gh")
        if gh is None:
            raise SystemExit("Supply --archive or install GitHub CLI for a published release.")
        subprocess.run([gh, "release", "download", tag, "--repo", REPOSITORY,
                        "--pattern", filename, "--dir", str(downloads), "--clobber"], check=True)
        archive = downloads / filename
    with archive.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    if digest != expected:
        raise ValueError(f"{filename} failed SHA-256 verification.")
    with zipfile.ZipFile(archive) as source:
        for entry in source.infolist():
            path = PurePosixPath(entry.filename)
            if (path.is_absolute() or ".." in path.parts or "\\" in entry.filename
                    or ":" in entry.filename or entry.file_size > 32 * 1024 * 1024):
                raise ValueError("Unsafe release member.")
            if not (entry.filename.startswith(folder + "/") or entry.filename in extras):
                raise ValueError("Unexpected release member.")
        if sum(e.file_size for e in source.infolist()) > 1024**3:
            raise ValueError("Dataset release exceeds 1 GiB.")
        destination.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=destination) as stage:
            source.extractall(stage, members=[n for n in source.namelist() if n.startswith(folder + "/")])
            prepared = Path(stage) / folder
            if not (prepared / "data.yaml").is_file():
                raise ValueError("Missing dataset YAML in release.")
            prepared.rename(target)
    print(f"Verified and extracted {filename}: {target / 'data.yaml'}")


if __name__ == "__main__":
    if sys.version_info < (3, 11):
        raise SystemExit("Use Python 3.11 or newer.")
    main()
