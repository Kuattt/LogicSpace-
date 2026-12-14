"""Package verified upstream source archives for the current Windows release.

This script takes predownloaded official archives; it never fetches code or
executes a source archive. The caller must verify the output before upload.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
from pathlib import Path
import sys
from zipfile import ZipFile, ZIP_STORED, ZipInfo

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from version import APP_VERSION


ARCHIVES = {
    "qtbase-everywhere-src-6.9.3.tar.xz": "c5a1a2f660356ec081febfa782998ae5ddbc5925117e64f50e4be9cd45b8dc6e",
    "qtimageformats-everywhere-src-6.9.3.tar.xz": "4fb26bdbfbd4b8e480087896514e11c33aba7b6b39246547355ea340c4572ffe",
    "qtsvg-everywhere-src-6.9.3.tar.xz": "db76aa3358cbbe6fce7da576ff4669cb9801920188c750d3b12783bbe97026e2",
    "pyside-setup-everywhere-src-6.9.3.tar.xz": "7cd2d5abb98f2e6f442b0e41f5fcf930e7312ae4b17f681316b1adc7b63bb172",
    "mesa-11.2.2.tar.xz": "40e148812388ec7c6d7b6657d5a16e2e8dabba8b97ddfceea5197947647bdfb4",
}


def digest(path: Path) -> str:
    result = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(block)
    return result.hexdigest()


def package(source_dir: Path, output: Path) -> Path:
    source_dir = Path(source_dir)
    output = Path(output)
    for name, expected in ARCHIVES.items():
        path = source_dir / name
        if not path.is_file() or digest(path) != expected:
            raise ValueError(f"Missing or incorrect upstream source archive: {name}")
    output.parent.mkdir(parents=True, exist_ok=True)
    manifest = {"version": "6.9.3", "logicspace_version": APP_VERSION,
                "purpose": f"Upstream library source candidates for LogicSpace {APP_VERSION} Windows binaries; verify correspondence to final binaries",
                "qt_source": "https://download.qt.io/archive/qt/6.9/6.9.3/submodules/",
                "mesa_source": "https://archive.mesa3d.org/older-versions/11.x/11.2.2/",
                "sha256": ARCHIVES}
    with ZipFile(output, "w", ZIP_STORED) as archive:
        for name in sorted(ARCHIVES):
            info = _stable_zip_info(name)
            with (source_dir / name).open("rb") as source, archive.open(info, "w") as target:
                shutil.copyfileobj(source, target)
        archive.writestr(_stable_zip_info("MANIFEST.json"), json.dumps(manifest, indent=2) + "\n")
    with ZipFile(output) as archive:
        if archive.testzip() is not None:
            raise ValueError("Source package failed ZIP integrity check")
    return output


def _stable_zip_info(name: str):
    """Use stable member metadata so identical inputs produce identical ZIPs."""
    info = ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
    info.compress_type = ZIP_STORED
    info.create_system = 3
    info.external_attr = (0o100644 & 0xFFFF) << 16
    return info


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_dir", type=Path)
    parser.add_argument("--output", type=Path, default=Path("dist/windows/Qt-sources-6.9.3.zip"))
    args = parser.parse_args()
    result = package(args.source_dir, args.output)
    print(f"{result}: {result.stat().st_size} bytes, SHA-256 {digest(result)}")
