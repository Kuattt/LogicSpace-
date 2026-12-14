"""Single source of truth for documents shipped with LogicSpace releases."""
from __future__ import annotations

import argparse
import hashlib
import os
from pathlib import Path, PurePosixPath
import posixpath
import re
import subprocess
import sys
from urllib.parse import unquote, urlsplit
import zipfile


ROOT = Path(__file__).resolve().parent

# These files are referenced by THIRD_PARTY_NOTICES.md and must travel with
# every desktop distribution that includes that notice.
COMMON_RELEASE_DOCUMENTS = (
    "LICENSE.md",
    "COMMERCIAL-LICENSE.md",
    "THIRD_PARTY_NOTICES.md",
    "licenses/LGPL-3.0.txt",
    "licenses/GPL-3.0.txt",
    "licenses/Apache-2.0.txt",
    "licenses/Python-3.12.txt",
    "licenses/Qt-6.9.3-attributions.txt",
    "licenses/Mesa-llvmpipe-attribution.txt",
    "docs/qt-source-and-replacement-3.1.0.md",
    "docs/third-party-provenance-3.1.0.md",
    "docs/windows-binary-provenance-3.1.0.md",
    "docs/licensing-review-3.1.0.md",
    "docs/third-party-provenance-3.2.0.md",
    "docs/qt-source-and-replacement-3.2.0.md",
)

# NSIS is used only for the Windows installer. The source ZIP has historically
# included its notice too; retain that behavior for the source distribution.
BUILD_TOOL_DOCUMENTS = ("licenses/NSIS-zlib-license.txt",)
DOCUMENTS_BY_TARGET = {
    "windows": COMMON_RELEASE_DOCUMENTS + BUILD_TOOL_DOCUMENTS,
    "source": COMMON_RELEASE_DOCUMENTS + BUILD_TOOL_DOCUMENTS,
}

# External domains present in reviewed release Markdown. New external hosts
# require an explicit addition here; this check does not make network requests.
APPROVED_EXTERNAL_HOSTS = frozenset({
    "archive.mesa3d.org",
    "www.apache.org",
    "doc.qt.io",
    "docs.python.org",
    "download.qt.io",
    "dev.mysql.com",
    "cdn.mysql.com",
    "github.com",
    "learn.microsoft.com",
    "logicspace.pages.dev",
    "nsis.sourceforge.io",
    "openssl-library.org",
    "www.openssl-library.org",
    "pyinstaller.org",
    "www.qt.io",
})

_REFERENCE_DEFINITION = re.compile(r"(?m)^ {0,3}\[([^\]\n]+)\]:(.*)$")
_FENCE_START = re.compile(r"^ {0,3}(`{3,}|~{3,})")
_COMMIT = re.compile(r"^[0-9a-f]{40}$")


def document_paths(target: str) -> tuple[str, ...]:
    try:
        return DOCUMENTS_BY_TARGET[target]
    except KeyError as error:
        raise ValueError(f"Unknown release target: {target}") from error


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def document_hashes(target: str, source_root: Path = ROOT) -> dict[str, str]:
    result = {}
    for name in document_paths(target):
        path = Path(source_root) / name
        if not path.is_file() or path.is_symlink():
            raise ValueError(f"Required release document is missing or unsafe: {name}")
        result[name] = sha256(path)
    return result


def verify_directory(directory: Path, target: str, source_root: Path = ROOT) -> None:
    expected = document_hashes(target, source_root)
    for name, expected_hash in expected.items():
        path = Path(directory) / name
        if not path.is_file() or sha256(path) != expected_hash:
            raise ValueError(f"Missing or hash-mismatched release document: {name}")


def verify_zip(path: Path, target: str, prefix: str = "", source_root: Path = ROOT) -> None:
    expected = document_hashes(target, source_root)
    normalized_prefix = prefix.strip("/")
    if normalized_prefix:
        normalized_prefix += "/"
    with zipfile.ZipFile(path) as archive:
        names = archive.namelist()
        for name, expected_hash in expected.items():
            member = normalized_prefix + name
            if names.count(member) != 1:
                raise ValueError(f"Expected exactly one archive member: {member}")
            actual = hashlib.sha256(archive.read(member)).hexdigest()
            if actual != expected_hash:
                raise ValueError(f"Archive document hash mismatch: {member}")


def _blank_range(chars: list[str], start: int, end: int) -> None:
    for index in range(start, end):
        if chars[index] not in "\r\n":
            chars[index] = " "


