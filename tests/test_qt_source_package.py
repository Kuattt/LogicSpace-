"""The third-party source asset rejects missing or altered upstream archives."""
from pathlib import Path
import os
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from windows import build as windows_build
from windows import package_qt_sources


class QtSourcePackageTests(unittest.TestCase):
    def test_script_help_works_without_pythonpath(self):
        env = os.environ.copy()
        env.pop("PYTHONPATH", None)
        result = subprocess.run(
            [sys.executable, str(Path(package_qt_sources.__file__).resolve()), "--help"],
            capture_output=True, text=True, env=env, check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("source_dir", result.stdout)

    def test_windows_readme_describes_source_companion_separately(self):
        with tempfile.TemporaryDirectory() as folder:
            readme = Path(folder) / "README-Windows.txt"
            windows_build.write_readme(readme)
            text = readme.read_text(encoding="utf-8")
        self.assertIn("separate companion asset", text)
        self.assertIn("not part of", text)
        self.assertIn("only if", text)

    def test_verified_source_bundle_and_tamper_rejection(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "qtbase.tar.xz"
            source.write_bytes(b"known archive")
            import hashlib
            expected = hashlib.sha256(source.read_bytes()).hexdigest()
            with patch.object(package_qt_sources, "ARCHIVES", {source.name: expected}):
                output = root / "sources.zip"
                package_qt_sources.package(root, output)
                with ZipFile(output) as archive:
                    self.assertIsNone(archive.testzip())
                    self.assertEqual(archive.read(source.name), b"known archive")
                    self.assertIn(expected.encode(), archive.read("MANIFEST.json"))
                source.write_bytes(b"altered archive")
                with self.assertRaisesRegex(ValueError, "incorrect upstream source"):
                    package_qt_sources.package(root, output)

    def test_identical_sources_produce_deterministic_zip(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "qtbase.tar.xz"
            source.write_bytes(b"known archive")
            import hashlib
            expected = hashlib.sha256(source.read_bytes()).hexdigest()
            with patch.object(package_qt_sources, "ARCHIVES", {source.name: expected}):
                first = root / "first.zip"
                second = root / "second.zip"
                package_qt_sources.package(root, first)
                os.utime(source, (1_700_000_000, 1_700_000_000))
                package_qt_sources.package(root, second)
            self.assertEqual(package_qt_sources.digest(first), package_qt_sources.digest(second))


if __name__ == "__main__":
    unittest.main()
