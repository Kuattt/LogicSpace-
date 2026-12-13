"""Guard public application/package metadata against version drift."""
import json
from pathlib import Path
import unittest

from version import APP_VERSION


ROOT = Path(__file__).resolve().parents[1]


class VersionConsistencyTests(unittest.TestCase):
    def test_target_version_is_3_2_0(self):
        self.assertEqual(APP_VERSION, "3.2.0")

    def test_windows_packaging_imports_the_canonical_version(self):
        source = (ROOT / "windows/build.py").read_text(encoding="utf-8")
        self.assertRegex(source, r"from version import APP_VERSION")
        self.assertRegex(source, r"VERSION\s*=\s*APP_VERSION")
        self.assertNotRegex(source, r"VERSION\s*=\s*['\"]\d+\.\d+\.\d+['\"]")

    def test_linux_source_package_uses_canonical_version(self):
        source = (ROOT / "package_release.py").read_text(encoding="utf-8")
        self.assertIn("from version import APP_VERSION", source)
        self.assertIn('PREFIX = f"LogicSpace-{APP_VERSION}/"', source)
        self.assertIn('"version": APP_VERSION', source)

    def test_website_package_and_lockfile_root_versions_match(self):
        package = json.loads((ROOT / "website/package.json").read_text(encoding="utf-8"))
        lock = json.loads((ROOT / "website/package-lock.json").read_text(encoding="utf-8"))
        self.assertEqual(package["version"], APP_VERSION)
        self.assertEqual(lock["version"], APP_VERSION)
        self.assertEqual(lock["packages"][""]["version"], APP_VERSION)
        self.assertEqual(lock["packages"][""]["dependencies"], package["dependencies"])
        self.assertEqual(lock["packages"][""]["devDependencies"], package["devDependencies"])

    def test_website_downloads_still_target_published_3_1_0_assets(self):
        source = (ROOT / "website/src/content.ts").read_text(encoding="utf-8")
        self.assertIn("releases/tag/v3.1.0", source)
        self.assertIn("releases/download/v3.1.0/LogicSpace-3.1.0-source.zip", source)
        self.assertNotIn("releases/download/v3.2.0/", source)
        app = (ROOT / "website/src/App.tsx").read_text(encoding="utf-8")
        self.assertIn("3.2.0 is in release preparation and is not published", app)

    def test_qt_source_manifest_records_logicspace_version_from_version_module(self):
        source = (ROOT / "windows/package_qt_sources.py").read_text(encoding="utf-8")
        self.assertIn("from version import APP_VERSION", source)
        self.assertIn('"logicspace_version": APP_VERSION', source)


if __name__ == "__main__":
    unittest.main()
