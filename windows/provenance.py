"""Collect and verify auditable provenance evidence for a Windows build.

This module uses only the Python standard library.  It records evidence; it
does not select, download, or replace application binaries.
"""
from __future__ import annotations

import argparse
import ast
import base64
import hashlib
import importlib.metadata
import json
import os
import pprint
from pathlib import Path, PurePosixPath
import re
import ntpath
import shutil
import struct
import subprocess
import sys
import zipfile

FORMAT = "logicspace-windows-provenance-v1"
UNKNOWN = "UNKNOWN"
DLL_LOOKUP_NAMES = {"libcrypto-3-x64.dll", "libssl-3-x64.dll",
                    "libcrypto-3.dll", "libssl-3.dll", "qopensslbackend.dll"}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _valid_sha256(value):
    return isinstance(value, str) and re.fullmatch(r"[0-9a-fA-F]{64}", value) is not None


def _json_write(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _display_path(value, roots=()):
    """Return a stable path label without user/profile components."""
    raw = str(value)
    path = Path(raw)
    try:
        resolved = path.resolve()
        for label, root in roots:
            try:
                relative = resolved.relative_to(Path(root).resolve())
                return f"${label}/{relative.as_posix()}"
            except (OSError, ValueError):
                continue
    except (OSError, ValueError):
        pass
    # Windows-style paths can be inspected on a non-Windows host in fixtures.
    normalized = ntpath.normcase(ntpath.normpath(raw))
    return f"<EXTERNAL>/{hashlib.sha256(normalized.encode('utf-8')).hexdigest()}"


def _is_absolute_path(value):
    return Path(value).is_absolute() or bool(re.match(r"^(?:[A-Za-z]:[\\/]|\\\\)", str(value)))


def _sanitize_toc(value, roots):
    """Preserve TOC structure while replacing absolute path strings for artifacts."""
    if isinstance(value, str) and _is_absolute_path(value):
        return _display_path(value, roots)
    if isinstance(value, tuple):
        return tuple(_sanitize_toc(item, roots) for item in value)
    if isinstance(value, list):
        items = [_sanitize_toc(item, roots) for item in value]
        try:
            return type(value)(items)
        except TypeError:
            return items
    if isinstance(value, dict):
        return {_sanitize_toc(key, roots): _sanitize_toc(item, roots)
                for key, item in value.items()}
    if isinstance(value, set):
        return {_sanitize_toc(item, roots) for item in value}
    return value


def _safe_url(value):
    """Keep package source host while dropping paths and query credentials."""
    if not isinstance(value, str) or not value:
        return UNKNOWN
    from urllib.parse import urlsplit, urlunsplit
    try:
        parsed = urlsplit(value)
        if not parsed.scheme or not parsed.hostname:
            return UNKNOWN
        host = parsed.hostname
        if parsed.port:
            host += f":{parsed.port}"
        # Host identifies an index/source without retaining potentially
        # credential-bearing paths, query strings, or fragments.
        return urlunsplit((parsed.scheme, host, "", "", ""))
    except ValueError:
        return UNKNOWN


def _normalized_dist_name(value):
    return re.sub(r"[-_.]+", "-", str(value)).casefold()


def _direct_url_origin(value):
    if not value:
        return UNKNOWN
    try:
        metadata = json.loads(value)
    except (TypeError, json.JSONDecodeError):
        return UNKNOWN
    return _safe_url(metadata.get("url")) if isinstance(metadata, dict) else UNKNOWN


def _load_pip_report(path):
    if not path:
        return {"status": UNKNOWN, "installations": []}
    try:
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return {"status": "INVALID", "error": str(exc), "installations": []}
    if not isinstance(raw, dict) or not isinstance(raw.get("install"), list):
        return {"status": "INVALID", "error": "expected an object with an install array", "installations": []}
    installations = []
    for item in raw["install"]:
        if not isinstance(item, dict):
            return {"status": "INVALID", "error": "install entry is not an object", "installations": []}
        metadata = item.get("metadata") if isinstance(item, dict) else None
        download = item.get("download_info") if isinstance(item, dict) else None
        archive = download.get("archive_info", {}) if isinstance(download, dict) else {}
        hashes = archive.get("hashes", {}) if isinstance(archive, dict) else {}
        reported = hashes.get("sha256") if isinstance(hashes, dict) else None
        if not isinstance(reported, str) or not re.fullmatch(r"[0-9a-fA-F]{64}", reported):
            reported = UNKNOWN
        installations.append({
            "name": metadata.get("name", UNKNOWN) if isinstance(metadata, dict) else UNKNOWN,
            "version": metadata.get("version", UNKNOWN) if isinstance(metadata, dict) else UNKNOWN,
            "source": _safe_url(download.get("url")) if isinstance(download, dict) else UNKNOWN,
            "reported_archive_sha256": reported.lower() if reported != UNKNOWN else UNKNOWN,
        })
    return {"status": "AVAILABLE", "installations": installations}


def _installed_distributions():
    records = []
    for dist in importlib.metadata.distributions():
        name = dist.metadata.get("Name") or UNKNOWN
        version = dist.version or UNKNOWN
        files = {}
        for entry in dist.files or ():
            try:
                resolved = str(Path(dist.locate_file(entry)).resolve()).casefold()
                record_hash = getattr(entry, "hash", None)
                files[resolved] = {
                    "record_hash": (f"{record_hash.mode}={record_hash.value}"
                                    if record_hash else UNKNOWN),
                }
            except (OSError, ValueError):
                continue
        records.append({"name": name, "version": version,
                        "license": (dist.metadata.get("License-Expression")
                                    or dist.metadata.get("License") or UNKNOWN),
                        "files": files})
    return records


def _toolchain_inventory(roots=()):
    selected = {"python", "pip", "pyside6-essentials", "shiboken6", "pyinstaller",
                "pyinstaller-hooks-contrib"}
    packages = []
    for dist in importlib.metadata.distributions():
        name = dist.metadata.get("Name") or UNKNOWN
        if name.casefold() in selected:
            packages.append({"name": name, "version": dist.version or UNKNOWN})
    nsis = os.environ.get("LOGICSPACE_NSIS_COMPILER", UNKNOWN)
    nsis_version = UNKNOWN
    if nsis != UNKNOWN:
        try:
            proc = subprocess.run([nsis, "-VERSION"], capture_output=True, text=True, timeout=15)
            if proc.returncode == 0:
                nsis_version = (proc.stdout.strip() or proc.stderr.strip() or UNKNOWN)
        except (OSError, subprocess.SubprocessError):
            pass
    qt_version = UNKNOWN
    try:
        from PySide6.QtCore import qVersion
        qt_version = qVersion()
    except (ImportError, RuntimeError):
        pass
    return {"python": sys.version, "platform": sys.platform, "qt_runtime_version": qt_version,
            "packages": sorted(packages, key=lambda item: item["name"].casefold()),
            "nsis": {"path": _display_path(nsis, roots) if nsis != UNKNOWN else UNKNOWN,
                     "version": nsis_version}}


def _package_for_source(source, distributions, pip_report):
    if not source or source == UNKNOWN:
        return {"name": UNKNOWN, "version": UNKNOWN, "license": UNKNOWN,
                "package_source": UNKNOWN, "reported_archive_sha256": UNKNOWN,
                "verified_wheel_sha256": UNKNOWN,
                "record_hash": UNKNOWN, "evidence": "No source path in PyInstaller TOC"}
    key = str(Path(source).resolve()).casefold()
    matches = []
    for dist in distributions:
        record = dist["files"].get(key)
        if record:
            matches.append((dist, record))
    if len(matches) != 1:
        return {"name": UNKNOWN, "version": UNKNOWN, "license": UNKNOWN,
                "package_source": UNKNOWN, "reported_archive_sha256": UNKNOWN,
                "verified_wheel_sha256": UNKNOWN,
                "record_hash": UNKNOWN,
                "evidence": "No unique installed distribution RECORD path match"}
    dist, record = matches[0]
    recorded = record["record_hash"]
    if recorded == UNKNOWN or "=" not in recorded:
        return {"name": UNKNOWN, "version": UNKNOWN, "license": UNKNOWN,
                "package_source": UNKNOWN, "reported_archive_sha256": UNKNOWN,
                "verified_wheel_sha256": UNKNOWN,
                "record_hash": recorded, "evidence": "Distribution RECORD entry has no verifiable hash"}
    try:
        mode, value = recorded.split("=", 1)
        expected = base64.urlsafe_b64decode(value + "=" * (-len(value) % 4)).hex()
        actual = hashlib.new(mode, Path(source).read_bytes()).hexdigest()
        if actual != expected:
            return {"name": UNKNOWN, "version": UNKNOWN, "license": UNKNOWN,
                    "package_source": UNKNOWN, "reported_archive_sha256": UNKNOWN,
                    "verified_wheel_sha256": UNKNOWN,
                    "record_hash": recorded, "evidence": "Installed distribution RECORD hash mismatch"}
    except (ValueError, OSError):
        return {"name": UNKNOWN, "version": UNKNOWN, "license": UNKNOWN,
                "package_source": UNKNOWN, "reported_archive_sha256": UNKNOWN,
                "verified_wheel_sha256": UNKNOWN,
                "record_hash": recorded, "evidence": "Invalid or unsupported distribution RECORD hash"}
    report_matches = [item for item in pip_report.get("installations", [])
                      if _normalized_dist_name(item.get("name", "")) == _normalized_dist_name(dist["name"])
                      and item.get("version") == dist["version"]]
    report = report_matches[0] if len(report_matches) == 1 else None
    return {
        "name": dist["name"], "version": dist["version"], "license": dist["license"],
        "package_source": report.get("source", UNKNOWN) if report else UNKNOWN,
        "reported_archive_sha256": report.get("reported_archive_sha256", UNKNOWN) if report else UNKNOWN,
        "verified_wheel_sha256": UNKNOWN,
        "record_hash": record["record_hash"],
        "evidence": "Source file hash matches its installed distribution RECORD entry; pip report matched by package name/version",
    }


def _records_from_toc(toc, label):
    records = []
    if not isinstance(toc, (tuple, list)):
        raise ValueError(f"Malformed PyInstaller TOC (expected sequence): {label}")

    def visit(node):
        if not isinstance(node, (tuple, list)):
            return
        if len(node) == 3:
            destination, source, typecode = node
            is_dll_destination = isinstance(destination, str) and PurePosixPath(
                destination.replace("\\", "/")).suffix.casefold() == ".dll"
            if is_dll_destination:
                if not all(isinstance(value, str) for value in node):
                    raise ValueError(f"Malformed DLL record in PyInstaller TOC: {label}")
                records.append({"destination": destination.replace("\\", "/"),
                                "source": source, "typecode": typecode})
                return
        for child in node:
            visit(child)

    visit(toc)
    return records


def _invalid_literal_node(node):
    """Return the first AST node outside the literal grammar used by PyInstaller TOCs."""
    if isinstance(node, ast.Expression):
        return _invalid_literal_node(node.body)
    if isinstance(node, ast.Constant):
        return None
    if isinstance(node, (ast.Tuple, ast.List, ast.Set)):
        return next((bad for child in node.elts
                     if (bad := _invalid_literal_node(child)) is not None), None)
    if isinstance(node, ast.Dict):
        for child in [*node.keys, *node.values]:
            if child is not None:
                bad = _invalid_literal_node(child)
                if bad is not None:
                    return bad
        return None
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
        return _invalid_literal_node(node.operand)
    if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Sub)):
        return _invalid_literal_node(node.left) or _invalid_literal_node(node.right)
    if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
            and node.func.id == "set" and not node.args and not node.keywords):
        return None
    return node