def _mask_markdown_code(text: str) -> str:
    """Mask fenced and inline code so code examples are not treated as links."""
    chars = list(text)
    offset = 0
    fence_char = None
    fence_size = 0
    for line in text.splitlines(keepends=True):
        body = line.rstrip("\r\n")
        match = _FENCE_START.match(body)
        if fence_char is None and match:
            token = match.group(1)
            fence_char, fence_size = token[0], len(token)
            _blank_range(chars, offset, offset + len(line))
        elif fence_char is not None:
            _blank_range(chars, offset, offset + len(line))
            close = re.match(r"^ {0,3}([`~]+)\s*$", body)
            if close and close.group(1)[0] == fence_char and len(close.group(1)) >= fence_size:
                fence_char = None
                fence_size = 0
        offset += len(line)

    masked_text = "".join(chars)
    index = 0
    while index < len(chars):
        if chars[index] != "`" or (index > 0 and chars[index - 1] == "\\"):
            index += 1
            continue
        end_run = index
        while end_run < len(chars) and chars[end_run] == "`":
            end_run += 1
        marker = "`" * (end_run - index)
        close = masked_text.find(marker, end_run)
        if close < 0:
            index = end_run
            continue
        _blank_range(chars, index, close + len(marker))
        _blank_range(chars, index, close + len(marker))
        masked_text = "".join(chars)
        index = close + len(marker)

    masked = "".join(chars)
    return re.sub(r"<!--.*?-->", lambda match: "".join("\n" if c == "\n" else " " for c in match.group()),
                  masked, flags=re.DOTALL)


def _normalise_reference(label: str) -> str:
    label = re.sub(r"\\([\\`*{}\[\]()#+.!_>~-])", r"\1", label)
    return " ".join(label.split()).casefold()


def _matching_bracket(text: str, start: int, opening: str, closing: str) -> int:
    depth = 0
    index = start
    while index < len(text):
        char = text[index]
        if char == "\\":
            index += 2
            continue
        if char == opening:
            depth += 1
        elif char == closing:
            depth -= 1
            if depth == 0:
                return index
        index += 1
    return -1


def _parse_inline_destination(text: str, opening_paren: int, document: str) -> tuple[str, int]:
    """Return destination and index after closing ')' or reject malformed syntax."""
    index = opening_paren + 1
    while index < len(text) and text[index].isspace():
        index += 1
    if index >= len(text):
        raise ValueError(f"Malformed Markdown link in {document}: missing destination and closing ')'")

    if text[index] == ")":
        return "", index + 1

    if text[index] == "<":
        start = index + 1
        index += 1
        while index < len(text):
            if text[index] == "\\":
                index += 2
                continue
            if text[index] in "\r\n":
                raise ValueError(f"Malformed angle-bracket Markdown destination in {document}")
            if text[index] == ">":
                break
            index += 1
        if index >= len(text) or text[index] != ">":
            raise ValueError(f"Malformed angle-bracket Markdown destination in {document}")
        destination = text[start:index]
        index += 1
    else:
        start = index
        depth = 0
        while index < len(text):
            char = text[index]
            if char == "\\":
                index += 2
                continue
            if char.isspace() and depth == 0:
                break
            if char == "(":
                depth += 1
            elif char == ")":
                if depth == 0:
                    break
                depth -= 1
            index += 1
        if depth:
            raise ValueError(f"Unbalanced parentheses in Markdown destination in {document}")
        destination = text[start:index]
        if not destination:
            raise ValueError(f"Malformed Markdown destination in {document}")

    while index < len(text) and text[index].isspace():
        index += 1
    if index < len(text) and text[index] == ")":
        return destination, index + 1

    if index < len(text) and text[index] in "\"'":
        quote = text[index]
        index += 1
        while index < len(text):
            if text[index] == "\\":
                index += 2
                continue
            if text[index] == quote:
                index += 1
                break
            index += 1
        else:
            raise ValueError(f"Unterminated Markdown link title in {document}")
        while index < len(text) and text[index].isspace():
            index += 1
        if index < len(text) and text[index] == ")":
            return destination, index + 1

    raise ValueError(f"Malformed Markdown link in {document}: missing closing ')' or invalid title")


def _parse_reference_destination(body: str, document: str) -> str:
    synthetic = "(" + body.strip() + ")"
    destination, end = _parse_inline_destination(synthetic, 0, document)
    if end != len(synthetic):
        raise ValueError(f"Malformed Markdown reference definition in {document}")
    return destination


