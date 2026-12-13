# LogicSpace 3.2.0 — third-party notices and release inventory (preparation draft)

**Release review document, not a certificate of license compliance.** This
inventory is being prepared for LogicSpace 3.2.0 Linux source and Windows x64
packages. CI candidate distributions were built and checked for main commit
`69bbaa02aead439089614f95b6b0a85ff3820a96`; no 3.2.0 GitHub Release assets
have been published. Candidate evidence is summarized in
[`docs/third-party-provenance-3.2.0.md`](docs/third-party-provenance-3.2.0.md).
These candidates do not replace a fresh build from the final release commit.
Historical 3.1.0 evidence is identified as such and must not be assumed to
describe every 3.2.0 binary until that artifact is checked. The 3.1.0 Windows
portable ZIP was verified against the
public release asset and the matching successful CI artifact. The initial
[3.1.0 OpenSSL provenance audit](docs/third-party-provenance-3.1.0.md) is
supplemented by the MySQL MSI evidence recorded in the 3.2.0 preparation
document. This document
records known component evidence and remaining gaps, not a complete binary-to-
license mapping or a certification of compliance.

The [LogicSpace license](LICENSE.md) concerns only original LogicSpace
materials to the extent the rights holder can license them. It does not
relicense the components below. That document is currently a **draft**.

## Components and applicable materials

