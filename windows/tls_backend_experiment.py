"""Run isolated Qt TLS backend checks against a Windows Portable ZIP."""
from __future__ import annotations

import argparse
import ctypes
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from version import APP_VERSION

QT_OPENSSL_FILES = (
    "LogicSpace/_internal/PySide6/plugins/tls/qopensslbackend.dll",
    "LogicSpace/_internal/libcrypto-3-x64.dll",
    "LogicSpace/_internal/libssl-3-x64.dll",
)
HTTPS_URL = "https://api.github.com/"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def safe_extract(archive: zipfile.ZipFile, destination: Path) -> None:
    for item in archive.infolist():
        name = PurePosixPath(item.filename)
        if name.is_absolute() or ".." in name.parts or "\\" in item.filename:
            raise ValueError("Portable ZIP contains an unsafe path")
        archive.extract(item, destination)


def windows_test_environment(app_root: Path, repo: Path) -> dict[str, str]:
    internal = app_root / "_internal"
    pyside = internal / "PySide6"
    system_root = Path(os.environ.get("SystemRoot", r"C:\Windows"))
    safe_path = [internal, pyside, Path(sys.executable).parent,
                 system_root / "System32", system_root]
    git_executable = shutil.which("git")
    if git_executable:
        # The release test suite has a regression test that invokes git.
        # Keep its executable available without restoring the runner's full PATH.
        safe_path.append(Path(git_executable).resolve().parent)
    env = os.environ.copy()
    env["PATH"] = os.pathsep.join(str(path) for path in safe_path)
    env["PYTHONPATH"] = os.pathsep.join((str(internal), str(repo)))
    env["QT_PLUGIN_PATH"] = str(pyside / "plugins")
    env["QT_QPA_PLATFORM_PLUGIN_PATH"] = str(pyside / "plugins" / "platforms")
    env["QT_QPA_PLATFORM"] = "offscreen"
    return env