def _resolve_markdown_target(target: str, document: str, files: set[str], directories: set[str]) -> None:
    try:
        parsed = urlsplit(target)
        hostname = parsed.hostname
        port = parsed.port
    except ValueError as error:
        raise ValueError(f"Malformed Markdown URL in {document}: {target}") from error

    if parsed.scheme:
        if parsed.scheme.lower() != "https":
            raise ValueError(f"Unsupported Markdown URL scheme in {document}: {target}")
        if not parsed.netloc or hostname is None:
            raise ValueError(f"Invalid external Markdown URL in {document}: {target}")
        if parsed.username is not None or parsed.password is not None:
            raise ValueError(f"External Markdown URL must not contain userinfo in {document}: {target}")
        if parsed.netloc.endswith(":"):
            raise ValueError(f"Malformed empty port in external Markdown URL in {document}: {target}")
        if port not in (None, 443):
            raise ValueError(f"Unexpected port in external Markdown URL in {document}: {target}")
        if hostname.lower() not in APPROVED_EXTERNAL_HOSTS:
            raise ValueError(f"Unapproved external Markdown host in {document}: {target}")
        return
    if parsed.netloc:
        raise ValueError(f"Protocol-relative Markdown URL is not approved in {document}: {target}")

    # Split query and fragment before decoding. Encoded '?' and '#' remain part
    # of the path and are decoded only after URL syntax has been interpreted.
    if re.search(r"%(?![0-9A-Fa-f]{2})", parsed.path):
        raise ValueError(f"Malformed percent escape in local Markdown path in {document}: {target}")
    try:
        path = unquote(parsed.path, errors="strict")
    except UnicodeDecodeError as error:
        raise ValueError(f"Invalid percent-encoded path in {document}: {target}") from error
    if "\x00" in path or "\\" in path:
        raise ValueError(f"Invalid character in local Markdown path in {document}: {target}")
    parent = PurePosixPath(document).parent.as_posix()
    if not path:
        resolved = document
    elif path.startswith("/"):
        resolved = posixpath.normpath(path.lstrip("/"))
    else:
        resolved = posixpath.normpath(posixpath.join(parent, path))
    if resolved == ".." or resolved.startswith("../"):
        raise ValueError(f"Markdown reference escapes the release package in {document}: {target}")
    if resolved in files:
        return
    if resolved in directories:
        return
    raise ValueError(f"Unresolved local Markdown reference in {document}: {target}")


def validate_markdown_references(markdown: dict[str, bytes], available_paths: set[str]) -> None:
    """Validate inline and reference-style links in packaged Markdown."""
    files = {PurePosixPath(name).as_posix() for name in available_paths}
    directories = set()
    for name in files:
        parent = PurePosixPath(name).parent
        while parent.as_posix() not in (".", ""):
            directories.add(parent.as_posix())
            parent = parent.parent

    for document, raw in markdown.items():
        text = _mask_markdown_code(raw.decode("utf-8"))
        references: dict[str, str] = {}
        definition_spans = []
        targets = []
        for match in _REFERENCE_DEFINITION.finditer(text):
            label = _normalise_reference(match.group(1))
            destination = _parse_reference_destination(match.group(2), document)
            if label not in references:
                references[label] = destination
                targets.append(destination)
            definition_spans.append(match.span())

        chars = list(text)
        for start, end in definition_spans:
            _blank_range(chars, start, end)
        text_without_definitions = "".join(chars)

        index = 0
        while index < len(text_without_definitions):
            if text_without_definitions[index] != "[" or (
                    index > 0 and text_without_definitions[index - 1] == "\\"):
                index += 1
                continue
            closing = _matching_bracket(text_without_definitions, index, "[", "]")
            if closing < 0:
                raise ValueError(f"Unclosed Markdown link label in {document}")
            label = text_without_definitions[index + 1:closing]
            following = closing + 1
            if following < len(text_without_definitions) and text_without_definitions[following] == "(":
                destination, end = _parse_inline_destination(text_without_definitions, following, document)
                targets.append(destination)
                index = end
                continue
            if following < len(text_without_definitions) and text_without_definitions[following] == "[":
                ref_end = _matching_bracket(text_without_definitions, following, "[", "]")
                if ref_end < 0:
                    raise ValueError(f"Unclosed Markdown reference label in {document}")
                ref_label = text_without_definitions[following + 1:ref_end] or label
                key = _normalise_reference(ref_label)
                if key not in references:
                    raise ValueError(f"Unresolved Markdown reference [{ref_label}] in {document}")
                targets.append(references[key])
                index = ref_end + 1
                continue
            key = _normalise_reference(label)
            if key in references:
                targets.append(references[key])
            index = closing + 1

        for target in targets:
            _resolve_markdown_target(target, document, files, directories)