| Component | Distribution / evidence | License information and official source | Release action |
| --- | --- | --- | --- |
| Python 3.12.10 runtime | The Windows 3.2.0 CI candidate uses CPython 3.12.10 x64 and includes `python312.dll`, `python3.dll`, extension modules and standard library files. Linux source ZIP does not bundle Python. | Python Software Foundation License Version 2 and incorporated-software notices: [Python 3.12 license](https://docs.python.org/3.12/license.html); a copy of the upstream 3.12-branch `LICENSE` is in [`licenses/Python-3.12.txt`](licenses/Python-3.12.txt). | Retain the license and applicable incorporated-software notices with any future package. |
| PySide6-Essentials 6.9.3 and shiboken6 6.9.3 | The 3.2.0 Windows CI candidate inventory records these package versions and maps shipped files to installed package RECORD entries where available. It includes QtCore, QtGui, QtNetwork, QtWidgets, Shiboken, platform/image/TLS plugins and other files; see [3.2.0 provenance](docs/third-party-provenance-3.2.0.md). On Linux, `install.sh` installs `PySide6-Essentials>=6.7,<7` when needed, so the installed version can differ. | Wheel metadata states `LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only`; see [Qt for Python licensing](https://doc.qt.io/qtforpython-6/), [package contents](https://doc.qt.io/qtforpython-6/package_details.html), and [third-party licenses](https://doc.qt.io/qtforpython-6/licenses.html). Full LGPLv3 and GPLv3 texts are in [`licenses/`](licenses/); a GPL-2.0 text is not currently included. | The metadata's `OR` expression does not establish which licensing route applies to each binary or the rights held by this project. Preserve package-specific notices and resolve applicable source, replacement and installation-information requirements with a specialist. |
| Qt 6.9.3 | The 3.2.0 Windows CI candidate includes Qt6Core, Qt6Gui, Qt6Widgets, Qt6Network and Qt6Svg, plus platform, image-format, network-information, style and TLS plugins. Linux source ZIP has no Qt binaries. | [Qt 6.9 licensing](https://doc.qt.io/archives/qt-6.9/licensing.html), [Qt 6.9.3 third-party code](https://doc.qt.io/archives/qt-6.9/licenses-used-in-qt.html), and [Qt LGPL obligations](https://www.qt.io/development/open-source-lgpl-obligations). The project includes an overinclusive appendix of 51 official attribution texts at [`licenses/Qt-6.9.3-attributions.txt`](licenses/Qt-6.9.3-attributions.txt). A locally prepared companion archive contains five version-pinned source candidates and a manifest; it is not a public asset, and its presence does not prove correspondence to every packaged binary. | Match shipped modules/plugins to the exact Qt/PySide build records or SBOM. The `OR` metadata and attribution appendix do not select a license route or establish complete binary-to-source correspondence. |
| CPython OpenSSL DLLs | The 3.2.0 Windows CI candidate contains `libcrypto-3.dll` SHA-256 `ccfffddcd3defb8d899026298af9af43bc186130f8483d77e97c93233d5f27d7` and `libssl-3.dll` SHA-256 `007142039f04d04e0ed607bda53de095e5bc6a8a10d26ecedde94ea7d2d7eefe`; CI records source-to-stage hash matches. In the 3.1.0 audit, these hashes were matched to CPython binary dependency package `python/cpython-bin-deps`, tag `openssl-bin-3.0.16.2`, associated with CPython 3.12.10 x64. The 3.2.0 run's package lookup is `UNKNOWN` for both. | The historical CPython binary dependency package contains a separate `amd64/LICENSE.txt` with Apache License 2.0 text. OpenSSL 3.x license: [official OpenSSL license](https://www.openssl-library.org/source/license/). LogicSpace includes a general copy at [`licenses/Apache-2.0.txt`](licenses/Apache-2.0.txt). | The 3.1.0 package/hash evidence must not be treated as package-origin proof for the 3.2.0 candidate merely because hashes match. Confirm the actual 3.2.0 source/package and decide with specialist review whether the package-specific notice should accompany a future release. See the [3.2.0 provenance record](docs/third-party-provenance-3.2.0.md). |
| Qt TLS OpenSSL DLLs | The PR #6 Windows candidate (run `49139844421`) has raw PyInstaller TOCs naming `C:\Program Files\MySQL\MySQL Server 8.4\bin\libcrypto-3-x64.dll` and `...\libssl-3-x64.dll`; their staged hashes are `d51f2b081e5ac0f94c2bf15650a6b55cf48da1de8c313c9f90003d9ed08ccc9e` and `a2cb46897a5365a740c8f898bf1b9119ba23f01807ad0ba1efb69a9997b43ba0`. The runner image inventory identifies MySQL 8.4.13.0, and both hashes match the earlier extracted MySQL Community Server 8.4.13 x64 MSI (`5d568c5d6525a0297c20ea3293ec221973413026ed763503237b953d5de77c37`). This strongly identifies the current CI source as the runner's preinstalled MySQL 8.4.13 distribution; that run did not retain its own MSI hash. Binary strings identify OpenSSL 3.5.9. `qopensslbackend.dll` is a separate PySide6 wheel file and dynamically resolves these DLL names; `libssl-3-x64.dll` imports `libcrypto-3-x64.dll`. | OpenSSL 3.x uses Apache License 2.0 according to the [official OpenSSL license page](https://openssl-library.org/source/license/index.html). The historical MySQL MSI's `F.LICENSE` has Apache 2.0 text and an OpenSSL notice referring to OpenSSL 3.0; the project includes the general [Apache-2.0 license text](licenses/Apache-2.0.txt). | The source installation/package is now identified with strong technical evidence, but exact OpenSSL source commit, patches and build configuration remain unknown. The current workflow still depends on the hosted image; PR #6 adds a fixed MSI URL/hash, Authenticode publisher verification, administrative extraction, DLL hash checks and a separate acquisition record, pending a successful Windows run. Preserve the exact MySQL/OpenSSL package notices and obtain specialist review of the MSI's component terms; do not treat this inventory as legal clearance. |
| Microsoft Visual C++ Runtime and Windows API-set/UCRT DLLs | The Windows build script removes matching runtime DLLs from the stage. The user must install the official Visual C++ Redistributable x64 separately; Windows 10/11 supplies the UCRT. The final package inventory should be checked whenever a new Windows build is produced. | [Microsoft deployment guidance](https://learn.microsoft.com/en-us/cpp/windows/redistributing-visual-cpp-files), [official Redistributable download](https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist), [Qt deployment guidance](https://doc.qt.io/qt-6/windows-deployment.html). | Do not reintroduce copies from a wheel or build machine without confirming redistribution rights. |
| Software OpenGL runtime | The 3.2.0 Windows CI candidate includes `PySide6/opengl32sw.dll`; binary strings identify Mesa 11.2.2 and llvmpipe. Prior wheel comparison evidence exists for an earlier candidate, but does not independently establish the package identity for this run. | [Qt 6.9 identifies the prebuilt Windows software OpenGL DLL as Mesa llvmpipe](https://doc.qt.io/archives/qt-6.9/qt-attribution-llvmpipe.html) and lists MIT and Boost Software License 1.0 notices; the [attribution text](licenses/Mesa-llvmpipe-attribution.txt) is included in the candidate documents. | Verify exact source/build provenance and applicable notices before publication. |
| PyInstaller 6.22.3 bootloader | Used to build `LogicSpace.exe` in the Windows package; the build tool itself is not shipped. | [PyInstaller license and bootloader exception](https://pyinstaller.org/en/stable/license.html). The published exception permits applications built with PyInstaller under their own terms, subject to dependency licenses. | Confirm the final build uses the pinned version and no modified PyInstaller bootloader. |
| NSIS installer stub | `LogicSpace-Setup.exe` is built using NSIS with its zlib compressor; the full NSIS build tool is not shipped. | [Official NSIS license](https://nsis.sourceforge.io/Docs/AppendixI.html): the installer code and zlib module use the zlib/libpng license. Its [notice and license text](licenses/NSIS-zlib-license.txt) are included. | Verify the CI-installed NSIS version and that the generated installer contains no other compression module. |
| External HDL tools | Icarus Verilog, Yosys, Verilator, GTKWave and Bubblewrap are optional system tools; they are not included in the Windows or Linux source packages. | Their own licenses remain applicable to separately installed copies. | Re-audit if any tool is later bundled. |

The Windows CI candidate contains additional Qt image/platform/TLS
plugins and Python extension modules. Qt and Python include further material;
the links above identify upstream inventories, **not** a completed file-by-file
mapping of every shipped binary and applicable notice. The package must not be
described as fully cleared on the basis of this inventory alone.

## LogicSpace assets needing rights confirmation

- Application icons: `resources/logicspace.svg` and `resources/logicspace.png`.
- Screenshots: `docs/screenshots/workspace.png` and `docs/screenshots/hdl-editor.png`.
- Example circuits, Assembly, machine-code images and HDL under `examples/`.
- Original application code, documentation and any adapted or contributed snippets.

The project history alone does not establish exclusive rights to every asset.
See [the rights-review checklist](docs/licensing-review-3.1.0.md) before
approving the LogicSpace license for the new release.

## LGPLv3 review before Windows publication

The proposed proprietary LogicSpace terms must not restrict rights in the
separately licensed Qt/PySide6 libraries. The Windows build uses separate
DLLs/PYD files. The CI test checked startup after replacing `Qt6Core.dll`
with a copy whose version resource had been changed in a copied portable
extraction. It did not test replacement with a rebuilt or functionally modified
library. The test does not prove that arbitrary modified builds will work. The
source archive and replacement instructions are described in
[`docs/qt-source-and-replacement-3.1.0.md`](docs/qt-source-and-replacement-3.1.0.md).
The final
distribution also needs the appropriate notices, license texts, complete
corresponding library source or compliant offer, and any installation
information required by the applicable LGPLv3 terms. This document does
not claim these obligations are already satisfied.

The `licenses/` copies are provided for review and distribution preparation;
they are **not** the LogicSpace project license. The GNU and Apache texts were
copied from Ubuntu's standard `common-licenses` files; the Python text was
retrieved from the official CPython 3.12 branch. The CPython OpenSSL 3.0.16
binary package is identified by hash in the historical 3.1.0 audit. The
3.2.0 PR #6 candidate's OpenSSL 3.5.9 DLL source paths point to the hosted
runner's MySQL 8.4.13 installation and match files from the historical MSI;
the per-run MSI hash was not retained. The pinned acquisition step in CI run
49144953961 reported successful MSI hash, Authenticode/publisher, extraction
and DLL hash checks, but the workflow then failed before uploading its
acquisition record or building distributions. Exact OpenSSL source/build
correspondence, the selected Qt/PySide licensing route and a complete final
binary-to-license mapping remain unresolved. See
[`docs/third-party-provenance-3.2.0.md`](docs/third-party-provenance-3.2.0.md).