def _sanitize_diagnostic_message(message):
    """Remove absolute Windows and common Unix paths from parser diagnostics."""
    message = str(message).replace("\r", " ").replace("\n", " ")
    message = re.sub(r"(?i)(?:[a-z]:[\\/]|\\\\)[^\s,;]+", "<ABSOLUTE_PATH>", message)
    message = re.sub(
        r"(?<![\w.])/(?:home|Users|tmp|private|workspace|runner|mnt|opt)/[^\s,;]+",
        "<ABSOLUTE_PATH>", message,
    )
    return message[:500]


def _toc_parse_diagnostic(path, stage, exc, tree=None):
    diagnostic = {
        "filename": Path(path).name,
        "stage": stage,
        "exception_class": type(exc).__name__,
        "message": "TOC parsing failed",
        "line": getattr(exc, "lineno", None),
        "column": getattr(exc, "offset", None),
    }
    if isinstance(exc, UnicodeDecodeError):
        diagnostic["message"] = "TOC bytes are not valid UTF-8"
        diagnostic["byte_start"] = exc.start
        diagnostic["byte_end"] = exc.end
    elif isinstance(exc, SyntaxError):
        diagnostic["message"] = _sanitize_diagnostic_message(exc.msg)
    elif stage == "TOC structure validation":
        diagnostic["message"] = "TOC literal does not match the expected nested sequence structure"
        bad_node = _invalid_literal_node(tree) if tree is not None else None
        if bad_node is not None:
            diagnostic["line"] = getattr(bad_node, "lineno", None)
            diagnostic["column"] = getattr(bad_node, "col_offset", None)
    elif stage == "literal evaluation":
        diagnostic["message"] = "TOC text contains unsupported or malformed literal data"
        bad_node = _invalid_literal_node(tree) if tree is not None else None
        if bad_node is not None:
            diagnostic["line"] = getattr(bad_node, "lineno", None)
            diagnostic["column"] = getattr(bad_node, "col_offset", None)
    return diagnostic


