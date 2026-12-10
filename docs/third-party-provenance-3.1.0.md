# Third-Party Component Provenance — LogicSpace 3.1.0

- **Status:** Technical provenance audit
- **Release:** LogicSpace 3.1.0
- **Platform:** Windows x64
- **CI run:** `42653516291`
- **Commit:** `9df4d80423218f51197541c5eea9107a314ce615`

## 1. Scope

This document records the technical provenance investigation of four OpenSSL DLL files distributed in the LogicSpace 3.1.0 Windows release.

It distinguishes:
- Confirmed binary-to-package relationships.
- Confirmed versions and dependency relationships.
- Incomplete package or source correspondence.
- Outstanding licensing review questions.

This document is a technical record, not a legal opinion or certification of license compliance.

## 2. Release artifact verification

The investigated Windows package was verified against the exact successful GitHub Actions run.

| Item | Value |
|---|---|
| CI run | `42653516291` |
| Commit | `9df4d80423218f51197541c5eea9107a314ce615` |
| CI artifact SHA-256 | `9c261f953bb0e172e7557de3e01c4a7ffb669eec0cca31f5f48e5ae12a16a275` |
| Public Windows ZIP | `LogicSpace-Windows-x64.zip` |
| Public ZIP SHA-256 | `527eb18711fc6643cc8de53f5516fa34f28e559e540ac12f70eb6bcbd8ddf22e` |

The locally available CI artifact has the same SHA-256 digest as the GitHub API artifact digest. Its nested portable ZIP is byte-for-byte identical to the public release asset.

Therefore, the DLL hashes documented below refer to the verified public release artifact.

## 3. OpenSSL DLL inventory

| DLL | SHA-256 | Identified version | Provenance status |
|---|---|---|---|
| `libcrypto-3.dll` | `ccfffddcd3defb8d899026298af9af43bc186130f8483d77e97c93233d5f27d7` | OpenSSL 3.0.16 | Confirmed CPython binary dependency |
| `libssl-3.dll` | `007142039f04d04e0ed607bda53de095e5bc6a8a10d26ecedde94ea7d2d7eefe` | OpenSSL 3.0.16 | Confirmed CPython binary dependency |
| `libcrypto-3-x64.dll` | `d51f2b081e5ac0f94c2bf15650a6b55cf48da1de8c313c9f90003d9ed08ccc9e` | OpenSSL 3.5.9 | Exact package not established |
| `libssl-3-x64.dll` | `a2cb46897a5365a740c8f898bf1b9119ba23f01807ad0ba1efb69a9997b43ba0` | OpenSSL 3.5.9 | Exact package not established |

## 4. CPython OpenSSL dependency

### 4.1 Build environment

The Windows CI log identifies the following environment:

- CPython 3.12.10 x64.
- Python runtime location: `C:\hostedtoolcache\windows\Python\3.12.10\x64`.
- PySide6-Essentials 6.9.3.
- shiboken6 6.9.3.
- PyInstaller 6.22.3.
- pyinstaller-hooks-contrib 2026.9.

### 4.2 Binary package identification

The two unsuffixed OpenSSL DLLs were matched by SHA-256 to the CPython binary dependency repository:

- Repository: `python/cpython-bin-deps`
- Tag: `openssl-bin-3.0.16.2`
- Commit: `1174fd43d858425c345b16d631716fb98ba492ea`
- Files: `amd64/libcrypto-3.dll` and `amd64/libssl-3.dll`

Both files have hashes matching the DLLs distributed in LogicSpace 3.1.0.

This establishes the binary package correspondence.

### 4.3 Related source dependency

The corresponding CPython source dependency is identified as:

- Repository: CPython source dependencies.
- Tag: `openssl-3.0.16`.
- Commit: `bb01d0a37b909f6fe280b1c2015fa1f6005fb4e2`.
- OpenSSL version: 3.0.16.

CPython build metadata specifies the x64 OpenSSL build configuration, including `VC-WIN64A-masm` and `no-asm no-uplink`.

The source dependency identification does not independently establish that every binary package build detail or possible patch is represented by the source tag.

### 4.4 License material

The CPython binary dependency package contains its own `amd64/LICENSE.txt` with Apache License 2.0 text.

LogicSpace includes a general `licenses/Apache-2.0.txt` file and mentions OpenSSL in `THIRD_PARTY_NOTICES.md`.

The sufficiency of the current notices and attribution has not been legally determined.

## 5. Qt/PySide6 OpenSSL dependency

### 5.1 Confirmed technical relationship

The two suffixed DLLs contain strings identifying OpenSSL 3.5.9.

The Qt TLS plugin, `qopensslbackend.dll`:

