"""Source ZIP allowlist, checksums and required launch files."""
import json
import hashlib
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
import zipfile

from package_release import build_package, release_files, verify_package, PREFIX, REQUIRED
from release_document_manifest import (
    current_commit,
    document_paths,
    validate_markdown_references,
    verify_directory,
    verify_zip_markdown,
    verify_zip,
)
from version import APP_VERSION


@unittest.skipUnless(shutil.which("git"), "Git CLI required to construct source-release fixtures")
class ReleasePackageTests(unittest.TestCase):
    def test_existing_license_draft_is_byte_for_byte_unchanged(self):
        root = Path(__file__).resolve().parents[1]
        expected = {
            "LICENSE.md": "b5c8c544c95411faa126a3225a7249dc6640b28d9bce820312786077248aedcc",
            "COMMERCIAL-LICENSE.md": "fd1a6d927e39dfde061fd1f5859c614e08614fd28ab4290bd441396fdc4d4ef8",
        }
        for name, digest in expected.items():
            with self.subTest(name=name):
                self.assertEqual(hashlib.sha256((root / name).read_bytes()).hexdigest(), digest)

    def make_repo(self, root):
        subprocess.run(["git", "init", "-q", root], check=True)
        # These fixtures assert exact worktree bytes against Git blob bytes.
        # Disable platform-specific CRLF conversion so the test means the same
        # thing on Windows and POSIX runners.
        subprocess.run(["git", "config", "core.autocrlf", "false"], cwd=root, check=True)
        for name in REQUIRED:
            path = Path(root) / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(name, encoding="utf-8")
        subprocess.run(["git", "add", "."], cwd=root, check=True)
        subprocess.run(["git", "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                        "commit", "-qm", "fixture"], cwd=root, check=True)

    def test_build_and_verify_source_zip(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "repo"; root.mkdir()
            self.make_repo(root)
            output = Path(folder) / "release.zip"
            build_package(output, root)
            manifest = verify_package(output)
            self.assertEqual(manifest["version"], APP_VERSION)
            self.assertRegex(manifest["commit"], r"^[0-9a-f]{40}$")
            self.assertEqual(manifest["commit"], subprocess.check_output(
                ["git", "rev-parse", "HEAD"], cwd=root, text=True).strip())
            self.assertIn("docs/third-party-provenance-3.1.0.md", manifest["files"])
            self.assertIn("docs/third-party-provenance-3.2.0.md", manifest["files"])
            self.assertIn("docs/qt-source-and-replacement-3.2.0.md", manifest["files"])
            with zipfile.ZipFile(output) as archive:
                self.assertIn(PREFIX + "launch.sh", archive.namelist())
                self.assertIn(PREFIX + "windows/build.py", archive.namelist())
                self.assertIn(PREFIX + "windows/provenance.py", archive.namelist())
                self.assertIn(PREFIX + "windows/mysql_openssl.py", archive.namelist())
                self.assertIn(PREFIX + "windows/acquire_mysql_openssl.ps1", archive.namelist())
                self.assertIn(PREFIX + "windows/tls_backend_experiment.py", archive.namelist())
                self.assertIn(PREFIX + "windows/schannel_candidate.py", archive.namelist())
                for name in ("LICENSE.md", "COMMERCIAL-LICENSE.md", "THIRD_PARTY_NOTICES.md",
                             "licenses/LGPL-3.0.txt", "licenses/GPL-3.0.txt",
                             "licenses/Apache-2.0.txt", "licenses/Python-3.12.txt",
                             "licenses/Qt-6.9.3-attributions.txt",
                             "licenses/Mesa-llvmpipe-attribution.txt",
                             "licenses/NSIS-zlib-license.txt",
                             "docs/qt-source-and-replacement-3.1.0.md",
                             "docs/qt-source-and-replacement-3.2.0.md"):
                    self.assertEqual(archive.read(PREFIX + name), name.encode("utf-8"))
                self.assertEqual(archive.read(PREFIX + "engine.py"), b"engine.py")
                self.assertEqual((archive.getinfo(PREFIX + "launch.sh").external_attr >> 16) & 0o777,
                                 0o755)

    def test_unreviewed_path_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "repo"; root.mkdir()
            self.make_repo(root)
            (root / "secrets.env").write_text("private", encoding="utf-8")
            subprocess.run(["git", "add", "secrets.env"], cwd=root, check=True)
            self.assertRaisesRegex(ValueError, "Refusing", release_files, root)

    def test_corrupted_member_fails_verification(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "repo"; root.mkdir()
            self.make_repo(root)
            output = Path(folder) / "release.zip"
            build_package(output, root)
            with zipfile.ZipFile(output) as archive:
                content = {name: archive.read(name) for name in archive.namelist()}
            content[PREFIX + "engine.py"] = b"altered"
            with zipfile.ZipFile(output, "w") as archive:
                for name, body in content.items(): archive.writestr(name, body)
            self.assertRaisesRegex(ValueError, "modified", verify_package, output)

    def test_missing_license_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "repo"; root.mkdir()
            self.make_repo(root)
            (root / "LICENSE.md").unlink()
            self.assertRaisesRegex(ValueError, "missing", release_files, root)

    def test_release_document_manifest_is_shared_and_includes_notice_references(self):
        windows = set(document_paths("windows"))
        source = set(document_paths("source"))
        for name in ("LICENSE.md", "COMMERCIAL-LICENSE.md", "THIRD_PARTY_NOTICES.md",
                     "docs/third-party-provenance-3.1.0.md",
                     "docs/windows-binary-provenance-3.1.0.md",
                     "docs/licensing-review-3.1.0.md",
                     "docs/qt-source-and-replacement-3.1.0.md",
                     "docs/third-party-provenance-3.2.0.md",
                     "docs/qt-source-and-replacement-3.2.0.md"):
            self.assertIn(name, windows)
            self.assertIn(name, source)
        self.assertIn("licenses/NSIS-zlib-license.txt", windows)
        self.assertIn("licenses/NSIS-zlib-license.txt", source)

    def test_third_party_notice_records_ci_mysql_origin_and_openssl_uncertainty(self):
        root = Path(__file__).resolve().parents[1]
        text = (root / "THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8")
        text += (root / "docs/third-party-provenance-3.2.0.md").read_text(encoding="utf-8")
        for evidence in (
            "https://cdn.mysql.com/Downloads/MySQL-8.4/mysql-8.4.13-winx64.msi",
            "payload/PFiles64/MySQL/MySQL Server 8.4/bin/libcrypto-3-x64.dll",
            "5d568c5d6525a0297c20ea3293ec221973413026ed763503237b953d5de77c37",
            "49145950373",
            "OpenSSL 3.5.9",
            "d51f2b081e5ac0f94c2bf15650a6b55cf48da1de8c313c9f90003d9ed08ccc9e",
            "a2cb46897a5365a740c8f898bf1b9119ba23f01807ad0ba1efb69a9997b43ba0",
            "OpenSSL source commit, patches and build configuration remain unknown",
            "E8A8C17382A6DE62A3B443565E4A96843F834656",
            "specialist review",
        ):
            with self.subTest(evidence=evidence):
                self.assertIn(evidence, text)

    def test_unresolved_markdown_reference_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "Unresolved local Markdown reference"):
            validate_markdown_references({"THIRD_PARTY_NOTICES.md": b"[missing](docs/missing.md)"},
                                         {"THIRD_PARTY_NOTICES.md"})

    def test_reference_style_links_resolve_from_definition(self):
        validate_markdown_references(
            {"README.md": b"[guide][g]\n\n[g]: docs/guide.md\n"},
            {"README.md", "docs/guide.md"},
        )

    def test_missing_reference_definition_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "Unresolved Markdown reference"):
            validate_markdown_references({"README.md": b"[guide][missing]"}, {"README.md"})

    def test_reference_definition_with_missing_target_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "Unresolved local Markdown reference"):
            validate_markdown_references(
                {"README.md": b"[guide][g]\n\n[g]: missing.md"}, {"README.md"},
            )

    def test_encoded_reserved_characters_are_decoded_only_after_url_splitting(self):
        validate_markdown_references(
            {"README.md": b"[hash](docs/name%23part.md) [query](docs/name%3Fpart.md)"},
            {"README.md", "docs/name#part.md", "docs/name?part.md"},
        )

    def test_query_and_fragment_are_not_part_of_local_path(self):
        validate_markdown_references(
            {"README.md": b"[guide](docs/guide.md?raw=1#section)"},
            {"README.md", "docs/guide.md"},
        )

    def test_directory_prefix_does_not_resolve_nonexistent_file(self):
        with self.assertRaisesRegex(ValueError, "Unresolved local Markdown reference"):
            validate_markdown_references(
                {"README.md": b"[missing](docs/guides-extra)"},
                {"README.md", "docs/guides/child.md"},
            )

    def test_exact_directory_targets_are_distinguished_from_files(self):
        validate_markdown_references({"README.md": b"[folder](docs/guide/)"},
                                     {"README.md", "docs/guide/index.md"})
        validate_markdown_references({"README.md": b"[folder](docs/guide)"},
                                     {"README.md", "docs/guide/index.md"})

    def test_external_urls_reject_userinfo_and_unexpected_ports(self):
        for target in (b"https://user@doc.qt.io/page", b"https://doc.qt.io:8443/page",
                       b"https://doc.qt.io:/page"):
            with self.subTest(target=target), self.assertRaises(ValueError):
                validate_markdown_references({"README.md": b"[link](" + target + b")"},
                                             {"README.md"})

    def test_external_urls_allow_only_approved_hostname_and_https_port(self):
        validate_markdown_references({"README.md": b"[link](https://doc.qt.io:443/page)"},
                                     {"README.md"})

    def test_official_mysql_cdn_source_link_is_approved(self):
        validate_markdown_references(
            {"THIRD_PARTY_NOTICES.md": b"[MSI](https://cdn.mysql.com/Downloads/MySQL-8.4/package.msi)"},
            {"THIRD_PARTY_NOTICES.md"},
        )

    def test_malformed_inline_link_is_not_silently_skipped(self):
        with self.assertRaisesRegex(ValueError, "Malformed Markdown link"):
            validate_markdown_references({"README.md": b"[link](docs/file.md"}, {"README.md"})

    def test_malformed_percent_escape_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "Malformed percent escape"):
            validate_markdown_references({"README.md": b"[bad](name%ZZ.md)"},
                                         {"README.md", "name%ZZ.md"})

    def test_source_zip_build_rejects_unresolved_local_markdown_reference(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "repo"
            root.mkdir()
            self.make_repo(root)
            notice = root / "THIRD_PARTY_NOTICES.md"
            notice.write_text("[missing](docs/not-in-package.md)\n", encoding="utf-8")
            subprocess.run(["git", "add", "THIRD_PARTY_NOTICES.md"], cwd=root, check=True)
            subprocess.run(["git", "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                            "commit", "-qm", "broken reference"], cwd=root, check=True)
            with self.assertRaisesRegex(ValueError, "Unresolved local Markdown reference"):
                build_package(Path(folder) / "release.zip", root)

    def test_source_zip_refuses_tracked_changes_not_in_commit(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "repo"
            root.mkdir()
            self.make_repo(root)
            (root / "THIRD_PARTY_NOTICES.md").write_text("uncommitted edit", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "tracked changes"):
                build_package(Path(folder) / "release.zip", root)

    def test_current_commit_accepts_clean_checkout_and_rejects_ordinary_modification(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "repo"
            root.mkdir()
            self.make_repo(root)
            commit = current_commit(root)
            self.assertEqual(commit, subprocess.check_output(
                ["git", "rev-parse", "HEAD"], cwd=root, text=True).strip())
            (root / "engine.py").write_text("ordinary edit", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "tracked changes"):
                current_commit(root)

    def test_current_commit_detects_assume_unchanged_and_skip_worktree_edits(self):
        for flag in ("--assume-unchanged", "--skip-worktree"):
            with self.subTest(flag=flag), tempfile.TemporaryDirectory() as folder:
                root = Path(folder) / "repo"
                root.mkdir()
                self.make_repo(root)
                subprocess.run(["git", "update-index", flag, "engine.py"], cwd=root, check=True)
                (root / "engine.py").write_text("hidden edit", encoding="utf-8")
                status = subprocess.check_output(
                    ["git", "status", "--porcelain", "--untracked-files=no"], cwd=root, text=True)
                self.assertEqual(status, "")
                with self.assertRaisesRegex(ValueError, "bytes differ from HEAD"):
                    current_commit(root)

    def test_explicit_external_markdown_urls_are_allowed(self):
        validate_markdown_references({"README.md": b"[manual](https://doc.qt.io/qt-6/)"},
                                     {"README.md"})
        validate_markdown_references(
            {"THIRD_PARTY_NOTICES.md": b"[OpenSSL license](https://www.openssl-library.org/source/license/)"},
            {"THIRD_PARTY_NOTICES.md"},
        )
        validate_markdown_references(
            {"THIRD_PARTY_NOTICES.md": b"[Apache License 2.0](https://www.apache.org/licenses/LICENSE-2.0)"},
            {"THIRD_PARTY_NOTICES.md"},
        )

    def test_unapproved_external_markdown_host_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "Unapproved external Markdown host"):
            validate_markdown_references({"README.md": b"[manual](https://example.invalid/docs)"},
                                         {"README.md"})

    def test_directory_and_zip_verification_check_document_hashes(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for name in document_paths("windows"):
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(name, encoding="utf-8")
            stage = root / "stage"
            for name in document_paths("windows"):
                target = stage / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(name, encoding="utf-8")
            verify_directory(stage, "windows", root)
            archive_path = root / "portable.zip"
            with zipfile.ZipFile(archive_path, "w") as archive:
                for name in document_paths("windows"):
                    archive.writestr("LogicSpace/" + name, name)
            verify_zip(archive_path, "windows", "LogicSpace", root)
            (stage / "THIRD_PARTY_NOTICES.md").write_text("stale", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "hash-mismatched"):
                verify_directory(stage, "windows", root)

    def test_zip_markdown_verification_can_scope_to_release_documents(self):
        with tempfile.TemporaryDirectory() as folder:
            archive_path = Path(folder) / "portable.zip"
            with zipfile.ZipFile(archive_path, "w") as archive:
                archive.writestr("LogicSpace/README.md", "[not included](docs/screenshots.png)")
                archive.writestr("LogicSpace/THIRD_PARTY_NOTICES.md", "[license](LICENSE.md)")
                archive.writestr("LogicSpace/LICENSE.md", "license terms")
            verify_zip_markdown(archive_path, "LogicSpace", ("THIRD_PARTY_NOTICES.md", "LICENSE.md"))


if __name__ == "__main__": unittest.main()