def _collect_tocs(toc_root, analysis_toc, collect_toc, output, roots):
    root = Path(toc_root).resolve() if toc_root else None
    candidates = []
    missing = []
    copied_dir = output / "pyinstaller-toc"
    if copied_dir.exists():
        shutil.rmtree(copied_dir)
    if root and root.is_dir():
        candidates.extend(sorted(path for path in root.rglob("*")
                                 if path.is_file() and path.suffix.casefold() == ".toc"))
    elif root:
        missing.append(_display_path(root, roots))
    for legacy in (analysis_toc, collect_toc):
        if legacy:
            legacy_path = Path(legacy)
            if legacy_path.is_file() and legacy_path.resolve() not in candidates:
                candidates.append(legacy_path.resolve())
            elif not legacy_path.is_file():
                missing.append(_display_path(legacy_path, roots))
    analysis, collected, entries, parse_errors = [], [], [], []
    for path in sorted(set(candidates)):
        original = path.read_bytes()
        relative = path.relative_to(root).as_posix() if root and path.is_relative_to(root) else path.name
        safe_name = PurePosixPath(relative)
        if safe_name.is_absolute() or ".." in safe_name.parts:
            raise ValueError(f"Unsafe PyInstaller TOC relative path: {relative}")
        original_hash = hashlib.sha256(original).hexdigest()
        raw_copy = output / "pyinstaller-toc" / "raw" / Path(*safe_name.parts)
        raw_copy.parent.mkdir(parents=True, exist_ok=True)
        raw_copy.write_bytes(original)
        if sha256_file(raw_copy) != original_hash:
            raise ValueError(f"Raw PyInstaller TOC preservation hash mismatch: {path.name}")

        entry = {
            "relative_path": relative,
            "raw_path": raw_copy.relative_to(output).as_posix(),
            "original_size": len(original),
            "original_sha256": original_hash,
            "preservation_status": "PRESERVED",
            "parse_status": "FAILED",
            "stored_path": UNKNOWN,
            "stored_size": UNKNOWN,
            "stored_sha256": UNKNOWN,
        }
        try:
            text = original.decode("utf-8")
        except UnicodeDecodeError as exc:
            error = _toc_parse_diagnostic(path, "UTF-8 decoding", exc)
        else:
            tree = None
            try:
                tree = ast.parse(text, filename="<toc>", mode="eval")
            except Exception as exc:
                error = _toc_parse_diagnostic(path, "Python literal syntax", exc)
            else:
                try:
                    toc = ast.literal_eval(tree)
                except Exception as exc:
                    error = _toc_parse_diagnostic(path, "literal evaluation", exc, tree=tree)
                else:
                    try:
                        records = _records_from_toc(toc, path.name)
                    except Exception as exc:
                        error = _toc_parse_diagnostic(path, "TOC structure validation", exc, tree=tree)
                    else:
                        sanitized_text = pprint.pformat(
                            _sanitize_toc(toc, roots), width=100, sort_dicts=True,
                        ) + "\n"
                        sanitized = sanitized_text.encode("utf-8")
                        stored = output / "pyinstaller-toc" / "sanitized" / Path(*safe_name.parts)
                        stored.parent.mkdir(parents=True, exist_ok=True)
                        stored.write_bytes(sanitized)
                        entry.update({
                            "parse_status": "PARSED",
                            "stored_path": stored.relative_to(output).as_posix(),
                            "stored_size": len(sanitized),
                            "stored_sha256": hashlib.sha256(sanitized).hexdigest(),
                        })
                        lower_name = path.name.casefold()
                        if lower_name.startswith("analysis-"):
                            analysis.extend(records)
                        elif lower_name.startswith("collect-"):
                            collected.extend(records)
                        error = None
        if error is not None:
            parse_errors.append(error)
        entries.append(entry)
    result = {
        "status": "AVAILABLE" if entries else "MISSING",
        "preservation_status": "PRESERVED" if entries else UNKNOWN,
        "parse_status": ("FAILED" if parse_errors else "PARSED") if entries else UNKNOWN,
        "root": _display_path(root, roots) if root else UNKNOWN,
        "files": entries,
        "missing_references": sorted(set(missing)),
        "parse_errors": parse_errors,
    }
    _json_write(output / "pyinstaller-toc-inventory.json", result)
    return analysis, collected, result