- Contains references to `libssl-3-x64.dll` and `libcrypto-3-x64.dll`.
- Uses dynamic symbol lookup through `GetProcAddress`.
- Does not statically import these OpenSSL DLLs in its PE import table.

The `libssl-3-x64.dll` file imports the corresponding `libcrypto-3-x64.dll`.

This confirms the intended dynamic dependency relationship with the Qt TLS backend. It does not independently prove that the DLLs were loaded during a particular application execution.

The DLL PDB paths contain `openssl-3.5.9-export-6120718`. Their PE certificate
metadata contains the subject `Oracle America, Inc.`. These are indicators
present in the binaries, not proof of supplier or source provenance. The
Authenticode signatures and certificate trust chains were not cryptographically
verified. The evidence does not establish that Oracle, Git for Windows, Qt, or
PySide6 supplied these DLLs.

### 5.2 Build context

The CI log confirms installation of:

`pyside6_essentials-6.9.3-cp39-abi3-win_amd64.whl`

However, the exact wheel file and its SHA-256 were not retained.

The following evidence was not available:

- The exact wheel's complete file inventory or RECORD.
- Proof that both suffixed DLLs were included in that wheel.
- The PyInstaller `.toc` records or staging inventory mapping the DLL source paths to bundled destinations.
- A separate OpenSSL binary package or Qt build artifact that can be matched to the DLL hashes.

The available `Qt-sources-6.9.3.zip` does not contain the corresponding OpenSSL source archive.

An upstream OpenSSL 3.5.9 source tag exists, and the DLL version strings are consistent with that release. However, no binary-to-source correspondence has been established.

### 5.3 Provenance conclusion

The exact package that supplied `libcrypto-3-x64.dll` and `libssl-3-x64.dll` remains unidentified.

PySide6/Qt is a plausible origin, but the available evidence does not justify treating that as confirmed.

The source correspondence and build configuration for these two DLLs remain unresolved.

### 5.4 CI artifact retention and source paths

For CI run `42653516291`, the build log confirms that PyInstaller created
`Analysis-00.toc` and `COLLECT-00.toc`. The workflow uploaded only
`dist/windows/*`; the `.toc` files and PyInstaller build directory were not
included in the saved Actions artifact. The retained artifact and CI logs do
not contain the source paths from which the two OpenSSL DLLs were collected.
Therefore the exact source paths of these DLLs in that historical build cannot
be recovered from the available run materials. A new build cannot establish
the provenance of DLLs in the old run.

## 6. Current findings

| Area | Finding |
|---|---|
| CI-to-release artifact chain | Verified |
| Python OpenSSL DLL hashes | Matched to CPython binary dependency package |
| Python OpenSSL version | 3.0.16 |
| CPython source dependency | Identified |
| Qt OpenSSL version | 3.5.9, based on binary strings |
| Qt TLS dynamic dependency | Confirmed |
| Exact Qt OpenSSL binary package | Unknown |
| Qt OpenSSL source correspondence | Not established |
| Complete third-party license compliance | Not certified |

This audit makes no determination about infringement or the legality of distribution.

## 7. Outstanding review questions

The following questions should be reviewed with a qualified legal professional:

1. Are the existing OpenSSL notices and Apache-2.0 license text sufficient for the CPython OpenSSL 3.0.16 binaries?
2. Should the CPython binary dependency package's own license notice be included separately?
3. What notices and source materials are required for the OpenSSL 3.5.9 DLLs when their exact package mapping is unavailable?
4. Are the applicable Qt/PySide6 redistribution and license obligations satisfied independently of the OpenSSL components?
5. What source code, modification information, or relinking materials must accompany the distributed Qt/PySide6 components, if applicable?

## 8. Recommended follow-up

If the original Windows build environment or package artifacts become available, preserve:

- The exact PySide6 wheel and SHA-256.
- The wheel's RECORD and complete file inventory.
- The source path and hash of each bundled OpenSSL DLL.
- Any Qt OpenSSL binary package metadata.
- The corresponding OpenSSL source archive, patches, and build configuration.
- The final notices and license texts used in the release.

Do not remove or replace the OpenSSL DLLs without first establishing their runtime requirements and testing the application.

## 9. Audit limitation

This report documents the evidence available from the retained CI run, release artifacts, package metadata, and source dependency records.

It does not certify complete provenance for every third-party component in LogicSpace 3.1.0, and it is not a legal determination of license compliance.

**Final technical conclusion:** The two unsuffixed OpenSSL 3.0.16 DLLs are matched to the CPython binary dependency package by SHA-256. The two suffixed OpenSSL 3.5.9 DLLs are linked dynamically to the Qt TLS backend, but their exact binary package and source correspondence remain unverified.
