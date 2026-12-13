# Third-Party Binary Provenance — LogicSpace 3.2.0 preparation

**Status:** Technical release-preparation record, not a legal opinion or
compliance certification. The initial CI candidates described below were
built from main commit `69bbaa02aead439089614f95b6b0a85ff3820a96`. A later
Windows candidate was built in PR #6 run `49145950373` for PR head
`c2abb809bd4e0150d2430fd721e4186daea6fe5b`. These are GitHub Actions
artifacts, not public GitHub Release assets. No `v3.2.0` tag or public release
is represented by this record. A fresh build from the eventual release commit
must be checked before distribution.

## CI candidate records

| Candidate | Workflow run | Evidence |
| --- | --- | --- |
| Windows x64 | [Run 49135901072](https://github.com/Kuattt/LogicSpace-/actions/runs/49135901072) | Windows Server 2022 build, tests, portable ZIP and installer validation succeeded. The separately uploaded provenance artifact records the build commit, artifact hashes, package inventory, TOCs and DLL evidence. |
| Ubuntu/Linux source and Website | [Run 49135900959](https://github.com/Kuattt/LogicSpace-/actions/runs/49135900959) | Ubuntu tests and Linux source ZIP build, plus website tests, production build and notices verification, succeeded. |
| PR #6 Windows x64 with pinned MySQL MSI acquisition | [Run 49145950373](https://github.com/Kuattt/LogicSpace-/actions/runs/49145950373) | Ubuntu, Website and Windows CI passed for PR head `c2abb809bd4e0150d2430fd721e4186daea6fe5b`. The Windows run built and validated new candidate distributions and uploaded separate provenance evidence. This is not a public release. |

For run `49145950373`, the outer Windows distribution Actions artifact digest
is `sha256:0e892a54c4868c57f95f77c53c9420120feb5b1c5c8803c9dbb188255c81f580`;
the separate provenance artifact digest is
`sha256:83f54693fa82513929b6c0ccbb77a877347bc52fccfc32da9ec81d1f593c39e4`.
The acquisition record SHA-256 is
`2385462fd412e1e35deeecd6e7ac06b6d7d160046ee8de60bae22e7cec523ed7`, as
listed in that artifact's `evidence.sha256`. The acquisition artifact records
the MSI and extracted input details below; it does not bundle the MSI file.

The exact candidate payload files reported by `dll-provenance.json` are:

| File | Size | SHA-256 |
| --- | ---: | --- |
| `LogicSpace-Setup.exe` | 39,583,403 bytes | `15fa74a028caabbc4324fc11e8711cf40b81195415827b34dfb6d6649c90b76b` |
| `LogicSpace-Windows-x64.zip` | 39,408,284 bytes | `f3b254389232382e51e19140b91da37603cc5d0324a07fac071026f25ebba74a` |

These are CI candidate hashes, not public release asset hashes. The nested
portable ZIP, installer and outer Actions artifact are distinct files with
distinct hashes.

The Linux source ZIP available for local inspection is
`LogicSpace-3.2.0-source.zip`, SHA-256
`6d2548da757933a96f7c848c75c7cd23704e8cd6b18d99ab17d4bd6461f0146f`.
Its manifest records LogicSpace 3.2.0 and commit
`69bbaa02aead439089614f95b6b0a85ff3820a96`; its 175 listed files were
verified against the archive. This file hash is the locally inspected source
ZIP, not the outer GitHub Actions artifact digest.

The Windows provenance record reports these candidate payloads:

| File | Size | SHA-256 |
| --- | ---: | --- |
| `LogicSpace-Setup.exe` | 39,576,402 bytes | `fd1f6107746007e6bd76b0b48e958778aafa0436b8035fd99d5ad248ba274112` |
| `LogicSpace-Windows-x64.zip` | 39,401,243 bytes | `fc814ca2558448df4062d0930960f66545127d999c17a37872d9197bb8f71222` |

Those hashes are recorded by the successful Windows CI run and its provenance
artifact. The run's distributable bundle is a separate outer Actions artifact;
its API digest is `sha256:426ef7a33daa28b799d5de00ade7182eb915dd0ee618fe65aefa838d50d3638f`.
The nested portable ZIP, installer, and outer artifact are distinct files with
distinct hashes. A local download of the Windows distribution artifact was
not available for independent re-hashing during this preparation.

## Windows build and Qt inventory

The Windows provenance artifact for run `49135901072` records CPython
3.12.10 x64, PySide6-Essentials 6.9.3, shiboken6 6.9.3, Qt runtime 6.9.3,
PyInstaller 6.22.3 and NSIS 3.10. Five PyInstaller TOCs—Analysis, COLLECT,
EXE, PKG and PYZ—were preserved and parsed. The stage inventory contains
211 files. The provenance report records 34 DLL source-to-stage SHA-256
matches and successful Authenticode chain verification for those files;
installer hash and installed payload verification also succeeded.

The inventory identifies QtCore, QtGui, QtNetwork, QtWidgets and QtSvg, plus
platform, image-format, network-information, style, generic, icon-engine and
TLS plugins. The PySide6 and shiboken6 installed package metadata and RECORD
entries map files where an exact installed-file match exists. This does not
by itself establish which alternative licensing route applies to each
component or demonstrate that a source archive corresponds to each binary.

## OpenSSL 3.5.9 DLLs: current evidence and unknowns

The Windows CI stage contains:

| DLL | SHA-256 | CI provenance status | Package identity |
| --- | --- | --- | --- |
| `libcrypto-3-x64.dll` | `d51f2b081e5ac0f94c2bf15650a6b55cf48da1de8c313c9f90003d9ed08ccc9e` | MySQL Community Server 8.4.13 x64 MSI SHA-256 verified; extraction and source-to-stage hashes match | MySQL MSI confirmed; OpenSSL source/build provenance **UNKNOWN** |
| `libssl-3-x64.dll` | `a2cb46897a5365a740c8f898bf1b9119ba23f01807ad0ba1efb69a9997b43ba0` | MySQL Community Server 8.4.13 x64 MSI SHA-256 verified; extraction and source-to-stage hashes match | MySQL MSI confirmed; OpenSSL source/build provenance **UNKNOWN** |

For [PR #6 Windows run 49139844421](https://github.com/Kuattt/LogicSpace-/actions/runs/49139844421),
the preserved raw PyInstaller `Analysis-00.toc` and `COLLECT-00.toc` give the
source paths explicitly as:

`C:\Program Files\MySQL\MySQL Server 8.4\bin\libcrypto-3-x64.dll`

`C:\Program Files\MySQL\MySQL Server 8.4\bin\libssl-3-x64.dll`

The TOCs and provenance records match the source and staged hashes listed
above. The package lookup is `UNKNOWN` because the files do not belong to a
Python installed-distribution `RECORD`; that field is not evidence that the
external package is unknown.

The run log records hosted image `windows-2022`, version `20261207.389.1`.
Its [versioned software inventory](https://github.com/actions/runner-images/blob/win22/20261207.389/images/windows/Windows2022-Readme.md)
lists MySQL 8.4.13.0. The LogicSpace workflow does not install MySQL. The
runner image's [MySQL installer script](https://github.com/actions/runner-images/blob/win22/20261207.389/images/windows/scripts/build/Install-MysqlCli.ps1)
resolves the current 8.4 patch version while building the image, downloads
the corresponding MSI from `cdn.mysql.com`, verifies the expected Oracle
publisher subject, and adds the MySQL `bin` directory to the machine PATH.
That image-build script does not pin an MSI SHA-256. The exact DLL hashes also
match files extracted in the earlier audit from MySQL Community Server
8.4.13 x64 MSI SHA-256
`5d568c5d6525a0297c20ea3293ec221973413026ed763503237b953d5de77c37`. Taken
together, the source path, image inventory, official image build script and
exact DLL-to-MSI file hashes strongly identify the runner's preinstalled
MySQL 8.4.13 MSI payload as the source. A per-image retained MSI hash was not
available for this run.

Binary strings identify OpenSSL 3.5.9. `qopensslbackend.dll` dynamically
resolves the OpenSSL DLL names, and `libssl-3-x64.dll` imports
`libcrypto-3-x64.dll`. The PDB path contains
`openssl-3.5.9-export-6120718`; PE certificate metadata identifies the
subject `Oracle America, Inc.`. These are binary metadata observations, not
proof of supplier, origin package, verified source correspondence, or legal
rights. The precise OpenSSL source commit, patches, build configuration and
binary-to-source correspondence remain **UNKNOWN**. PE signer metadata does
not establish the OpenSSL source producer or code origin.

The official OpenSSL project states that OpenSSL 3.0 and later use Apache
License 2.0 ([license information](https://www.openssl-library.org/source/license/)).
That version-level information does not resolve the unknown binary package
and source build details, nor does this report determine whether the notices
and materials currently assembled are sufficient for distribution. A
specialist should review the exact binary provenance and required notices.

The PR #6 implementation adds a separate acquisition step for a fixed
MySQL 8.4.13 x64 MSI URL and expected SHA-256, verifies its Authenticode status
and publisher, extracts it administratively, verifies both DLL hashes, and
records the source URL, MSI hash and extraction paths. It puts the verified
DLLs first on the PyInstaller search path and checks TOC source paths. The
successful [Windows run 49145950373](https://github.com/Kuattt/LogicSpace-/actions/runs/49145950373)
retained the acquisition record. It identifies `mysql-8.4.13-winx64.msi` from
`https://cdn.mysql.com/Downloads/MySQL-8.4/mysql-8.4.13-winx64.msi`, SHA-256
`5d568c5d6525a0297c20ea3293ec221973413026ed763503237b953d5de77c37`, size
136,192,000 bytes, architecture x64 and version 8.4.13. Authenticode status
was `Valid`; the recorded signer was `Oracle America, Inc.` and signer
certificate thumbprint `E8A8C17382A6DE62A3B443565E4A96843F834656`. This records
the MSI signer identity; it does not identify the OpenSSL source producer.

The MSI extraction record gives source paths
`payload/PFiles64/MySQL/MySQL Server 8.4/bin/libcrypto-3-x64.dll` and
`payload/PFiles64/MySQL/MySQL Server 8.4/bin/libssl-3-x64.dll`. The extracted
files match the expected hashes above. PyInstaller's Analysis and COLLECT
records then point to `$BUILD/build/windows/dependencies/mysql-openssl/bin/`
for each DLL, and the source/stage SHA-256 values match. This establishes the
binary package and file path chain for this CI candidate. It does not
establish the exact OpenSSL source commit, patches, toolchain or build
configuration. The earlier failed acquisition runs `49144953961` and
`49145437053` did not retain a usable acquisition record; they are superseded
for this evidence by the successful run documented here.

Before distributing these DLLs, retain the run-specific acquisition record,
preserve the applicable OpenSSL license and component attribution/NOTICE text,
and obtain corresponding source release, patches and build configuration from
the upstream package producer if available. The historical MySQL MSI `F.LICENSE` notice refers to
OpenSSL 3.0 while these binary strings identify 3.5.9; do not reuse that
version-specific notice as if the mismatch were resolved. Apache License 2.0
redistribution conditions include supplying the license text and retaining
applicable notices; review the [official Apache 2.0 text](https://www.apache.org/licenses/LICENSE-2.0)
alongside the exact component package materials. This is a technical action
list, not a legal determination that the current package may be redistributed.

## Qt/PySide6 source candidate archive

The locally prepared `Qt-sources-6.9.3.zip` has SHA-256
`a5ed880900ff8e1fb1ba2b323d3bf0d0e9b1f994ec9de5577d6ed84113d9736e`.
It contains these version-pinned upstream source candidates and a
`MANIFEST.json` with their SHA-256 values:

- Qt Base 6.9.3;
- Qt Image Formats 6.9.3;
- Qt SVG 6.9.3;
- Qt for Python `pyside-setup` 6.9.3;
- Mesa 11.2.2.

The archive passes ZIP integrity validation, and each included source archive
matches its expected hash in the packager. These are source candidates for
review, not verified corresponding source for every DLL, plugin, extension,
patch or build option in the Windows candidate. The archive is a separate
companion asset; it is not embedded in the Windows installer or portable ZIP
and is not a public release asset at this time.

## Distribution review still required

The available evidence is technical and does not establish license
compliance. Before publishing a future release, identify and document the
applicable license route for each distributed Qt/PySide6 component, provide
the corresponding source and notices required by that route, and verify the
recipient's practical ability to replace/relink applicable libraries. The
existing CI compatibility test changes a copied Qt DLL's version resource; it
is not a test of a rebuilt or functionally modified library. The exact
OpenSSL 3.5.9 source/package provenance also remains unresolved.

The concrete release-review items are: identify the applicable license for
each shipped Qt/PySide module and plugin (the wheel's `OR` expression does not
choose one); obtain matching source and modification/build records rather
than relying on the candidate archive alone; include the complete license
texts and notices for the chosen route (the repository has LGPLv3/GPLv3 but
not GPL-2.0 text); provide any required replacement/relink and installation
information; and run a recipient-style replacement test with a functionally
modified compatible library. Review the proprietary LogicSpace restrictions
against any third-party recipient rights and resolve the licensing route
with qualified counsel. Qt's official guidance describes source,
replacement, notice and installation-information expectations for LGPL
distribution, while noting that exact applicability requires case-specific
analysis.

This report does not determine license compliance, establish ownership, or
grant rights in third-party materials.
