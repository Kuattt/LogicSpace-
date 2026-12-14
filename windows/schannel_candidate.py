"""Build and verify an isolated Schannel-only Qt TLS Windows candidate."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import subprocess
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from windows.build import (BUILD, OUTPUT, ROOT as BUILD_ROOT, STAGE, VERSION, digest,
                           find_makensis, make_icon, verify_stage)
from release_document_manifest import document_paths, verify_zip as verify_release_document_zip
from release_document_manifest import verify_zip_markdown
from version import APP_VERSION

EXCLUDED = (
    "_internal/PySide6/plugins/tls/qopensslbackend.dll",
    "_internal/libcrypto-3-x64.dll",
    "_internal/libssl-3-x64.dll",
)
SCHANNEL = "_internal/PySide6/plugins/tls/qschannelbackend.dll"
PYTHON_OPENSSL = ("_internal/libcrypto-3.dll", "_internal/libssl-3.dll")
FORMAT = "logicspace-windows-schannel-candidate-v1"


def build_candidate_portable(stage: Path, output: Path) -> Path:
    """Create the isolated candidate ZIP without changing production packaging."""
    stage, output = Path(stage), Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for path in sorted(stage.rglob("*")):
            if path.is_file():
                archive.write(path, "LogicSpace/" + path.relative_to(stage).as_posix())
    with zipfile.ZipFile(output) as archive:
        bad = archive.testzip()
        if bad:
            raise ValueError(f"Candidate Portable ZIP has a damaged member: {bad}")
        if "LogicSpace/LogicSpace.exe" not in archive.namelist():
            raise ValueError("Candidate Portable ZIP does not contain LogicSpace.exe")
    verify_release_document_zip(output, "windows", "LogicSpace", BUILD_ROOT)
    verify_zip_markdown(output, "LogicSpace", document_paths("windows"))
    return output


def build_candidate_installer(stage: Path, installer: Path, icon: Path, script_path: Path,
                              compiler: Path | None = None) -> Path:
    """Build a separate NSIS installer from the candidate stage."""
    stage, installer, script_path = Path(stage), Path(installer), Path(script_path)
    compiler = Path(compiler) if compiler else find_makensis()
    installer.parent.mkdir(parents=True, exist_ok=True)

    def literal(path):
        value = str(path)
        if '"' in value or "$" in value:
            raise ValueError("NSIS source paths cannot contain quotes or dollar signs")
        return value

    files = [path for path in sorted(stage.rglob("*")) if path.is_file()]
    install_commands = []
    for path in files:
        relative = path.relative_to(stage)
        destination = "\\".join(relative.parent.parts)
        install_commands.append(f'  SetOutPath "$INSTDIR{chr(92) + destination if destination else ""}"')
        install_commands.append(f'  File "{literal(path)}"')
    uninstall_commands = [
        f'  Delete "$INSTDIR\\{literal(path.relative_to(stage)).replace(os.sep, chr(92))}"'
        for path in files
    ]
    directories = sorted((path.relative_to(stage) for path in stage.rglob("*") if path.is_dir()),
                         key=lambda path: (len(path.parts), str(path)), reverse=True)
    remove_dirs = [f'  RMDir "$INSTDIR\\{literal(path).replace(os.sep, chr(92))}"' for path in directories]
    template = (BUILD_ROOT / "windows" / "LogicSpace.nsi.in").read_text(encoding="utf-8")
    script = (template.replace("@VERSION4@", VERSION + ".0")
              .replace("@VERSION@", VERSION)
              .replace("@OUTPUT@", literal(installer))
              .replace("@ICON@", literal(icon))
              .replace("@INSTALL_FILES@", "\n".join(install_commands))
              .replace("@UNINSTALL_FILES@", "\n".join(uninstall_commands))
              .replace("@REMOVE_DIRS@", "\n".join(remove_dirs)))
    script_path.parent.mkdir(parents=True, exist_ok=True)
    script_path.write_text(script, encoding="utf-8")
    subprocess.run([str(compiler), str(script_path)], cwd=BUILD_ROOT, check=True)
    if not installer.is_file() or installer.stat().st_size < 1024:
        raise ValueError("NSIS did not produce a usable Schannel candidate installer")
    with installer.open("rb") as stream:
        if stream.read(2) != b"MZ":
            raise ValueError("NSIS did not produce a valid Schannel candidate installer")
    return installer


def inventory(stage: Path) -> dict[str, dict[str, int | str]]:
    result = {}
    for path in sorted(Path(stage).rglob("*")):
        if path.is_symlink():
            raise ValueError(f"Candidate stage contains a symbolic link: {path.name}")
        if path.is_file():
            relative = path.relative_to(stage).as_posix()
            result[relative] = {"sha256": digest(path), "size": path.stat().st_size}
    return result


def prepare_candidate_stage(source: Path, candidate: Path) -> dict:
    source, candidate = Path(source), Path(candidate)
    if not source.is_dir():
        raise ValueError("Production Windows stage is missing")
    if candidate.exists():
        shutil.rmtree(candidate)
    shutil.copytree(source, candidate)
    original = inventory(source)
    excluded_names = {PurePosixPath(name).name.casefold() for name in EXCLUDED}
    duplicate_names = [name for name in original
                       if PurePosixPath(name).name.casefold() in excluded_names and name not in EXCLUDED]
    if duplicate_names:
        raise ValueError("Production stage has duplicate Qt OpenSSL target names: " +
                         ", ".join(sorted(duplicate_names)))
    for name in EXCLUDED:
        if name not in original:
            raise ValueError(f"Required Qt OpenSSL file is missing from production stage: {name}")
    if SCHANNEL not in original:
        raise ValueError("Qt Schannel backend is missing from production stage")
    for name in PYTHON_OPENSSL:
        if name not in original:
            raise ValueError(f"CPython OpenSSL runtime is missing: {name}")

    removed = []
    for name in EXCLUDED:
        path = candidate / Path(*PurePosixPath(name).parts)
        removed.append({"path": name, **original[name]})
        path.unlink()

    expected = {name: metadata for name, metadata in original.items() if name not in EXCLUDED}
    actual = inventory(candidate)
    if actual != expected:
        raise ValueError("Schannel candidate differs from production stage beyond the three approved removals")
    verify_stage(candidate)
    return {"removed_files": removed, "source_files": original, "candidate_files": actual}


def verify_candidate_zip(path: Path, manifest: dict) -> None:
    files = manifest.get("candidate_files")
    if not isinstance(files, dict):
        raise ValueError("Candidate manifest has no file inventory")
    expected_names = {"LogicSpace/" + name for name in files}
    with zipfile.ZipFile(path) as archive:
        if archive.testzip():
            raise ValueError("Candidate Portable ZIP failed CRC verification")
        names = archive.namelist()
        if len(names) != len(set(names)) or set(names) != expected_names:
            raise ValueError("Candidate Portable ZIP members differ from the candidate manifest")
        for name, metadata in files.items():
            member = "LogicSpace/" + name
            body = archive.read(member)
            if hashlib.sha256(body).hexdigest() != metadata["sha256"] or len(body) != metadata["size"]:
                raise ValueError(f"Candidate Portable ZIP hash mismatch: {member}")
        excluded_names = {PurePosixPath(name).name.casefold() for name in EXCLUDED}
        if any(PurePosixPath(name).name.casefold() in excluded_names for name in names):
            raise ValueError("Candidate Portable ZIP contains an excluded Qt OpenSSL file")


def verify_production_zip(path: Path, source_files: dict) -> None:
    expected = {"LogicSpace/" + name for name in source_files}
    with zipfile.ZipFile(path) as archive:
        if archive.testzip():
            raise ValueError("Production Portable ZIP failed CRC verification")
        names = archive.namelist()
        if len(names) != len(set(names)) or set(names) != expected:
            raise ValueError("Production Portable ZIP members differ from the recorded stage")
        for name, metadata in source_files.items():
            body = archive.read("LogicSpace/" + name)
            if hashlib.sha256(body).hexdigest() != metadata["sha256"] or len(body) != metadata["size"]:
                raise ValueError(f"Production Portable ZIP hash mismatch: LogicSpace/{name}")


def verify_candidate_artifacts(directory: Path, manifest: dict) -> None:
    root = Path(directory)
    artifacts = manifest.get("artifacts")
    if not isinstance(artifacts, dict) or set(artifacts) != {
            "LogicSpace-Windows-x64-schannel.zip", "LogicSpace-Setup-schannel.exe"}:
        raise ValueError("Candidate manifest has an invalid artifact set")
    for name, metadata in artifacts.items():
        path = root / name
        if not path.is_file() or digest(path) != metadata.get("sha256") or path.stat().st_size != metadata.get("size"):
            raise ValueError(f"Candidate artifact hash mismatch: {name}")
    sums_path = root / "SHA256SUMS.txt"
    expected_sums = "".join(f"{artifacts[name]['sha256']}  {name}\n" for name in artifacts)
    if not sums_path.is_file() or sums_path.read_text(encoding="ascii") != expected_sums:
        raise ValueError("Candidate SHA256SUMS.txt differs from its manifest")


def verify_candidate_directory(path: Path, manifest: dict, allow_uninstaller: bool = False) -> None:
    root = Path(path)
    expected = manifest.get("candidate_files")
    if not isinstance(expected, dict):
        raise ValueError("Candidate manifest has no file inventory")
    for name, metadata in expected.items():
        target = root / Path(*PurePosixPath(name).parts)
        if not target.is_file() or digest(target) != metadata["sha256"] or target.stat().st_size != metadata["size"]:
            raise ValueError(f"Candidate installed payload mismatch: {name}")
    extras = {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()} - set(expected)
    allowed = {"Uninstall.exe"} if allow_uninstaller else set()
    if extras - allowed:
        raise ValueError("Candidate contains unexpected installed files: " + ", ".join(sorted(extras - allowed)))
    if allow_uninstaller and "Uninstall.exe" not in extras:
        raise ValueError("Candidate installer did not install Uninstall.exe")
    excluded_names = {PurePosixPath(name).name.casefold() for name in EXCLUDED}
    present_excluded = [p.relative_to(root).as_posix() for p in root.rglob("*")
                        if p.is_file() and p.name.casefold() in excluded_names]
    if present_excluded:
        raise ValueError("Excluded Qt OpenSSL files are present: " + ", ".join(sorted(present_excluded)))
    for name in (SCHANNEL, *PYTHON_OPENSSL):
        if name not in expected or not (root / Path(*PurePosixPath(name).parts)).is_file():
            raise ValueError(f"Required TLS runtime file is missing: {name}")


def build_candidate(output: Path = OUTPUT / "candidates" / "schannel",
                    source: Path = STAGE, production_portable: Path = OUTPUT / "LogicSpace-Windows-x64.zip",
                    provenance: Path = OUTPUT / "provenance",
                    production_installer: Path = OUTPUT / "LogicSpace-Setup.exe",
                    compiler: Path | None = None) -> dict:
    output, source = Path(output), Path(source)
    if not production_portable.is_file():
        raise ValueError("Production portable ZIP is missing")
    if not Path(production_installer).is_file():
        raise ValueError("Production installer is missing")
    evidence_stage_manifest = Path(provenance) / "staging-manifest.json"
    evidence_tocs = Path(provenance) / "pyinstaller-toc-inventory.json"
    if not evidence_stage_manifest.is_file() or not evidence_tocs.is_file():
        raise ValueError("Production staging manifest or PyInstaller TOC inventory is missing")

    candidate_stage = BUILD / "schannel-candidate-stage"
    stage_data = prepare_candidate_stage(source, candidate_stage)
    recorded_stage = json.loads(evidence_stage_manifest.read_text(encoding="utf-8"))
    recorded_files = {item["path"]: {"sha256": item["sha256"], "size": item["size"]}
                      for item in recorded_stage.get("files", [])}
    if recorded_files != stage_data["source_files"]:
        raise ValueError("Production stage differs from the recorded staging manifest")
    verify_production_zip(production_portable, stage_data["source_files"])
    icon = BUILD / "logicspace.ico"
    if not icon.is_file():
        make_icon(ROOT / "resources" / "logicspace.png", icon)

    output.mkdir(parents=True, exist_ok=True)
    portable = build_candidate_portable(candidate_stage, output / "LogicSpace-Windows-x64-schannel.zip")
    installer = build_candidate_installer(
        candidate_stage, output / "LogicSpace-Setup-schannel.exe", icon,
        output / "LogicSpace-schannel.generated.nsi", compiler or find_makensis())

    manifest = {
        "format": FORMAT,
        "version": APP_VERSION,
        "source_stage_manifest_sha256": digest(evidence_stage_manifest),
        "pyinstaller_toc_inventory_sha256": digest(evidence_tocs),
        "production_portable": {
            "filename": Path(production_portable).name,
            "sha256": digest(production_portable),
            "size": Path(production_portable).stat().st_size,
        },
        "production_installer": {
            "filename": Path(production_installer).name,
            "sha256": digest(production_installer),
            "size": Path(production_installer).stat().st_size,
        },
        "removed_files": stage_data["removed_files"],
        "source_files": stage_data["source_files"],
        "candidate_files": stage_data["candidate_files"],
        "artifacts": {
            portable.name: {"sha256": digest(portable), "size": portable.stat().st_size},
            installer.name: {"sha256": digest(installer), "size": installer.stat().st_size},
        },
        "tls": {
            "qt_backend": SCHANNEL,
            "python_openssl_files": list(PYTHON_OPENSSL),
            "python_openssl_files_retained": {
                name: stage_data["candidate_files"][name] for name in PYTHON_OPENSSL
            },
        },
    }
    (output / "candidate-manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    (output / "SHA256SUMS.txt").write_text(
        "".join(f"{item['sha256']}  {name}\n" for name, item in manifest["artifacts"].items()),
        encoding="ascii")
    verify_candidate_zip(portable, manifest)
    verify_candidate_artifacts(output, manifest)
    verify_candidate_directory(candidate_stage, manifest)
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("build", "verify-artifacts", "verify-zip", "verify-dir"))
    parser.add_argument("--output", type=Path, default=OUTPUT / "candidates" / "schannel")
    parser.add_argument("--stage", type=Path, default=STAGE)
    parser.add_argument("--portable", type=Path)
    parser.add_argument("--production-portable", type=Path, default=OUTPUT / "LogicSpace-Windows-x64.zip")
    parser.add_argument("--production-installer", type=Path, default=OUTPUT / "LogicSpace-Setup.exe")
    parser.add_argument("--provenance", type=Path, default=OUTPUT / "provenance")
    parser.add_argument("--manifest", type=Path)
    parser.add_argument("--path", type=Path)
    args = parser.parse_args()
    if args.command == "build":
        report = build_candidate(args.output, args.stage, args.production_portable, args.provenance,
                                 args.production_installer)
        print(json.dumps({"portable": report["artifacts"], "removed": report["removed_files"]}, indent=2))
    else:
        manifest_path = args.manifest or args.output / "candidate-manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if args.command == "verify-zip":
            if not args.portable:
                parser.error("--portable is required for verify-zip")
            verify_candidate_zip(args.portable, manifest)
            if digest(args.portable) != manifest["artifacts"][args.portable.name]["sha256"]:
                raise ValueError("Candidate ZIP artifact SHA-256 differs from manifest")
            verify_candidate_artifacts(args.output, manifest)
        elif args.command == "verify-artifacts":
            verify_candidate_artifacts(args.output, manifest)
        else:
            if not args.path:
                parser.error("--path is required for verify-dir")
            verify_candidate_directory(args.path, manifest, allow_uninstaller=True)
        print(f"Verified candidate {args.command}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
