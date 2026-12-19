"""Validation helpers for the pinned MySQL-distributed Qt TLS DLL inputs."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path, PurePosixPath
import re


MYSQL_VERSION = "8.4.13"
MYSQL_MSI_NAME = "mysql-8.4.13-winx64.msi"
MYSQL_MSI_URL = "https://cdn.mysql.com/Downloads/MySQL-8.4/mysql-8.4.13-winx64.msi"
MYSQL_MSI_SHA256 = "5d568c5d6525a0297c20ea3293ec221973413026ed763503237b953d5de77c37"
MYSQL_PUBLISHER = "Oracle America, Inc."
OPENSSL_DLL_SHA256 = {
    "libcrypto-3-x64.dll": "d51f2b081e5ac0f94c2bf15650a6b55cf48da1de8c313c9f90003d9ed08ccc9e",
    "libssl-3-x64.dll": "a2cb46897a5365a740c8f898bf1b9119ba23f01807ad0ba1efb69a9997b43ba0",
}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _safe_relative(value: str) -> PurePosixPath:
    if not isinstance(value, str) or not value:
        raise ValueError("MySQL acquisition record contains an empty relative path")
    path = PurePosixPath(value.replace("\\", "/"))
    if path.is_absolute() or ".." in path.parts:
        raise ValueError("MySQL acquisition record contains an unsafe relative path")
    return path


def _inside(root: Path, relative: str) -> Path:
    root = Path(root).resolve()
    path = (root / Path(*_safe_relative(relative).parts)).resolve()
    try:
        path.relative_to(root)
    except ValueError as error:
        raise ValueError("MySQL acquisition path escapes its work directory") from error
    return path


def validate_acquisition_record(
    root: Path,
    record_path: Path | None = None,
    *,
    expected_msi_sha256: str = MYSQL_MSI_SHA256,
    expected_dll_hashes: dict[str, str] = OPENSSL_DLL_SHA256,
    expected_source_url: str = MYSQL_MSI_URL,
) -> dict:
    """Fail closed unless the fixed MSI, signature claim and extracted bytes match."""
    root = Path(root).resolve()
    record_path = Path(record_path) if record_path else root / "acquisition.json"
    try:
        record = json.loads(record_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise ValueError(f"MySQL OpenSSL acquisition record is unavailable or invalid: {error}") from error

    package = record.get("package") if isinstance(record, dict) else None
    if not isinstance(record, dict) or record.get("format") != "logicspace-mysql-openssl-acquisition-v1":
        raise ValueError("MySQL acquisition record has an unsupported format")
    if not isinstance(package, dict):
        raise ValueError("MySQL acquisition record has no package metadata")
    expected_package = {
        "name": "MySQL Community Server",
        "version": MYSQL_VERSION,
        "architecture": "x64",
        "filename": MYSQL_MSI_NAME,
        "source_url": expected_source_url,
        "sha256": expected_msi_sha256,
    }
    for key, expected in expected_package.items():
        if package.get(key) != expected:
            raise ValueError(f"MySQL acquisition package field {key!r} is missing or unexpected")
    msi_relative = package.get("stored_relative_path")
    msi_path = _inside(root, msi_relative)
    if not msi_path.is_file() or sha256_file(msi_path) != expected_msi_sha256:
        raise ValueError("Downloaded MySQL MSI is missing or its SHA-256 does not match")
    if package.get("size") != msi_path.stat().st_size:
        raise ValueError("Downloaded MySQL MSI size differs from its acquisition record")

    signature = record.get("authenticode")
    if (not isinstance(signature, dict) or signature.get("status") != "Valid"
            or signature.get("signer_simple_name") != MYSQL_PUBLISHER):
        raise ValueError("MySQL MSI Authenticode status or publisher is not verified")
    extraction = record.get("extraction")
    if (not isinstance(extraction, dict)
            or extraction.get("method") != "msiexec administrative extraction"
            or extraction.get("exit_code") != 0):
        raise ValueError("MySQL MSI administrative extraction is not recorded as successful")

    files = extraction.get("files")
    if not isinstance(files, dict):
        raise ValueError("MySQL extraction record has no file inventory")
    for name, expected_hash in expected_dll_hashes.items():
        item = files.get(name)
        if not isinstance(item, dict) or item.get("sha256") != expected_hash:
            raise ValueError(f"MySQL extraction record has no expected hash for {name}")
        if not re.fullmatch(r"[0-9a-f]{64}", str(item.get("sha256", ""))):
            raise ValueError(f"MySQL extraction record contains a malformed hash for {name}")
        source = _inside(root, item.get("source_relative_path"))
        build_input = _inside(root, item.get("build_input_relative_path"))
        source_relative = _safe_relative(item.get("source_relative_path"))
        # MSI administrative extraction may lay out files differently from an
        # installed machine path. The exact relative path is retained in the
        # record; establish provenance by requiring it to remain inside the
        # fresh payload extraction and by verifying the fixed DLL digest.
        if (not source_relative.parts or source_relative.parts[0].casefold() != "payload"
                or source_relative.name.casefold() != name.casefold()):
            raise ValueError(f"Extracted source path is outside the pinned MSI payload: {name}")
        if not source.is_file() or sha256_file(source) != expected_hash:
            raise ValueError(f"Extracted MySQL DLL is missing or has the wrong hash: {name}")
        if item.get("size") != source.stat().st_size:
            raise ValueError(f"Extracted MySQL DLL size differs from its record: {name}")
        if not build_input.is_file() or sha256_file(build_input) != expected_hash:
            raise ValueError(f"Pinned MySQL build input is missing or has the wrong hash: {name}")
    return record


def verify_provenance_sources(provenance: dict) -> None:
    """Require PyInstaller's source records to point at the verified input copies."""
    # windows/build.py passes a path below the repository's build/windows tree;
    # the provenance formatter labels repository-contained paths as $BUILD/...
    expected_suffix = "/build/windows/dependencies/mysql-openssl/bin/"
    dlls = {item.get("stage_path", "").rsplit("/", 1)[-1].casefold(): item
            for item in provenance.get("dlls", []) if isinstance(item, dict)}
    for name, expected_hash in OPENSSL_DLL_SHA256.items():
        item = dlls.get(name.casefold())
        if not item or item.get("sha256") != expected_hash or item.get("source_sha256") != expected_hash:
            raise ValueError(f"Provenance does not match pinned MySQL DLL bytes: {name}")
        source = str(item.get("original_source_path", "")).replace("\\", "/").casefold()
        expected_source = f"$build{expected_suffix}{name}".casefold()
        if source != expected_source:
            raise ValueError(f"PyInstaller did not use the pinned MySQL DLL input: {name}")