def run_child(arguments: list[str], env: dict[str, str], timeout: int = 90) -> dict:
    try:
        result = subprocess.run([sys.executable, str(Path(__file__).resolve()), *arguments],
                                env=env, text=True, capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return {"passed": False, "exception": "ChildTimeout", "timeout_seconds": timeout}
    for line in reversed(result.stdout.splitlines()):
        try:
            payload = json.loads(line)
        except ValueError:
            continue
        if isinstance(payload, dict):
            payload["process_exit_code"] = result.returncode
            return payload
    return {"passed": False, "process_exit_code": result.returncode,
            "failure": "No structured result returned", "exception": "ChildProcessError"}


def safe_test_diagnostics(records: list[tuple[object, str]]) -> list[dict[str, str]]:
    diagnostics = []
    for test, traceback_text in records:
        lines = [line.strip() for line in traceback_text.splitlines() if line.strip()]
        detail = lines[-1] if lines else "No traceback detail"
        detail = re.sub(r"(?i)(?:[a-z]:\\|\\\\)[^\r\n\"']+", "$PATH", detail)
        detail = re.sub(r"(?<![A-Za-z0-9])/(?:home|Users|runner)/[^\r\n\"']+", "$PATH", detail)
        diagnostics.append({"test": test.id(), "detail": detail[:500]})
    return diagnostics


def app_startup(app_root: Path) -> dict:
    app_dir = app_root / "LogicSpace"
    executable = app_dir / "LogicSpace.exe"
    if not executable.is_file():
        return {"passed": False, "failure": "Portable executable missing"}
    env = windows_test_environment(app_dir, Path(__file__).resolve().parents[1])
    try:
        process = subprocess.Popen([str(executable)], cwd=app_dir, env=env,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError as error:
        return {"passed": False, "exception": type(error).__name__}
    try:
        time.sleep(8)
        alive = process.poll() is None
        return {"passed": alive, "alive_after_seconds": 8,
                "failure": None if alive else "Application exited during startup",
                "exit_code": process.poll()}
    finally:
        if process.poll() is None:
            subprocess.run(["taskkill.exe", "/PID", str(process.pid), "/T", "/F"],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()


def updater_check(app_root: Path, env: dict[str, str]) -> dict:
    return run_child(["--child-updater", str(app_root)], env, 45)


def child_updater(app_root: Path) -> dict:
    try:
        internal = app_root / "_internal"
        handle = os.add_dll_directory(str(internal))
        sys.path.insert(0, str(internal))
        import ssl
        from update_model import AUTO_INSTALL_SUPPORTED, fetch_release, find_update
        release = fetch_release()
        newer = find_update(fetch=lambda **_: release)
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.GetModuleHandleW.argtypes = [ctypes.c_wchar_p]
        kernel32.GetModuleHandleW.restype = ctypes.c_void_p
        kernel32.GetModuleFileNameW.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_wchar), ctypes.c_uint32]
        kernel32.GetModuleFileNameW.restype = ctypes.c_uint32

        def is_candidate_library(name: str) -> bool:
            module = kernel32.GetModuleHandleW(name)
            if not module:
                return False
            buffer = ctypes.create_unicode_buffer(32768)
            if not kernel32.GetModuleFileNameW(module, buffer, len(buffer)):
                return False
            try:
                Path(buffer.value).resolve().relative_to(internal.resolve())
                return True
            except ValueError:
                return False

        openssl_from_candidate = is_candidate_library("libssl-3.dll") and is_candidate_library("libcrypto-3.dll")
        return {"https_passed": True, "release_tag": release.tag,
                "update_available": newer is not None,
                "automatic_install_supported": AUTO_INSTALL_SUPPORTED,
                "python_openssl": ssl.OPENSSL_VERSION,
                "openssl_runtime_from_candidate": openssl_from_candidate,
                "default_cert_validation": "CERT_REQUIRED" if ssl.create_default_context().verify_mode == ssl.CERT_REQUIRED else "UNKNOWN",
                "exception": None}
    except Exception as error:  # Report errors as experiment data; don't relabel as a pass.
        return {"https_passed": False, "automatic_install_supported": False,
                "exception": type(error).__name__}
    finally:
        try:
            handle.close()
        except (UnboundLocalError, AttributeError):
            pass


def extract_candidate(portable: Path, destination: Path) -> None:
    with zipfile.ZipFile(portable) as archive:
        damaged = archive.testzip()
        if damaged:
            raise ValueError("Portable ZIP failed integrity check")
        safe_extract(archive, destination)


def experiment(portable: Path, output: Path, candidate_portable: Path,
               candidate_manifest_path: Path) -> dict:
    if os.name != "nt":
        raise RuntimeError("This experiment requires a native Windows runner")
    portable = portable.resolve()
    candidate_portable = candidate_portable.resolve()
    candidate_manifest = json.loads(candidate_manifest_path.read_text(encoding="utf-8"))
    from windows.schannel_candidate import verify_candidate_zip, verify_production_zip
    verify_candidate_zip(candidate_portable, candidate_manifest)
    verify_production_zip(portable, candidate_manifest["source_files"])
    repo = ROOT
    report = {
        "schema": "logicspace-windows-tls-backend-experiment-v1",
        "logicspace_version": APP_VERSION,
        "runner": {"runs_on": "windows-2022",
                   "image_os": os.environ.get("ImageOS", "UNKNOWN"),
                   "image_version": os.environ.get("ImageVersion", "UNKNOWN"),
                   "windows": platform.win32_ver(), "machine": platform.machine(),
                   "python": platform.python_version()},
        "portable_zip": {"sha256": sha256(portable), "bytes": portable.stat().st_size},
        "schannel_candidate_zip": {
            "sha256": sha256(candidate_portable), "bytes": candidate_portable.stat().st_size,
            "installer": candidate_manifest["artifacts"]["LogicSpace-Setup-schannel.exe"],
            "manifest": candidate_manifest_path.name,
        },
        "package_comparison": {
            "production_file_count": len(candidate_manifest["source_files"]),
            "schannel_file_count": len(candidate_manifest["candidate_files"]),
            "removed_file_count": len(candidate_manifest["removed_files"]),
            "portable_size_delta_bytes": candidate_portable.stat().st_size - portable.stat().st_size,
            "production_installer_size_bytes": candidate_manifest["production_installer"]["size"],
            "schannel_installer_size_bytes": candidate_manifest["artifacts"]["LogicSpace-Setup-schannel.exe"]["size"],
            "installer_size_delta_bytes": (
                candidate_manifest["artifacts"]["LogicSpace-Setup-schannel.exe"]["size"] -
                candidate_manifest["production_installer"]["size"]),
        },
        "qt_https_url": HTTPS_URL,
        "certificate_policy": "Default verification; no ignoreSslErrors or custom trust override",
    }

    with tempfile.TemporaryDirectory(prefix="logicspace-tls-baseline-") as baseline_dir, \
            tempfile.TemporaryDirectory(prefix="logicspace-tls-schannel-") as isolated_dir:
        baseline = Path(baseline_dir)
        isolated = Path(isolated_dir)
        extract_candidate(portable, baseline)
        extract_candidate(candidate_portable, isolated)
        baseline_app = baseline / "LogicSpace"
        isolated_app = isolated / "LogicSpace"

        baseline_env = windows_test_environment(baseline_app, repo)
        isolated_env = windows_test_environment(isolated_app, repo)

        report["baseline"] = {
            "default_qt": run_child(["--child-qt", str(baseline_app), "default"], baseline_env),
            "forced_schannel_qt": run_child(["--child-qt", str(baseline_app), "schannel"], baseline_env),
            "windows_test_suite": run_child(["--child-suite", str(baseline_app), "default"], baseline_env, 240),
            "portable_app_startup": app_startup(baseline),
            "python_urllib_updater": updater_check(baseline_app, baseline_env),
        }

        removed = [{"archive_path": "LogicSpace/" + item["path"],
                    "sha256": item["sha256"], "bytes": item["size"]}
                   for item in candidate_manifest["removed_files"]]
        schannel_relative = candidate_manifest["tls"]["qt_backend"]
        schannel_path = isolated_app / Path(*PurePosixPath(schannel_relative).parts)
        python_openssl_present = all(
            (isolated_app / Path(*PurePosixPath(name).parts)).is_file()
            for name in candidate_manifest["tls"]["python_openssl_files"])
        report["experimental"] = {
            "removed_qt_openssl_files": removed,
            "all_target_files_absent": len(removed) == len(QT_OPENSSL_FILES) and all(
                not (isolated / Path(*PurePosixPath(name).parts)).exists()
                for name in QT_OPENSSL_FILES),
            "qschannel_backend_present": schannel_path.is_file(),
            "python_openssl_files_present": python_openssl_present,
            "default_qt": run_child(["--child-qt", str(isolated_app), "default"], isolated_env),
            "windows_test_suite": run_child(["--child-suite", str(isolated_app), "schannel"], isolated_env, 240),
            "portable_app_startup": app_startup(isolated),
            "python_urllib_updater": updater_check(isolated_app, isolated_env),
        }

    baseline = report["baseline"]
    experimental = report["experimental"]
    schannel = report["baseline"]["forced_schannel_qt"]
    baseline_established = all((
        baseline["default_qt"].get("https_passed") is True,
        baseline["windows_test_suite"].get("passed") is True,
        baseline["portable_app_startup"].get("passed") is True,
        baseline["python_urllib_updater"].get("https_passed") is True,
        baseline["python_urllib_updater"].get("openssl_runtime_from_candidate") is True,
        baseline["python_urllib_updater"].get("default_cert_validation") == "CERT_REQUIRED",
    ))
    required = (
        baseline["default_qt"].get("https_passed") is True,
        schannel.get("active_backend_after_request") == "schannel" and schannel.get("https_passed") is True,
        experimental["all_target_files_absent"] is True,
        experimental["qschannel_backend_present"] is True,
        experimental["python_openssl_files_present"] is True,
        experimental["default_qt"].get("active_backend_after_request") == "schannel",
        experimental["default_qt"].get("https_passed") is True,
        baseline["windows_test_suite"].get("passed") is True,
        experimental["windows_test_suite"].get("passed") is True,
        baseline["portable_app_startup"].get("passed") is True,
        experimental["portable_app_startup"].get("passed") is True,
        baseline["python_urllib_updater"].get("https_passed") is True,
        baseline["python_urllib_updater"].get("openssl_runtime_from_candidate") is True,
        experimental["python_urllib_updater"].get("https_passed") is True,
        experimental["python_urllib_updater"].get("openssl_runtime_from_candidate") is True,
        baseline["python_urllib_updater"].get("default_cert_validation") == "CERT_REQUIRED",
        experimental["python_urllib_updater"].get("default_cert_validation") == "CERT_REQUIRED",
    )
    report["required_checks_passed"] = all(required)
    qt_network_tests = (baseline["forced_schannel_qt"], experimental["default_qt"])
    network_inconclusive = any(
        not result.get("https_passed") and result.get("selection_succeeded") is not False and
        "schannel" in result.get("available_backends", []) and
        not result.get("ssl_errors") and not result.get("http_completed")
        for result in qt_network_tests
    )
    updater_inconclusive = any(not item.get("https_passed") for item in (
        baseline["python_urllib_updater"], experimental["python_urllib_updater"]))
    report["recommendation"] = (
        "UNKNOWN" if (not baseline_established or not experimental["all_target_files_absent"] or
                      network_inconclusive or updater_inconclusive)
        else "SCHANNEL VIABLE" if all(required)
        else "KEEP OPENSSL"
    )
    report["limitations"] = [
        "The Schannel package is an isolated CI candidate derived from the verified production stage; production outputs are not modified.",
        "HTTPS uses the public GitHub API and therefore depends on runner network availability.",
        "The test suite and executable startup smoke test do not replace manual testing on end-user Windows configurations.",
        "The result is technical evidence only and does not determine licensing or source correspondence.",
    ]
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


def child_qt(app_root: Path, requested: str) -> dict:
    try:
        internal = app_root / "_internal"
        pyside = internal / "PySide6"
        handles = [os.add_dll_directory(str(internal)), os.add_dll_directory(str(pyside))]
        sys.path.insert(0, str(internal))
        from PySide6 import __version__ as pyside_version
        from PySide6.QtCore import QCoreApplication, QTimer, QUrl, qVersion
        from PySide6.QtNetwork import QNetworkAccessManager, QNetworkRequest, QSslCertificate, QSslSocket

        app = QCoreApplication.instance() or QCoreApplication([])
        plugins = pyside / "plugins"
        QCoreApplication.setLibraryPaths([str(plugins)])
        available = list(QSslSocket.availableBackends())
        selection_ok = True
        if requested == "schannel":
            selection_ok = bool(QSslSocket.setActiveBackend("schannel"))
        active_before = QSslSocket.activeBackend()
        ssl_errors: list[str] = []
        manager = QNetworkAccessManager(app)
        request = QNetworkRequest(QUrl(HTTPS_URL))
        request.setRawHeader(b"User-Agent", b"LogicSpace-TLS-Experiment")
        reply = manager.get(request)
        reply.sslErrors.connect(lambda errors: ssl_errors.extend(error.errorString() for error in errors))
        from PySide6.QtCore import QEventLoop
        loop = QEventLoop()
        timed_out = {"value": False}
        reply.finished.connect(loop.quit)
        def timeout():
            if reply.isRunning():
                timed_out["value"] = True
                reply.abort()
                loop.quit()
        QTimer.singleShot(30000, timeout)
        loop.exec()
        status = reply.attribute(QNetworkRequest.Attribute.HttpStatusCodeAttribute)
        config = reply.sslConfiguration()
        certificate = config.peerCertificate()
        cert_present = isinstance(certificate, QSslCertificate) and not certificate.isNull()
        verify_mode = config.peerVerifyMode()
        verify_mode_name = getattr(verify_mode, "name", str(verify_mode))
        cert_validation_enabled = verify_mode != QSslSocket.PeerVerifyMode.VerifyNone
        tls_passed = (selection_ok and active_before != "" and bool(status) and
                      cert_present and cert_validation_enabled and not ssl_errors and
                      not timed_out["value"])
        result = {"requested_backend": requested, "available_backends": available,
                  "pyside_version": pyside_version, "qt_runtime_version": qVersion(),
                  "selection_succeeded": selection_ok, "active_backend_before_request": active_before,
                  "active_backend_after_request": QSslSocket.activeBackend(),
                  "https_passed": tls_passed, "http_completed": bool(status),
                  "http_status": int(status) if status else None,
                  "qt_network_error": str(reply.error()), "peer_certificate_present": cert_present,
                  "peer_verify_mode": verify_mode_name,
                  "certificate_validation_enabled": cert_validation_enabled,
                  "ssl_errors": ssl_errors,
                  "timed_out": timed_out["value"]}
        reply.deleteLater()
        del handles
        return result
    except Exception as error:
        return {"requested_backend": requested, "https_passed": False,
                "exception": type(error).__name__}


def child_suite(app_root: Path, requested: str) -> dict:
    try:
        internal = app_root / "_internal"
        handles = [os.add_dll_directory(str(internal)),
                   os.add_dll_directory(str(internal / "PySide6"))]
        sys.path.insert(0, str(internal))
        from PySide6.QtCore import QCoreApplication
        from PySide6.QtNetwork import QSslSocket
        QCoreApplication.setLibraryPaths([str(internal / "PySide6" / "plugins")])
        selection_ok = True if requested == "default" else bool(QSslSocket.setActiveBackend("schannel"))
        loader = unittest.defaultTestLoader
        repo = ROOT
        # Match the workflow's `python -m unittest discover -s tests`: tests/
        # is intentionally not a Python package and has no __init__.py.
        suite = loader.discover(str(repo / "tests"))
        stream = io.StringIO()
        result = unittest.TextTestRunner(stream=stream, verbosity=0).run(suite)
        payload = {"passed": result.wasSuccessful() and selection_ok,
                   "requested_backend": requested, "selection_succeeded": selection_ok,
                   "active_backend": QSslSocket.activeBackend(), "tests_run": result.testsRun,
                   "failures": len(result.failures), "errors": len(result.errors),
                   "failure_details": safe_test_diagnostics(result.failures),
                   "error_details": safe_test_diagnostics(result.errors),
                   "skipped": len(result.skipped), "exception": None}
        del handles
        return payload
    except Exception as error:
        message = str(error)
        # Preserve a useful diagnostic without publishing runner usernames or
        # arbitrary absolute paths into the provenance artifact.
        message = re.sub(r"(?i)(?:[a-z]:\\|\\\\)[^\r\n\"']+", "$PATH", message)
        message = re.sub(r"(?<![A-Za-z0-9])/(?:home|Users|runner)/[^\r\n\"']+", "$PATH", message)
        return {"passed": False, "requested_backend": requested,
                "exception": type(error).__name__, "exception_message": message[:500],
                "import_name": getattr(error, "name", None)}


def child_updater_entry(app_root: Path) -> dict:
    return child_updater(app_root)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("portable", nargs="?", type=Path)
    parser.add_argument("--candidate-zip", type=Path)
    parser.add_argument("--candidate-manifest", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--child-qt", nargs=2, metavar=("APP_ROOT", "BACKEND"))
    parser.add_argument("--child-suite", nargs=2, metavar=("APP_ROOT", "BACKEND"))
    parser.add_argument("--child-updater", type=Path)
    args = parser.parse_args()
    if args.child_qt:
        print(json.dumps(child_qt(Path(args.child_qt[0]), args.child_qt[1])))
        return 0
    if args.child_suite:
        print(json.dumps(child_suite(Path(args.child_suite[0]), args.child_suite[1])))
        return 0
    if args.child_updater:
        print(json.dumps(child_updater_entry(args.child_updater)))
        return 0
    if args.portable is None or args.output is None or not args.candidate_zip or not args.candidate_manifest:
        parser.error("production ZIP, candidate ZIP, candidate manifest and --output are required")
    report = experiment(args.portable, args.output, args.candidate_zip, args.candidate_manifest)
    print(json.dumps({"recommendation": report["recommendation"],
                      "required_checks_passed": report["required_checks_passed"],
                      "output": args.output.as_posix()}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