def _toc_matches_stage(destination, stage_path):
    left = PurePosixPath(destination.replace("\\", "/")).as_posix().casefold()
    right = PurePosixPath(stage_path.replace("\\", "/")).as_posix().casefold()
    # PyInstaller may store bundle entries relative to its contents directory,
    # while the final onedir tree prefixes them with that directory name.
    return left == right or right == "_internal/" + left or left == "_internal/" + right


def _pe_info(path):
    result = {"architecture": UNKNOWN, "machine": UNKNOWN,
              "file_version": UNKNOWN, "product_version": UNKNOWN,
              "certificate_table": UNKNOWN, "manifest": UNKNOWN}
    try:
        data = Path(path).read_bytes()
        if len(data) < 64 or data[:2] != b"MZ":
            return result
        pe_offset = struct.unpack_from("<I", data, 0x3C)[0]
        if pe_offset + 24 > len(data) or data[pe_offset:pe_offset + 4] != b"PE\0\0":
            return result
        machine = struct.unpack_from("<H", data, pe_offset + 4)[0]
        result["machine"] = f"0x{machine:04x}"
        result["architecture"] = {0x8664: "x64", 0x14C: "x86", 0xAA64: "ARM64"}.get(machine, UNKNOWN)
        optional_size = struct.unpack_from("<H", data, pe_offset + 20)[0]
        optional = pe_offset + 24
        magic = struct.unpack_from("<H", data, optional)[0]
        directory = optional + (112 if magic == 0x20B else 96 if magic == 0x10B else optional_size)
        # PE data directory 4 is the certificate table (file offset, size).
        cert_entry = directory + 4 * 8
        if cert_entry + 8 <= len(data):
            cert_offset, cert_size = struct.unpack_from("<II", data, cert_entry)
            result["certificate_table"] = "PRESENT" if cert_offset and cert_size else "ABSENT"
        return result
    except (OSError, struct.error, ValueError):
        return result