def verify_zip_markdown(path: Path, prefix: str = "", documents: tuple[str, ...] | None = None) -> None:
    normalized_prefix = prefix.strip("/")
    if normalized_prefix:
        normalized_prefix += "/"
    with zipfile.ZipFile(path) as archive:
        all_names = set(archive.namelist())
        package_names = {name[len(normalized_prefix):] for name in all_names
                         if name.startswith(normalized_prefix) and name != normalized_prefix}
        selected = package_names if documents is None else {
            name for name in documents if name.lower().endswith(".md")
        }
        markdown = {name: archive.read(normalized_prefix + name)
                    for name in selected if name in package_names and name.lower().endswith(".md")}
        if documents is not None and len(markdown) != len(selected):
            missing = sorted(selected - set(markdown))
            raise ValueError("Required Markdown documents are missing from archive: " + ", ".join(missing))
        validate_markdown_references(markdown, package_names)


def current_commit(source_root: Path = ROOT) -> str:
    commit = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=source_root, text=True).strip()
    if not _COMMIT.fullmatch(commit):
        raise ValueError("Git did not return a full commit SHA")
    dirty = subprocess.check_output(
        ["git", "status", "--porcelain", "--untracked-files=no"],
        cwd=source_root, text=True)
    if dirty:
        raise ValueError("Refusing to package tracked changes not represented by the recorded commit")
    tree = _git_tree(source_root, commit)
    for name, (mode, object_type, object_id) in tree.items():
        path = Path(source_root) / name
        if object_type != "blob" or mode not in {"100644", "100755", "120000"}:
            raise ValueError(f"Unsupported tracked entry in release checkout: {name}")
        if mode == "120000":
            if not path.is_symlink():
                raise ValueError(f"Tracked symlink differs from commit: {name}")
            actual = os.fsencode(os.readlink(path))
        else:
            if not path.is_file() or path.is_symlink():
                raise ValueError(f"Tracked file is missing or changed to a link: {name}")
            actual = path.read_bytes()
        committed = _git_blob(source_root, object_id)
        if actual != committed:
            raise ValueError(f"Tracked file bytes differ from HEAD (including index-flag-hidden changes): {name}")
    return commit


def _git_tree(source_root: Path, commit: str) -> dict[str, tuple[str, str, str]]:
    raw = subprocess.check_output(
        ["git", "ls-tree", "-r", "-z", "--full-tree", commit], cwd=source_root)
    entries = {}
    for record in raw.split(b"\0"):
        if not record:
            continue
        metadata, raw_name = record.split(b"\t", 1)
        mode, object_type, object_id = metadata.decode("ascii").split(" ")
        entries[raw_name.decode("utf-8")] = (mode, object_type, object_id)
    return entries


def _git_blob(source_root: Path, object_id: str) -> bytes:
    return subprocess.check_output(["git", "cat-file", "blob", object_id], cwd=source_root)


def committed_file_contents(source_root: Path, commit: str, names: list[str]) -> dict[str, bytes]:
    """Read package payload from commit blobs after verifying the worktree snapshot."""
    tree = _git_tree(source_root, commit)
    result = {}
    for name in names:
        entry = tree.get(name)
        if entry is None or entry[1] != "blob" or entry[0] not in {"100644", "100755"}:
            raise ValueError(f"Release file is not a regular file in recorded commit: {name}")
        result[name] = _git_blob(source_root, entry[2])
    return result


def _main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    for command in ("verify-dir", "verify-zip"):
        sub = subparsers.add_parser(command)
        sub.add_argument("path", type=Path)
        sub.add_argument("--target", choices=sorted(DOCUMENTS_BY_TARGET), required=True)
        if command == "verify-zip":
            sub.add_argument("--prefix", default="")
    args = parser.parse_args()
    try:
        if args.command == "verify-dir":
            verify_directory(args.path, args.target)
        else:
            verify_zip(args.path, args.target, args.prefix)
        print(f"Verified {args.target} release documents in {args.path}")
        return 0
    except (OSError, ValueError, zipfile.BadZipFile) as error:
        print(f"Release-document verification failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(_main())
