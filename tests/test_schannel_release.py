"""Isolated Schannel release staging and package integrity tests."""
from pathlib import Path
import struct
import sys
import tempfile
import unittest
import zipfile
from unittest import mock

from windows.build import stage_release_documents
from windows.schannel_release import (
    EXCLUDED, PYTHON_OPENSSL, SCHANNEL, inventory, prepare_release_stage,
    verify_release_artifacts, verify_release_directory, verify_release_zip,
    verify_production_zip,
)


class SchannelReleaseTests(unittest.TestCase):
    def make_stage(self, stage: Path) -> None:
        internal = stage / "_internal"
        for relative, content in {
            "resources/logicspace.png": b"icon",
            "examples/half_adder.json": b"{}",
            "README.md": b"readme",
            "PySide6/Qt/plugins/platforms/qwindows.dll": b"windows plugin",
            "PySide6/plugins/tls/qschannelbackend.dll": b"schannel",
            "PySide6/plugins/tls/qopensslbackend.dll": b"openssl backend",
            "libcrypto-3-x64.dll": b"qt crypto",
            "libssl-3-x64.dll": b"qt ssl",
            "libcrypto-3.dll": b"python crypto",
            "libssl-3.dll": b"python ssl",
        }.items():
            path = internal / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
        image = bytearray(256)
        image[:2] = b"MZ"
        struct.pack_into("<I", image, 0x3C, 128)
        image[128:132] = b"PE\0\0"
        struct.pack_into("<H", image, 132, 0x8664)
        (stage / "LogicSpace.exe").write_bytes(image)
        stage_release_documents(stage)

    def test_release_removes_only_qt_openssl_and_keeps_python_runtime(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "production"
            release = root / "release"
            source.mkdir()
            self.make_stage(source)
            original = inventory(source)

            manifest = prepare_release_stage(source, release)

            self.assertEqual(inventory(source), original)
            self.assertEqual(set(manifest["removed_files"][i]["path"] for i in range(3)), set(EXCLUDED))
            self.assertEqual(set(inventory(release)), set(original) - set(EXCLUDED))
            self.assertIn(SCHANNEL, inventory(release))
            for name in PYTHON_OPENSSL:
                self.assertIn(name, inventory(release))
            for name in EXCLUDED:
                self.assertNotIn(name, inventory(release))

    def test_release_zip_and_installed_payload_match_manifest(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            release = root / "release"
            release.mkdir()
            self.make_stage(release)
            manifest = prepare_release_stage(release, root / "prepared")
            prepared = root / "prepared"
            zip_path = root / "release.zip"
            with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as archive:
                for path in prepared.rglob("*"):
                    if path.is_file():
                        archive.write(path, "LogicSpace/" + path.relative_to(prepared).as_posix())

            verify_release_zip(zip_path, manifest)
            verify_release_directory(prepared, manifest)

            with zipfile.ZipFile(zip_path, "a") as archive:
                archive.writestr("LogicSpace/_internal/libssl-3-x64.dll", b"unexpected")
            with self.assertRaisesRegex(ValueError, "members differ|excluded Qt OpenSSL"):
                verify_release_zip(zip_path, manifest)

    def test_production_zip_is_checked_against_recorded_stage_inventory(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            stage = root / "stage"
            stage.mkdir()
            self.make_stage(stage)
            expected = inventory(stage)
            zip_path = root / "production.zip"
            with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as archive:
                for path in stage.rglob("*"):
                    if path.is_file():
                        archive.write(path, "LogicSpace/" + path.relative_to(stage).as_posix())
            verify_production_zip(zip_path, expected)
            with zipfile.ZipFile(zip_path, "a") as archive:
                archive.writestr("LogicSpace/extra.dll", b"extra")
            with self.assertRaisesRegex(ValueError, "members differ"):
                verify_production_zip(zip_path, expected)

    def test_release_artifact_hashes_and_sums_are_bound_to_manifest(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            portable = root / "LogicSpace-Windows-x64.zip"
            installer = root / "LogicSpace-Setup.exe"
            portable.write_bytes(b"portable")
            installer.write_bytes(b"MZinstaller")
            import hashlib
            artifacts = {}
            for path in (portable, installer):
                body = path.read_bytes()
                artifacts[path.name] = {"sha256": hashlib.sha256(body).hexdigest(), "size": len(body)}
            manifest = {"artifacts": artifacts}
            (root / "SHA256SUMS.txt").write_text(
                "".join(f"{item['sha256']}  {name}\n" for name, item in artifacts.items()),
                encoding="ascii")
            verify_release_artifacts(root, manifest)

            installer.write_bytes(b"tampered")
            with self.assertRaisesRegex(ValueError, "artifact hash mismatch"):
                verify_release_artifacts(root, manifest)

    def test_build_release_emits_one_standard_schannel_package(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            stage = root / "pyinstaller-stage"
            stage.mkdir()
            self.make_stage(stage)
            source_files = inventory(stage)
            provenance = root / "provenance"
            provenance.mkdir()
            (provenance / "staging-manifest.json").write_text(
                __import__("json").dumps({"files": [
                    {"path": name, **meta} for name, meta in source_files.items()
                ]}), encoding="utf-8")
            (provenance / "pyinstaller-toc-inventory.json").write_text("{}", encoding="utf-8")
            build = root / "build"
            build.mkdir()
            (build / "logicspace.ico").write_bytes(b"icon")
            compiler = root / "makensis.exe"
            compiler.write_bytes(b"compiler fixture")
            output = root / "dist" / "windows"

            def compile_installer(command, **_kwargs):
                script = Path(command[1]).read_text(encoding="utf-8")
                self.assertNotIn("@INSTALL_FILES@", script)
                import re
                output_path = re.search(r'^OutFile "([^"]+)"$', script, re.MULTILINE).group(1)
                Path(output_path).write_bytes(b"MZ" + b"x" * 2048)
                return mock.Mock(returncode=0)

            with mock.patch("windows.schannel_release.BUILD", build), \
                    mock.patch("windows.schannel_release.subprocess.run", side_effect=compile_installer):
                from windows.schannel_release import build_release
                manifest = build_release(output, stage, provenance, compiler)

            self.assertEqual(set(manifest["artifacts"]), {
                "LogicSpace-Windows-x64.zip", "LogicSpace-Setup.exe"
            })
            self.assertEqual({p.name for p in output.glob("*.zip")}, {"LogicSpace-Windows-x64.zip"})
            self.assertFalse((output / "LogicSpace-Windows-x64-schannel.zip").exists())
            self.assertFalse((output / "LogicSpace-Setup-schannel.exe").exists())
            self.assertEqual(manifest["format"], "logicspace-windows-release-v1")
            self.assertEqual(len(manifest["removed_files"]), 3)

    def test_tls_validation_cli_fails_when_required_checks_fail(self):
        from windows import tls_backend_experiment

        with mock.patch.object(sys, "argv", [
                "tls_backend_experiment.py", "release.zip", "--manifest", "manifest.json",
                "--output", "report.json"]), \
                mock.patch.object(tls_backend_experiment, "experiment", return_value={
                    "recommendation": "REJECT", "required_checks_passed": False,
                }), \
                mock.patch("builtins.print"):
            self.assertEqual(tls_backend_experiment.main(), 1)


if __name__ == "__main__":
    unittest.main()