def _version_and_signature(path, roots=()):
    """Ask Windows tools for resources/signature; absence is explicitly UNKNOWN."""
    info = {"version_information": UNKNOWN, "authenticode": {
        "status": UNKNOWN, "tool": UNKNOWN, "certificate_chain": UNKNOWN,
    }}
    if os.name != "nt":
        return info
    try:
        ps = shutil.which("powershell.exe") or shutil.which("pwsh.exe")
        if ps:
            command = ("$v=(Get-Item -LiteralPath $args[0]).VersionInfo; "
                       "ConvertTo-Json @{file_version=$v.FileVersion;product_version=$v.ProductVersion} -Compress")
            proc = subprocess.run([ps, "-NoProfile", "-NonInteractive", "-Command", command,
                                   str(path)], capture_output=True, text=True, timeout=15)
            if proc.returncode == 0:
                info["version_information"] = json.loads(proc.stdout)
    except (OSError, subprocess.SubprocessError, json.JSONDecodeError):
        pass
    signtool = shutil.which("signtool.exe") or shutil.which("signtool")
    if not signtool:
        sdk_roots = [os.environ.get("ProgramFiles(x86)"), os.environ.get("ProgramFiles")]
        candidates = []
        for sdk_root in filter(None, sdk_roots):
            sdk_bin = Path(sdk_root) / "Windows Kits" / "10" / "bin"
            if sdk_bin.is_dir():
                candidates.extend(sdk_bin.glob("*/x64/signtool.exe"))
        if candidates:
            signtool = str(sorted(candidates, key=lambda p: p.parent.parent.name)[-1])
    if signtool:
        try:
            proc = subprocess.run([signtool, "verify", "/pa", "/all", "/v", str(path)],
                                  capture_output=True, text=True, timeout=30)
            output = (proc.stdout + "\n" + proc.stderr)
            for full_path in (str(path), str(path).replace("/", "\\")):
                output = output.replace(full_path, _display_path(path, roots))
            output = output[:12000]
            no_signature = bool(re.search(r"no signature|not signed|no certificates were found",
                                          output, re.IGNORECASE))
            info["authenticode"] = {
                "status": "VERIFIED" if proc.returncode == 0 else "NO_SIGNATURE" if no_signature else "FAILED",
                "tool": _display_path(signtool, roots),
                "certificate_chain": ("VERIFIED_BY_SIGNTOOL" if proc.returncode == 0 else
                                      "NOT_APPLICABLE" if no_signature else "FAILED_OR_UNTRUSTED"),
                "exit_code": proc.returncode,
                "output": output,
            }
        except (OSError, subprocess.SubprocessError) as exc:
            info["authenticode"] = {"status": "ERROR", "tool": _display_path(signtool, roots),
                                    "certificate_chain": UNKNOWN, "error": type(exc).__name__}
    return info


def _lookup_diagnostics(staged_dll_names=()):
    found = []
    path_value = os.environ.get("PATH", "")
    lookup_names = DLL_LOOKUP_NAMES | {str(name).casefold() for name in staged_dll_names}
    for order, raw_dir in enumerate(path_value.split(os.pathsep)):
        if not raw_dir:
            continue
        normalized = ntpath.normcase(ntpath.normpath(raw_dir))
        path_id = hashlib.sha256(normalized.encode("utf-8")).hexdigest()
        try:
            for name in sorted(lookup_names):
                candidate = Path(raw_dir) / name
                if candidate.is_file():
                    found.append({"path_order": order, "path_id": path_id, "name": name,
                                  "size": candidate.stat().st_size, "sha256": sha256_file(candidate)})
        except OSError:
            continue
    return {"search_path_directories": len([p for p in path_value.split(os.pathsep) if p]),
            "matching_candidates": found}


