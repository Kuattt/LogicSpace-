"""Regression tests for Windows build provenance evidence generation."""
import base64
import hashlib
import json
import os
from pathlib import Path
import pickle
import pprint
import tempfile
import unittest
import zipfile
from unittest.mock import Mock, patch

from windows.provenance import (
    UNKNOWN,
    _lookup_diagnostics,
    collect,
    finalize_evidence,
    sha256_file,
    verify_installed,
)


class WindowsProvenanceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.stage = self.root / "stage"
        self.stage.mkdir()
        self.evidence = self.root / "evidence"

    def tearDown(self):
        self.temp.cleanup()

    def write_toc(self, filename, entries):
        path = self.root / filename
        path.write_text(pprint.pformat(entries, width=100, sort_dicts=True) + "\n", encoding="utf-8")
        return path

    def build(self, entries, collect_entries=None, portable=True):
        for relative, content in entries.items():
            path = self.stage / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
        analysis = self.write_toc("Analysis-00.toc", [])
        collect_toc = self.write_toc("COLLECT-00.toc", collect_entries or [])
        archive = self.root / "portable.zip"
        if portable:
            with zipfile.ZipFile(archive, "w") as output:
                for path in self.stage.rglob("*"):
                    if path.is_file():
                        output.write(path, "LogicSpace/" + path.relative_to(self.stage).as_posix())
        manifest = collect(self.stage, self.evidence, analysis, collect_toc,
                           portable_zip=archive if portable else None)
        return manifest

    def test_missing_dll_origin_is_explicitly_unknown(self):
        manifest = self.build({"_internal/libcrypto-3-x64.dll": b"opaque dll bytes"})
        item = manifest["dlls"][0]
        self.assertEqual(item["original_source_path"], UNKNOWN)
        self.assertEqual(item["package"]["name"], UNKNOWN)
        self.assertEqual(item["origin_status"], UNKNOWN)
        self.assertEqual(item["sha256"], hashlib.sha256(b"opaque dll bytes").hexdigest())
        self.assertEqual(item["pe"]["architecture"], UNKNOWN)

    def test_duplicate_dll_names_in_different_directories_are_separate(self):
        manifest = self.build({"_internal/one/example.dll": b"one",
                               "_internal/two/example.dll": b"two"})
        self.assertEqual({item["stage_path"] for item in manifest["dlls"]},
                         {"_internal/one/example.dll", "_internal/two/example.dll"})
        self.assertEqual({item["sha256"] for item in manifest["dlls"]},
                         {hashlib.sha256(b"one").hexdigest(), hashlib.sha256(b"two").hexdigest()})

    def test_toc_source_and_stage_hash_mismatch_fails(self):
        source = self.root / "original.dll"
        source.write_bytes(b"original bytes")
        with self.assertRaisesRegex(ValueError, "source hash differs"):
            self.build({"_internal/example.dll": b"changed bytes"},
                       [("_internal/example.dll", str(source), "BINARY")], portable=False)

    def test_conflicting_sources_for_same_destination_fail(self):
        source_a = self.root / "a.dll"
        source_b = self.root / "b.dll"
        source_a.write_bytes(b"same")
        source_b.write_bytes(b"same")
        with self.assertRaisesRegex(ValueError, "Conflicting PyInstaller TOC sources"):
            self.build({"_internal/example.dll": b"same"},
                       [("_internal/example.dll", str(source_a), "BINARY"),
                        ("_internal/example.dll", str(source_b), "BINARY")], portable=False)

    def test_portable_archive_hash_mismatch_fails(self):
        self.build({"_internal/example.dll": b"expected"})
        archive = self.root / "portable.zip"
        with zipfile.ZipFile(archive, "w") as output:
            output.writestr("LogicSpace/_internal/example.dll", b"tampered")
        with self.assertRaisesRegex(ValueError, "Portable ZIP differs from staging inventory"):
            collect(self.stage, self.evidence, self.root / "Analysis-00.toc",
                    self.root / "COLLECT-00.toc", portable_zip=archive)

    def test_portable_archive_must_include_every_staged_file(self):
        self.build({"_internal/example.dll": b"dll", "README.md": b"readme"}, portable=False)
        archive = self.root / "partial.zip"
        with zipfile.ZipFile(archive, "w") as output:
            output.writestr("LogicSpace/_internal/example.dll", b"dll")
        with self.assertRaisesRegex(ValueError, "Portable ZIP differs from staging inventory"):
            collect(self.stage, self.evidence, self.root / "Analysis-00.toc",
                    self.root / "COLLECT-00.toc", portable_zip=archive)

    def test_portable_archive_rejects_untracked_extra_members(self):
        self.build({"_internal/example.dll": b"dll"}, portable=False)
        archive = self.root / "extra.zip"
        with zipfile.ZipFile(archive, "w") as output:
            output.writestr("LogicSpace/_internal/example.dll", b"dll")
            output.writestr("outside.txt", b"extra")
        with self.assertRaisesRegex(ValueError, "unexpected or unsafe members"):
            collect(self.stage, self.evidence, self.root / "Analysis-00.toc",
                    self.root / "COLLECT-00.toc", portable_zip=archive)

    def test_malformed_toc_is_rejected(self):
        self.stage.joinpath("bad.dll").write_bytes(b"x")
        analysis = self.write_toc("bad-analysis.toc", {})
        collect_toc = self.write_toc("valid-collect.toc", [])
        with self.assertRaisesRegex(ValueError, "PyInstaller TOC parsing failed"):
            collect(self.stage, self.evidence, analysis, collect_toc, portable_zip=None)
        evidence = json.loads((self.evidence / "pyinstaller-toc-inventory.json").read_text())
        self.assertEqual(evidence["parse_status"], "FAILED")
        self.assertEqual(evidence["files"][0]["parse_status"], "FAILED")
        self.assertEqual(evidence["files"][0]["preservation_status"], "PRESERVED")

    def test_malformed_dll_toc_record_is_rejected(self):
        self.stage.joinpath("bad.dll").write_bytes(b"x")
        analysis = self.write_toc("analysis.toc", [])
        collect_toc = self.write_toc("collect.toc", [("bad.dll", None, "BINARY")])
        with self.assertRaisesRegex(ValueError, "PyInstaller TOC parsing failed"):
            collect(self.stage, self.evidence, analysis, collect_toc, portable_zip=None)

    def test_malformed_pip_report_is_rejected(self):
        self.stage.joinpath("bad.dll").write_bytes(b"x")
        analysis = self.write_toc("analysis.toc", [])
        collect_toc = self.write_toc("collect.toc", [])
        report = self.root / "pip-report.json"
        report.write_text("{broken", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "pip installation report is malformed"):
            collect(self.stage, self.evidence, analysis, collect_toc,
                    pip_report=report, portable_zip=None)

    def test_incomplete_pip_report_metadata_does_not_invent_origin(self):
        self.stage.joinpath("bad.dll").write_bytes(b"x")
        analysis = self.write_toc("analysis.toc", [])
        collect_toc = self.write_toc("collect.toc", [])
        report = self.root / "pip-report.json"
        report.write_text(json.dumps({"install": [{"metadata": {}, "download_info": {}}]}), encoding="utf-8")
        manifest = collect(self.stage, self.evidence, analysis, collect_toc,
                           pip_report=report, portable_zip=None)
        self.assertEqual(manifest["dlls"][0]["package"]["name"], UNKNOWN)
        saved_report = json.loads((self.evidence / "pip-install-report.json").read_text())
        self.assertEqual(saved_report["installations"][0]["name"], UNKNOWN)

    def test_exact_record_path_and_hash_identify_package_and_sanitized_source(self):
        source = self.root / "package.dll"
        source.write_bytes(b"package binary")
        source_hash = hashlib.sha256(source.read_bytes()).digest()
        record_hash = "sha256=" + base64.urlsafe_b64encode(source_hash).decode().rstrip("=")
        relative = "_internal/package.dll"
        stage_file = self.stage / relative
        stage_file.parent.mkdir(parents=True)
        stage_file.write_bytes(source.read_bytes())
        analysis = self.write_toc("Analysis-00.toc", ([(relative, str(source), "BINARY")],))
        collect_toc = self.write_toc("COLLECT-00.toc", [(relative, str(source), "BINARY")])
        report = self.root / "pip-report.json"
        report.write_text(json.dumps({"install": [{
            "metadata": {"name": "Example-Package", "version": "1.2.3"},
            "download_info": {"url": "https://user:secret@packages.example/path?token=hidden",
                              "archive_info": {"hashes": {"sha256": "a" * 64}}},
        }]}), encoding="utf-8")
        distribution = {"name": "Example-Package", "version": "1.2.3", "license": "MIT",
                        "files": {str(source.resolve()).casefold(): {"record_hash": record_hash}}}
        with patch("windows.provenance._installed_distributions", return_value=[distribution]):
            manifest = collect(self.stage, self.evidence, analysis, collect_toc,
                               pip_report=report, portable_zip=None)
        package = manifest["dlls"][0]["package"]
        self.assertEqual(package["name"], "Example-Package")
        self.assertEqual(package["version"], "1.2.3")
        self.assertEqual(package["license"], "MIT")
        self.assertEqual(package["reported_archive_sha256"], "a" * 64)
        self.assertEqual(package["verified_wheel_sha256"], UNKNOWN)
        self.assertEqual(package["package_source"], "https://packages.example")
        self.assertEqual(manifest["dlls"][0]["origin_status"], "SOURCE_PATH_AND_HASH_MATCHED")
        self.assertEqual(manifest["dlls"][0]["source_sha256"], hashlib.sha256(source.read_bytes()).hexdigest())

    def test_invalid_reported_archive_hash_is_not_recorded(self):
        report = self.root / "pip-report.json"
        report.write_text(json.dumps({"install": [{
            "metadata": {"name": "Example", "version": "1.0"},
            "download_info": {"archive_info": {"hashes": {"sha256": "a" * 63}}},
        }]}), encoding="utf-8")
        from windows.provenance import _load_pip_report
        parsed = _load_pip_report(report)
        self.assertEqual(parsed["installations"][0]["reported_archive_sha256"], UNKNOWN)

    def test_pip_report_hash_never_becomes_verified_wheel_hash_without_wheel_bytes(self):
        source = self.root / "package.dll"
        source.write_bytes(b"package binary")
        record_hash = "sha256=" + base64.urlsafe_b64encode(
            hashlib.sha256(source.read_bytes()).digest()).decode().rstrip("=")
        staged = self.stage / "package.dll"
        staged.write_bytes(source.read_bytes())
        analysis = self.write_toc("Analysis-00.toc", [])
        collect_toc = self.write_toc("COLLECT-00.toc", [("package.dll", str(source), "BINARY")])
        report = self.root / "pip-report.json"
        report.write_text(json.dumps({"install": [{
            "metadata": {"name": "Example-Package", "version": "1.2.3"},
            "download_info": {"archive_info": {"hashes": {"sha256": "b" * 64}}},
        }]}), encoding="utf-8")
        distribution = {"name": "Example-Package", "version": "1.2.3", "license": "MIT",
                        "files": {str(source.resolve()).casefold(): {"record_hash": record_hash}}}
        with patch("windows.provenance._installed_distributions", return_value=[distribution]):
            manifest = collect(self.stage, self.evidence, analysis, collect_toc,
                               pip_report=report)
        package = manifest["dlls"][0]["package"]
        self.assertEqual(package["reported_archive_sha256"], "b" * 64)
        self.assertEqual(package["verified_wheel_sha256"], UNKNOWN)

    def test_all_nested_pyinstaller_tocs_are_preserved_hashed_and_sanitized(self):
        build_root = self.root / "checkout"
        work = build_root / "build" / "windows" / "work" / "LogicSpace"
        (work / "nested").mkdir(parents=True)
        py = build_root / "venv" / "Lib" / "site-packages" / "PySide6"
        src_one = py / "Qt6Core.dll"
        src_two = py / "plugins" / "Qt6Core.dll"
        src_tls = py / "plugins" / "tls odd %# folder Ω" / "qopensslbackend.dll"
        for path, body in ((src_one, b"core-one"), (src_two, b"core-two"),
                           (src_tls, b"tls")):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(body)
        staged = {
            "_internal/PySide6/Qt6Core.dll": b"core-one",
            "_internal/PySide6/plugins/Qt6Core.dll": b"core-two",
            "_internal/PySide6/plugins/tls odd %# folder Ω/qopensslbackend.dll": b"tls",
        }
        for relative, body in staged.items():
            target = self.stage / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(body)
        analysis_toc = (
            [str(build_root / "main.py")], [], [], [], {}, [], [], False, {}, 0, [], [],
            "3.12.10", [], [],
            [("PySide6/Qt6Core.dll", str(src_one), "BINARY"),
             ("PySide6/plugins/Qt6Core.dll", str(src_two), "BINARY")],
            [], [], [], [],
        )
        pyz_toc = ("LogicSpace.pyz", [("module", str(build_root / "module.py"), "PYMODULE")])
        exe_toc = (
            "LogicSpace.exe", False, False, False, None, None, False, False, None, True,
            False, None, None, None, "LogicSpace.pkg",
            [("PySide6/Qt6Core.dll", str(src_one), "BINARY")], [], False, False, None,
            [("LogicSpace.exe", str(build_root / "LogicSpace.exe"), "EXECUTABLE")],
            "python312.dll",
        )
        collect_toc = ([
            ("LogicSpace.exe", str(build_root / "LogicSpace.exe"), "EXECUTABLE"),
            ("_internal/PySide6/Qt6Core.dll", str(src_one), "BINARY"),
            ("_internal/PySide6/plugins/Qt6Core.dll", str(src_two), "BINARY"),
            ("_internal/PySide6/plugins/tls odd %# folder Ω/qopensslbackend.dll",
             str(src_tls), "BINARY"),
        ],)
        for relative, content in (
            ("Analysis-00.toc", analysis_toc),
            ("nested/PYZ-00.toc", pyz_toc),
            ("nested/EXE-00.toc", exe_toc),
            ("nested/COLLECT-00.toc", collect_toc),
        ):
            target = work / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(pprint.pformat(content, width=100, sort_dicts=True) + "\n", encoding="utf-8")
        original = {path.relative_to(work).as_posix(): sha256_file(path)
                    for path in work.rglob("*.toc")}
        manifest = collect(self.stage, self.evidence, toc_root=work, build_root=build_root)
        toc_files = manifest["pyinstaller_toc"]["files"]
        self.assertEqual({entry["relative_path"] for entry in toc_files}, set(original))
        self.assertEqual({entry["relative_path"]: entry["original_sha256"] for entry in toc_files}, original)
        self.assertTrue(all(entry["stored_sha256"] == sha256_file(self.evidence / entry["stored_path"])
                            for entry in toc_files))
        self.assertTrue(all(entry["preservation_status"] == "PRESERVED" for entry in toc_files))
        self.assertTrue(all(entry["parse_status"] == "PARSED" for entry in toc_files))
        self.assertTrue(all((self.evidence / entry["raw_path"]).read_bytes()
                            == (work / entry["relative_path"]).read_bytes() for entry in toc_files))
        self.assertEqual(manifest["toc_availability"]["collect_dll_records"], 3)
        self.assertEqual(manifest["toc_availability"]["Analysis"], "PARSED")
        self.assertEqual(manifest["toc_availability"]["PYZ"], "PARSED")
        self.assertEqual(manifest["toc_availability"]["EXE"], "PARSED")
        self.assertEqual(manifest["toc_availability"]["COLLECT"], "PARSED")
        dll_origins = {item["stage_path"]: item["original_source_path"] for item in manifest["dlls"]}
        self.assertEqual(dll_origins["_internal/PySide6/Qt6Core.dll"], "$BUILD/venv/Lib/site-packages/PySide6/Qt6Core.dll")
        self.assertEqual(dll_origins["_internal/PySide6/plugins/Qt6Core.dll"], "$BUILD/venv/Lib/site-packages/PySide6/plugins/Qt6Core.dll")
        self.assertNotEqual(dll_origins["_internal/PySide6/Qt6Core.dll"],
                            dll_origins["_internal/PySide6/plugins/Qt6Core.dll"])
        for entry in toc_files:
            stored = (self.evidence / entry["stored_path"]).read_bytes()
            self.assertNotIn(str(self.root).encode(), stored)
        for path in self.evidence.rglob("*"):
            if path.is_file() and path.suffix == ".json":
                self.assertNotIn(str(self.root), path.read_text(encoding="utf-8", errors="ignore"))

    def assert_bad_toc_is_preserved_and_diagnosed(self, payload, expected_class):
        self.stage.joinpath("bad.dll").write_bytes(b"opaque")
        toc_root = self.root / "work" / "LogicSpace"
        toc_root.mkdir(parents=True)
        source = toc_root / "Analysis-00.toc"
        source.write_bytes(payload)
        original_hash = hashlib.sha256(payload).hexdigest()
        with self.assertRaisesRegex(ValueError, "PyInstaller TOC parsing failed"):
            collect(self.stage, self.evidence, toc_root=toc_root, build_root=self.root)
        inventory = json.loads((self.evidence / "pyinstaller-toc-inventory.json").read_text())
        entry = inventory["files"][0]
        self.assertEqual(entry["preservation_status"], "PRESERVED")
        self.assertEqual(entry["parse_status"], "FAILED")
        self.assertEqual(entry["original_sha256"], original_hash)
        self.assertEqual((self.evidence / entry["raw_path"]).read_bytes(), payload)
        diagnostic = inventory["parse_errors"][0]
        self.assertEqual(diagnostic["filename"], "Analysis-00.toc")
        self.assertEqual(diagnostic["exception_class"], expected_class)
        if expected_class == "SyntaxError":
            self.assertIsNotNone(diagnostic["line"])
            self.assertIsNotNone(diagnostic["column"])
        self.assertNotIn(str(self.root), json.dumps(diagnostic))
        self.assertEqual(inventory["parse_status"], "FAILED")

    def test_invalid_utf8_is_rejected_and_original_bytes_are_preserved(self):
        self.assert_bad_toc_is_preserved_and_diagnosed(b"(\xff,)", "UnicodeDecodeError")

    def test_malformed_python_literal_is_rejected_and_original_bytes_are_preserved(self):
        self.assert_bad_toc_is_preserved_and_diagnosed(b"(['unfinished'],\n", "SyntaxError")

    def test_binary_pickle_is_not_deserialized_and_is_preserved(self):
        payload = pickle.dumps(("not a PyInstaller text TOC",), protocol=4)
        self.assert_bad_toc_is_preserved_and_diagnosed(payload, "UnicodeDecodeError")

    def test_nonliteral_expression_is_rejected_without_execution(self):
        marker = self.root / "should-not-exist.txt"
        expression = f"__import__('pathlib').Path({str(marker)!r}).write_text('executed')"
        self.assert_bad_toc_is_preserved_and_diagnosed(expression.encode("utf-8"), "ValueError")
        self.assertFalse(marker.exists())

    def test_unicode_nonliteral_diagnostic_has_location_without_absolute_path(self):
        payload = "__import__('pathlib').Path('/home/private/π').write_text('x')".encode("utf-8")
        self.stage.joinpath("bad.dll").write_bytes(b"opaque")
        toc_root = self.root / "work" / "LogicSpace"
        toc_root.mkdir(parents=True)
        (toc_root / "Analysis-00.toc").write_bytes(payload)
        with self.assertRaisesRegex(ValueError, "PyInstaller TOC parsing failed"):
            collect(self.stage, self.evidence, toc_root=toc_root, build_root=self.root)
        diagnostic = json.loads((self.evidence / "pyinstaller-toc-inventory.json").read_text())["parse_errors"][0]
        self.assertEqual(diagnostic["line"], 1)
        self.assertIsNotNone(diagnostic["column"])
        self.assertNotIn(str(self.root), json.dumps(diagnostic))
        self.assertNotIn("/home/private/π", json.dumps(diagnostic))

    def test_missing_tocs_are_explicit_and_do_not_block_existing_stage_collection(self):
        (self.stage / "lib.dll").write_bytes(b"dll")
        manifest = collect(self.stage, self.evidence, toc_root=self.root / "missing-work")
        self.assertEqual(manifest["pyinstaller_toc"]["status"], "MISSING")
        self.assertEqual(manifest["toc_availability"]["Analysis"], UNKNOWN)
        self.assertEqual(manifest["dlls"][0]["original_source_path"], UNKNOWN)

    def test_path_diagnostics_do_not_emit_directory_names(self):
        private_dir = self.root / "AlicePrivateName" / "bin"
        private_dir.mkdir(parents=True)
        (private_dir / "private.dll").write_bytes(b"dll")
        with patch.dict(os.environ, {"PATH": str(private_dir)}):
            diagnostics = _lookup_diagnostics(["private.dll"])
        encoded = json.dumps(diagnostics)
        self.assertNotIn("AlicePrivateName", encoded)
        self.assertEqual(len(diagnostics["matching_candidates"]), 1)

    def test_installed_dlls_must_match_staging_manifest(self):
        manifest = self.build({"example.dll": b"same"}, portable=False)
        installed = self.root / "installed"
        installed.mkdir()
        (installed / "example.dll").write_bytes(b"same")
        result = verify_installed(self.stage, installed, self.evidence,
                                  self.evidence / "installed.json")
        self.assertEqual(result["status"], "PASS")
        self.assertEqual(result["installer_hash_status"], "NOT_REQUESTED")
        self.assertEqual(result["installer_executable_sha256"], UNKNOWN)
        (installed / "example.dll").write_bytes(b"altered")
        with self.assertRaisesRegex(ValueError, "hash_mismatch"):
            verify_installed(self.stage, installed, self.evidence,
                             self.evidence / "installed.json")

    def test_installer_artifact_hash_is_recorded_and_verified(self):
        self.stage.joinpath("example.dll").write_bytes(b"dll")
        analysis = self.write_toc("Analysis-00.toc", [])
        collect_toc = self.write_toc("COLLECT-00.toc", [])
        installer = self.root / "LogicSpace-Setup.exe"
        installer.write_bytes(b"installer")
        collect(self.stage, self.evidence, analysis, collect_toc,
                portable_zip=None, installer_exe=installer)
        installed = self.root / "installed"
        installed.mkdir()
        (installed / "example.dll").write_bytes(b"dll")
        verify_installed(self.stage, installed, self.evidence,
                         self.evidence / "verified.json", installer)
        installer.write_bytes(b"changed installer")
        with self.assertRaisesRegex(ValueError, "Installer executable differs"):
            verify_installed(self.stage, installed, self.evidence,
                             self.evidence / "verified.json", installer)

    def test_installer_verification_fails_closed_for_missing_or_invalid_hash(self):
        self.stage.joinpath("example.dll").write_bytes(b"dll")
        analysis = self.write_toc("Analysis-00.toc", [])
        collect_toc = self.write_toc("COLLECT-00.toc", [])
        installer = self.root / "LogicSpace-Setup.exe"
        installer.write_bytes(b"installer")
        collect(self.stage, self.evidence, analysis, collect_toc, installer_exe=installer)
        installed = self.root / "installed"
        installed.mkdir()
        (installed / "example.dll").write_bytes(b"dll")
        manifest_path = self.evidence / "dll-provenance.json"
        original = json.loads(manifest_path.read_text(encoding="utf-8"))
        invalid_values = [
            ("missing-entry", None),
            ("null-entry", None),
            ("null-hash", {"sha256": None}),
            ("missing-hash", {}),
            ("malformed", {"sha256": "not-a-digest"}),
            ("unknown", UNKNOWN),
            ("mismatched", {"sha256": "0" * 64}),
        ]
        for label, value in invalid_values:
            with self.subTest(label=label):
                modified = json.loads(json.dumps(original))
                if label == "missing-entry":
                    modified["artifacts"].pop("installer")
                else:
                    modified["artifacts"]["installer"] = value
                manifest_path.write_text(json.dumps(modified), encoding="utf-8")
                with self.assertRaises(ValueError):
                    verify_installed(self.stage, installed, self.evidence,
                                     self.evidence / "result.json", installer)

    def test_standalone_package_accepts_existing_stage_without_tocs(self):
        from windows import build as windows_build

        root = self.root / "checkout"
        stage = root / "staged-app"
        output = root / "dist" / "windows"
        build = root / "build" / "windows"
        build.mkdir(parents=True)
        (stage / "resources").mkdir(parents=True)
        (stage / "LogicSpace.exe").write_bytes(b"MZ" + b"x" * 100)
        (root / "windows").mkdir(parents=True)
        (root / "windows" / "LogicSpace.nsi.in").write_text("Name @VERSION@\nOutFile @OUTPUT@\n",
                                                               encoding="utf-8")
        with (patch.dict(os.environ, {}, clear=False),
              patch.object(windows_build, "ROOT", root),
              patch.object(windows_build, "STAGE", stage),
              patch.object(windows_build, "OUTPUT", output),
              patch.object(windows_build, "BUILD", build),
              patch.object(windows_build, "find_makensis", return_value=Path("makensis")),
              patch.object(windows_build, "make_icon"),
              patch.object(windows_build, "verify_stage"),
              patch.object(windows_build, "verify_release_document_zip"),
              patch.object(windows_build, "verify_zip_markdown")):
            def run(command, **kwargs):
                if command[1:] == ["-VERSION"]:
                    return Mock(returncode=1, stdout="", stderr="")
                target = output / "LogicSpace-Setup.exe"
                target.write_bytes(b"MZ" + b"x" * 2048)
                return Mock(returncode=0, stdout="", stderr="")

            with patch("subprocess.run", side_effect=run):
                windows_build.package()
        provenance = json.loads((output / "provenance" / "dll-provenance.json").read_text())
        self.assertEqual(provenance["pyinstaller_toc"]["status"], "MISSING")
        self.assertTrue((output / "LogicSpace-Windows-x64.zip").is_file())
        self.assertTrue((output / "LogicSpace-Setup.exe").is_file())

    def test_installed_non_dll_payload_must_match_stage(self):
        self.stage.joinpath("example.dll").write_bytes(b"dll")
        self.stage.joinpath("README.md").write_bytes(b"readme")
        analysis = self.write_toc("Analysis-00.toc", [])
        collect_toc = self.write_toc("COLLECT-00.toc", [])
        collect(self.stage, self.evidence, analysis, collect_toc, portable_zip=None)
        installed = self.root / "installed"
        installed.mkdir()
        (installed / "example.dll").write_bytes(b"dll")
        (installed / "README.md").write_bytes(b"altered readme")
        with self.assertRaisesRegex(ValueError, "Installed payload differs"):
            verify_installed(self.stage, installed, self.evidence,
                             self.evidence / "installed.json")

    def test_evidence_checksum_manifest_covers_generated_evidence(self):
        evidence_file = self.evidence / "record.json"
        evidence_file.parent.mkdir(parents=True)
        evidence_file.write_text('{"ok": true}\n', encoding="utf-8")
        finalize_evidence(self.evidence)
        lines = (self.evidence / "evidence.sha256").read_text(encoding="ascii").splitlines()
        self.assertEqual(lines, [f"{sha256_file(evidence_file)}  record.json"])


if __name__ == "__main__":
    unittest.main()
