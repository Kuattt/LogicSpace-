"""Tests for fixed-source MySQL/OpenSSL acquisition evidence."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from windows.mysql_openssl import (
    MYSQL_MSI_NAME,
    MYSQL_PUBLISHER,
    MYSQL_VERSION,
    OPENSSL_DLL_SHA256,
    MYSQL_MSI_URL,
    validate_acquisition_record,
    verify_provenance_sources,
)


class MysqlOpenSslAcquisitionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        (self.root / "payload/Program Files/MySQL/MySQL Server 8.4/bin").mkdir(parents=True)
        (self.root / "bin").mkdir()
        (self.root / MYSQL_MSI_NAME).write_bytes(b"test msi fixture")
        self.dll_bytes = {}
        files = {}
        for index, name in enumerate(OPENSSL_DLL_SHA256):
            payload_rel = f"payload/Program Files/MySQL/MySQL Server 8.4/bin/{name}"
            build_rel = f"bin/{name}"
            data = f"fixture dll {index}".encode()
            self.dll_bytes[name] = data
            for relative in (payload_rel, build_rel):
                (self.root / relative).write_bytes(data)
            files[name] = {
                "sha256": hashlib.sha256(data).hexdigest(),
                "size": len(data),
                "source_relative_path": payload_rel,
                "build_input_relative_path": build_rel,
            }
        self.expected_msi_hash = hashlib.sha256((self.root / MYSQL_MSI_NAME).read_bytes()).hexdigest()
        self.expected_dll_hashes = {name: hashlib.sha256(data).hexdigest()
                                    for name, data in self.dll_bytes.items()}
        self.record = {
            "format": "logicspace-mysql-openssl-acquisition-v1",
            "package": {
                "name": "MySQL Community Server", "version": MYSQL_VERSION,
                "architecture": "x64", "filename": MYSQL_MSI_NAME,
                "source_url": MYSQL_MSI_URL, "sha256": self.expected_msi_hash,
                "size": (self.root / MYSQL_MSI_NAME).stat().st_size,
                "stored_relative_path": MYSQL_MSI_NAME,
            },
            "authenticode": {"status": "Valid", "signer_simple_name": MYSQL_PUBLISHER},
            "extraction": {"method": "msiexec administrative extraction", "exit_code": 0,
                           "files": files},
        }
        self.record_path = self.root / "acquisition.json"

    def tearDown(self):
        self.temp.cleanup()

    def validate(self):
        self.record_path.write_text(json.dumps(self.record), encoding="utf-8")
        return validate_acquisition_record(
            self.root, expected_msi_sha256=self.expected_msi_hash,
            expected_dll_hashes=self.expected_dll_hashes, expected_source_url=MYSQL_MSI_URL)

    def test_valid_fixed_package_record_and_extracted_dll_hashes_pass(self):
        result = self.validate()
        self.assertEqual(result["package"]["version"], MYSQL_VERSION)

    def test_msi_admin_layout_is_recorded_without_assuming_installed_path(self):
        name = next(iter(OPENSSL_DLL_SHA256))
        relative = f"payload/MySQL Server 8.4/bin/{name}"
        source = self.root / relative
        source.parent.mkdir(parents=True, exist_ok=True)
        source.write_bytes(self.dll_bytes[name])
        self.record["extraction"]["files"][name]["source_relative_path"] = relative
        result = self.validate()
        self.assertEqual(result["extraction"]["files"][name]["source_relative_path"], relative)

    def test_source_path_outside_extracted_payload_fails(self):
        name = next(iter(OPENSSL_DLL_SHA256))
        self.record["extraction"]["files"][name]["source_relative_path"] = f"bin/{name}"
        with self.assertRaisesRegex(ValueError, "outside the pinned MSI payload"):
            self.validate()

    def test_msi_digest_mismatch_fails(self):
        self.record["package"]["sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "package field 'sha256'"):
            self.validate()

    def test_invalid_authenticode_or_publisher_fails(self):
        self.record["authenticode"]["status"] = "NotSigned"
        with self.assertRaisesRegex(ValueError, "Authenticode"):
            self.validate()
        self.record["authenticode"] = {"status": "Valid", "signer_simple_name": "Unexpected"}
        with self.assertRaisesRegex(ValueError, "Authenticode"):
            self.validate()

    def test_failed_extraction_fails(self):
        self.record["extraction"]["exit_code"] = 1603
        with self.assertRaisesRegex(ValueError, "administrative extraction"):
            self.validate()

    def test_extracted_or_build_input_dll_hash_mismatch_fails(self):
        name = next(iter(OPENSSL_DLL_SHA256))
        (self.root / "bin" / name).write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "Pinned MySQL build input"):
            self.validate()

    def test_missing_dll_in_record_fails(self):
        self.record["extraction"]["files"].pop(next(iter(OPENSSL_DLL_SHA256)))
        with self.assertRaisesRegex(ValueError, "no expected hash"):
            self.validate()

    def test_pyside_or_runner_path_cannot_be_misreported_as_pinned_input(self):
        entries = []
        for name, sha in OPENSSL_DLL_SHA256.items():
            entries.append({
                "stage_path": f"_internal/{name}", "sha256": sha, "source_sha256": sha,
                "original_source_path": f"$PYTHON/Lib/site-packages/PySide6/{name}",
            })
        with self.assertRaisesRegex(ValueError, "did not use the pinned MySQL DLL input"):
            verify_provenance_sources({"dlls": entries})

    def test_pinned_mysql_build_path_and_hashes_pass_provenance_check(self):
        entries = []
        for name, sha in OPENSSL_DLL_SHA256.items():
            entries.append({
                "stage_path": f"_internal/{name}", "sha256": sha, "source_sha256": sha,
                "original_source_path": f"$BUILD/build/windows/dependencies/mysql-openssl/bin/{name}",
            })
        verify_provenance_sources({"dlls": entries})


if __name__ == "__main__":
    unittest.main()