def _inventory(stage):
    inventory = []
    for path in sorted(Path(stage).rglob("*")):
        if path.is_file():
            relative = path.relative_to(stage).as_posix()
            inventory.append({"path": relative, "size": path.stat().st_size,
                              "sha256": sha256_file(path), "is_dll": path.suffix.casefold() == ".dll"})
    return inventory


def _verify_zip_dlls(zip_path, stage, dlls):
    with zipfile.ZipFile(zip_path) as archive:
        names = set(archive.namelist())
        for item in dlls:
            member = f"LogicSpace/{item['stage_path']}"
            if member not in names:
                raise ValueError(f"Portable ZIP is missing staged DLL: {member}")
            data = archive.read(member)
            if hashlib.sha256(data).hexdigest() != item["sha256"]:
                raise ValueError(f"Portable ZIP DLL hash mismatch: {member}")


def _verify_zip_inventory(zip_path, inventory):
    with zipfile.ZipFile(zip_path) as archive:
        names = archive.namelist()
        files = [name for name in names if not name.endswith("/")]
        if len(files) != len(set(files)):
            raise ValueError("Portable ZIP contains duplicate member names")
        unexpected = [name for name in files if not name.startswith("LogicSpace/")]
        unsafe = [name for name in files if ".." in PurePosixPath(name).parts or name.startswith("/")]
        if unexpected or unsafe:
            raise ValueError(f"Portable ZIP contains unexpected or unsafe members: {unexpected + unsafe}")
        actual = {name.removeprefix("LogicSpace/"): hashlib.sha256(archive.read(name)).hexdigest()
                  for name in files}
    expected = {entry["path"]: entry["sha256"] for entry in inventory}
    if expected != actual:
        missing = sorted(set(expected) - set(actual))
        extra = sorted(set(actual) - set(expected))
        changed = sorted(name for name in set(expected) & set(actual) if expected[name] != actual[name])
        raise ValueError(f"Portable ZIP differs from staging inventory; missing={missing}, extra={extra}, hash_mismatch={changed}")


