"""Isolated Schannel candidate staging and package integrity tests."""
from pathlib import Path
import struct
import tempfile
import unittest
import zipfile

from windows.build import stage_release_documents
from windows.schannel_candidate import (
    EXCLUDED, PYTHON_OPENSSL, SCHANNEL, inventory, prepare_candidate_stage,
    verify_candidate_artifacts, verify_candidate_directory, verify_candidate_zip,
    verify_production_zip,
)


class SchannelCandidateTests(unittest.TestCase):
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

    def test_candidate_removes_only_qt_openssl_and_keeps_python_runtime(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "production"
            candidate = root / "candidate"
            source.mkdir()
            self.make_stage(source)
            original = inventory(source)

            manifest = prepare_candidate_stage(source, candidate)

            self.assertEqual(inventory(source), original)
            self.assertEqual(set(manifest["removed_files"][i]["path"] for i in range(3)), set(EXCLUDED))
            self.assertEqual(set(inventory(candidate)), set(original) - set(EXCLUDED))
            self.assertIn(SCHANNEL, inventory(candidate))
            for name in PYTHON_OPENSSL:
                self.assertIn(name, inventory(candidate))
            for name in EXCLUDED:
                self.assertNotIn(name, inventory(candidate))

    def test_candidate_zip_and_installed_payload_match_manifest(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            candidate = root / "candidate"
            candidate.mkdir()
            self.make_stage(candidate)
            manifest = prepare_candidate_stage(candidate, root / "prepared")
            prepared = root / "prepared"
            zip_path = root / "candidate.zip"
            with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as archive:
                for path in prepared.rglob("*"):
                    if path.is_file():
                        archive.write(path, "LogicSpace/" + path.relative_to(prepared).as_posix())

            verify_candidate_zip(zip_path, manifest)
            verify_candidate_directory(prepared, manifest)

            with zipfile.ZipFile(zip_path, "a") as archive:
                archive.writestr("LogicSpace/_internal/libssl-3-x64.dll", b"unexpected")
            with self.assertRaisesRegex(ValueError, "members differ|excluded Qt OpenSSL"):
                verify_candidate_zip(zip_path, manifest)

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

    def test_candidate_artifact_hashes_and_sums_are_bound_to_manifest(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            portable = root / "LogicSpace-Windows-x64-schannel.zip"
            installer = root / "LogicSpace-Setup-schannel.exe"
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
            verify_candidate_artifacts(root, manifest)

            installer.write_bytes(b"tampered")
            with self.assertRaisesRegex(ValueError, "artifact hash mismatch"):
                verify_candidate_artifacts(root, manifest)


if __name__ == "__main__":
    unittest.main()