def collect(stage, output, analysis_toc=None, collect_toc=None, pip_report=None, portable_zip=None,
            installer_exe=None, toc_root=None, build_root=None):
    stage, output = Path(stage).resolve(), Path(output).resolve()
    if not stage.is_dir():
        raise ValueError(f"Staging directory is missing: {stage}")
    output.mkdir(parents=True, exist_ok=True)
    roots = [("STAGE", stage)]
    if build_root:
        roots.append(("BUILD", Path(build_root).resolve()))
    if toc_root:
        roots.append(("WORK", Path(toc_root).resolve()))
    roots.append(("PYTHON", Path(sys.prefix).resolve()))
    analysis, collected, toc_inventory = _collect_tocs(
        toc_root, analysis_toc, collect_toc, output, roots)
    distributions = _installed_distributions()
    pip_data = _load_pip_report(pip_report)
    if pip_report and pip_data["status"] == "INVALID":
        raise ValueError("pip installation report is malformed: " + pip_data["error"])
    _json_write(output / "pip-install-report.json", pip_data)
    dependency_inventory = [{"name": dist.metadata.get("Name") or UNKNOWN,
                             "version": dist.version or UNKNOWN,
                             "license": dist.metadata.get("License") or UNKNOWN,
                             "license_expression": dist.metadata.get("License-Expression") or UNKNOWN,
                             "license_classifiers": [c for c in dist.metadata.get_all("Classifier", [])
                                                     if c.startswith("License ::")],
                             "direct_url": _direct_url_origin(dist.read_text("direct_url.json"))}
                            for dist in importlib.metadata.distributions()]
    _json_write(output / "dependency-inventory.json", {
        "python": sys.version, "platform": sys.platform,
        "distributions": sorted(dependency_inventory, key=lambda x: (x["name"].casefold(), x["version"])),
    })
    _json_write(output / "toolchain-inventory.json", _toolchain_inventory(roots))
    inventory = _inventory(stage)
    _json_write(output / "staging-manifest.json", {"stage_root": "$STAGE", "files": inventory})
    if portable_zip:
        _verify_zip_inventory(portable_zip, inventory)
    _json_write(output / "dll-lookup.json", _lookup_diagnostics(
        entry["path"].rsplit("/", 1)[-1] for entry in inventory if entry["is_dll"]))
    dlls = []
    stage_dlls = [entry for entry in inventory if entry["is_dll"]]
    for entry in stage_dlls:
        stage_path = entry["path"]
        toc_matches = [record for record in collected
                       if _toc_matches_stage(record["destination"], stage_path)]
        sources = sorted({r["source"] for r in toc_matches})
        if len(sources) > 1:
            raise ValueError(f"Conflicting PyInstaller TOC sources for staged DLL: {stage_path}")
        source = sources[0] if len(sources) == 1 else UNKNOWN
        source_exists = source != UNKNOWN and Path(source).is_file()
        source_hash = sha256_file(Path(source)) if source_exists else UNKNOWN
        source_size = Path(source).stat().st_size if source_exists else UNKNOWN
        if source_exists and source_hash != entry["sha256"]:
            raise ValueError(f"PyInstaller TOC source hash differs from staged DLL: {stage_path}")
        package = _package_for_source(source if source_exists else UNKNOWN, distributions, pip_data)
        toc_records = [{"source": _display_path(r["source"], roots), "destination": r["destination"],
                        "typecode": r["typecode"]} for r in toc_matches]
        analysis_records = ([{"source": _display_path(r["source"], roots), "destination": r["destination"],
                              "typecode": r["typecode"]} for r in analysis
                            if str(Path(r["source"]).resolve()).casefold()
                            == str(Path(source).resolve()).casefold()]
                           if source_exists else [])
        if source_exists:
            origin_status = "SOURCE_PATH_AND_HASH_MATCHED"
        else:
            origin_status = UNKNOWN
        windows_metadata = _version_and_signature(stage / stage_path, roots)
        version_metadata = windows_metadata.get("version_information")
        pe_info = _pe_info(stage / stage_path)
        if isinstance(version_metadata, dict):
            pe_info["file_version"] = version_metadata.get("file_version") or UNKNOWN
            pe_info["product_version"] = version_metadata.get("product_version") or UNKNOWN
        item = {
            "stage_path": stage_path, "portable_archive_path": f"LogicSpace/{stage_path}",
            "installer_payload_relative_path": stage_path,
            "sha256": entry["sha256"], "size": entry["size"],
            "original_source_path": _display_path(source, roots) if source_exists else UNKNOWN,
            "source_path_id": (hashlib.sha256(str(Path(source).resolve()).casefold().encode("utf-8")).hexdigest()
                               if source_exists else UNKNOWN),
            "source_sha256": source_hash, "source_size": source_size,
            "package": package, "pe": pe_info,
            "windows_metadata": windows_metadata,
            "analysis_toc": analysis_records, "collect_toc": toc_records,
            "origin_status": origin_status,
        }
        dlls.append(item)
    if portable_zip:
        _verify_zip_dlls(portable_zip, stage, dlls)
    build_environment = {key: os.environ.get(key, UNKNOWN) for key in
                         ("GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT", "GITHUB_WORKFLOW",
                          "GITHUB_SHA", "RUNNER_OS", "RUNNER_ARCH")}
    artifacts = {}
    for key, candidate in (("portable_zip", portable_zip), ("installer", installer_exe)):
        artifacts[key] = ({"path": Path(candidate).name, "size": Path(candidate).stat().st_size,
                           "sha256": sha256_file(Path(candidate))}
                          if candidate and Path(candidate).is_file() else UNKNOWN)
    document = {"format": FORMAT, "build_environment": build_environment, "artifacts": artifacts,
                "stage_root": "$STAGE",
                "portable_zip": Path(portable_zip).name if portable_zip else UNKNOWN,
                "dll_count": len(dlls), "dlls": dlls,
                "pyinstaller_toc": toc_inventory,
                "toc_availability": {"Analysis": _toc_role_status(toc_inventory, "analysis-"),
                                     "PYZ": _toc_role_status(toc_inventory, "pyz-"),
                                     "EXE": _toc_role_status(toc_inventory, "exe-"),
                                     "COLLECT": _toc_role_status(toc_inventory, "collect-"),
                                     "analysis_dll_records": len(analysis),
                                     "collect_dll_records": len(collected)},
                "notes": ["UNKNOWN means evidence was not available; no source is inferred from filename or PE metadata.",
                          "Authenticode verification is reported only when signtool was available."]}
    _json_write(output / "dll-provenance.json", document)
    if toc_inventory["parse_errors"]:
        first = toc_inventory["parse_errors"][0]
        location = ""
        if first["line"] is not None:
            location = f" at line {first['line']}"
            if first["column"] is not None:
                location += f", column {first['column']}"
        raise ValueError(
            f"PyInstaller TOC parsing failed for {first['filename']} "
            f"during {first['stage']} ({first['exception_class']}){location}: {first['message']}"
        )
    return document


def _toc_role_status(inventory, prefix):
    entries = [item for item in inventory["files"]
               if PurePosixPath(item["relative_path"]).name.casefold().startswith(prefix)]
    if not entries:
        return UNKNOWN
    return "FAILED" if any(item["parse_status"] != "PARSED" for item in entries) else "PARSED"


def verify_installed(stage, installed, evidence, output, installer_exe=None):
    stage, installed = Path(stage), Path(installed)
    provenance = json.loads((Path(evidence) / "dll-provenance.json").read_text(encoding="utf-8"))
    expected = {item["stage_path"]: item["sha256"] for item in provenance.get("dlls", [])}
    staging_manifest = json.loads((Path(evidence) / "staging-manifest.json").read_text(encoding="utf-8"))
    expected_files = {item["path"]: item["sha256"] for item in staging_manifest.get("files", [])}
    expected_installer = provenance.get("artifacts", {}).get("installer", UNKNOWN)
    installer_hash_status = "NOT_REQUESTED"
    installer_hash = UNKNOWN
    if installer_exe is not None:
        expected_hash = expected_installer.get("sha256") if isinstance(expected_installer, dict) else UNKNOWN
        if not _valid_sha256(expected_hash):
            raise ValueError("Installer SHA-256 is missing or invalid in provenance manifest")
        installer_hash = sha256_file(installer_exe)
        if installer_hash.lower() != expected_hash.lower():
            raise ValueError("Installer executable differs from its recorded artifact hash")
        installer_hash_status = "VERIFIED"
    staged = {path.relative_to(stage).as_posix(): sha256_file(path)
              for path in stage.rglob("*") if path.is_file()}
    actual = {path.relative_to(installed).as_posix(): sha256_file(path)
              for path in installed.rglob("*") if path.is_file()}
    if expected_files != staged:
        raise ValueError("Staged files no longer match the recorded staging manifest")
    installed_payload = {name: digest for name, digest in actual.items() if name != "Uninstall.exe"}
    if expected_files != installed_payload:
        missing = sorted(set(expected_files) - set(installed_payload))
        extra = sorted(set(installed_payload) - set(expected_files))
        changed = sorted(name for name in set(expected_files) & set(installed_payload)
                         if expected_files[name] != installed_payload[name])
        raise ValueError(f"Installed payload differs; missing={missing}, extra={extra}, hash_mismatch={changed}")
    actual_dlls = {name: value for name, value in actual.items() if name.lower().endswith(".dll")}
    if expected != actual_dlls:
        missing = sorted(set(expected) - set(actual_dlls))
        extra = sorted(set(actual_dlls) - set(expected))
        changed = sorted(name for name in set(expected) & set(actual_dlls)
                         if expected[name] != actual_dlls[name])
        raise ValueError(f"Installed DLL set differs; missing={missing}, extra={extra}, hash_mismatch={changed}")
    result = {"format": "logicspace-installed-dll-verification-v1", "status": "PASS",
              "dll_count": len(expected), "payload_file_count": len(expected_files),
              "dlls": expected, "payload_files": expected_files,
              "installer_hash_status": installer_hash_status,
              "installer_executable_sha256": installer_hash}
    _json_write(Path(output), result)
    return result


def finalize_evidence(directory):
    directory = Path(directory)
    files = sorted(p for p in directory.rglob("*") if p.is_file() and p.name != "evidence.sha256")
    lines = [f"{sha256_file(path)}  {path.relative_to(directory).as_posix()}" for path in files]
    (directory / "evidence.sha256").write_text("\n".join(lines) + "\n", encoding="ascii")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    collect_parser = sub.add_parser("collect")
    collect_parser.add_argument("--stage", required=True)
    collect_parser.add_argument("--output", required=True)
    collect_parser.add_argument("--analysis-toc")
    collect_parser.add_argument("--collect-toc")
    collect_parser.add_argument("--toc-root")
    collect_parser.add_argument("--build-root")
    collect_parser.add_argument("--pip-report")
    collect_parser.add_argument("--portable-zip")
    verify = sub.add_parser("verify-installed")
    verify.add_argument("--stage", required=True)
    verify.add_argument("--installed", required=True)
    verify.add_argument("--evidence", required=True)
    verify.add_argument("--output", required=True)
    verify.add_argument("--installer")
    finalize = sub.add_parser("finalize-evidence")
    finalize.add_argument("--directory", required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "collect":
            collect(args.stage, args.output, args.analysis_toc, args.collect_toc,
                    args.pip_report, args.portable_zip, toc_root=args.toc_root,
                    build_root=args.build_root)
        elif args.command == "verify-installed":
            verify_installed(args.stage, args.installed, args.evidence, args.output, args.installer)
        else:
            finalize_evidence(args.directory)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"Windows provenance error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
