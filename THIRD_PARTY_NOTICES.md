# LogicSpace 3.2.0 — third-party notices and release inventory (preparation draft)

**Release review document, not a certificate of license compliance.** This
inventory is being prepared for LogicSpace 3.2.0 Linux source and Windows x64
packages. No 3.2.0 distribution has been built or published yet. Historical
3.1.0 evidence is identified as such and must not be assumed to describe a
future 3.2.0 binary until that artifact is checked. The 3.1.0 Windows portable
ZIP was verified against the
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
| Python 3.12.10 runtime | The verified Windows release uses CPython 3.12.10 x64 and contains `python312.dll`, `python3.dll`, extension modules and standard library files. Linux source ZIP does not bundle Python. | Python Software Foundation License Version 2 and incorporated-software notices: [Python 3.12 license](https://docs.python.org/3.12/license.html); a copy of the upstream 3.12-branch `LICENSE` is in [`licenses/Python-3.12.txt`](licenses/Python-3.12.txt). | Retain the license and applicable incorporated-software notices with the package. |
| PySide6-Essentials 6.9.3 and shiboken6 6.9.3 | Bundled in Windows; on Linux, `install.sh` installs `PySide6-Essentials>=6.7,<7` when needed, so the installed version can differ. The earlier Windows CI candidate comparison found 36 DLL/PYD files identical to the PySide6-Essentials 6.9.3 wheel and 5 identical to the shiboken6 6.9.3 wheel; that comparison is documented in [historical binary provenance](docs/windows-binary-provenance-3.1.0.md) and is not by itself a complete mapping for every file in the verified public package. | Wheel metadata states `LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only`; [Qt for Python licensing](https://doc.qt.io/qtforpython-6/), [package contents](https://doc.qt.io/qtforpython-6/package_details.html), [third-party licenses](https://doc.qt.io/qtforpython-6/licenses.html). Full LGPLv3 and GPLv3 texts are in [`licenses/`](licenses/); a GPL-2.0 text is not currently included. | The applicable licensing route is not identified by the `OR` metadata alone. Map shipped files to exact wheel/build records and complete specialist review of applicable source/access and modified-library replacement requirements. |
| Qt 6.9.3 | The Windows package includes `Qt6Core.dll`, `Qt6Gui.dll`, `Qt6Widgets.dll`, `Qt6Network.dll`, `Qt6Svg.dll` and Qt plugins. Linux source ZIP has no Qt binaries. | [Qt 6.9 licensing](https://doc.qt.io/archives/qt-6.9/licensing.html), [Qt 6.9.3 third-party code](https://doc.qt.io/archives/qt-6.9/licenses-used-in-qt.html), [Qt LGPL obligations](https://www.qt.io/development/open-source-lgpl-obligations). The package includes an [overinclusive appendix of 51 official Qt 6.9.3 attribution texts](licenses/Qt-6.9.3-attributions.txt). A separate same-release source asset is described in [replacement instructions](docs/qt-source-and-replacement-3.1.0.md). | Match the **shipped** modules/plugins to Qt's exact build SBOM; the appendix alone does not establish what was compiled into the wheel. |
| CPython OpenSSL DLLs | OpenSSL 3.0.16 in the verified Windows release, used with CPython 3.12.10 x64: `libcrypto-3.dll` SHA-256 `ccfffddcd3defb8d899026298af9af43bc186130f8483d77e97c93233d5f27d7`; `libssl-3.dll` SHA-256 `007142039f04d04e0ed607bda53de095e5bc6a8a10d26ecedde94ea7d2d7eefe`. | SHA-256 matches both DLLs to CPython binary dependency package `python/cpython-bin-deps`, tag `openssl-bin-3.0.16.2`. Its binary dependency package contains a separate `amd64/LICENSE.txt` with Apache License 2.0 text. OpenSSL 3.x license: [official OpenSSL license](https://openssl-library.org/source/license/index.html). LogicSpace includes a general copy at [`licenses/Apache-2.0.txt`](licenses/Apache-2.0.txt). | Binary package correspondence is confirmed; legal sufficiency of the current notice and whether to include the package-specific `LICENSE.txt` separately have not been determined. See the [provenance audit](docs/third-party-provenance-3.1.0.md). |
| Qt TLS OpenSSL DLLs | In the verified Windows 3.1.0 package, `libcrypto-3-x64.dll` SHA-256 `d51f2b081e5ac0f94c2bf15650a6b55cf48da1de8c313c9f90003d9ed08ccc9e` and `libssl-3-x64.dll` SHA-256 `a2cb46897a5365a740c8f898bf1b9119ba23f01807ad0ba1efb69a9997b43ba0` were extracted from `mysql-8.4.13-winx64.msi`, the confirmed MySQL Community Server 8.4.13 x64 MSI package. The MSI SHA-256 is `5d568c5d6525a0297c20ea3293ec221973413026ed763503237b953d5de77c37`; its verified MySQL Release Engineering GPG key fingerprint is `BCA43417C3B485DD128EC6D4B7B3B788A8D3785C`. Binary strings identify OpenSSL 3.5.9. `qopensslbackend.dll` dynamically resolves symbols from these DLL names; `libssl-3-x64.dll` imports `libcrypto-3-x64.dll`. The PDB path includes `openssl-3.5.9-export-6120718`; PE certificate metadata subject is `Oracle America, Inc.`. These are metadata indicators and do not establish Oracle as the DLL supplier. | OpenSSL 3.0 and later releases use Apache License 2.0 according to the [official OpenSSL license page](https://openssl-library.org/source/license/index.html). The MySQL MSI's extracted `F.LICENSE` includes Apache 2.0 text and an OpenSSL component notice; the project includes the general [Apache-2.0 license text](licenses/Apache-2.0.txt). | The package origin and binary version are identified, but the exact OpenSSL source commit, patches and build configuration remain unknown. The package license's OpenSSL version wording should be checked against the 3.5.9 binary. The exact relevant `F.LICENSE` notice has not been added as a separate project file; specialist review must determine the required notice material before publication. This evidence concerns 3.1.0; provenance must be re-collected for the final 3.2.0 binaries. See [3.2.0 provenance notes](docs/third-party-provenance-3.2.0.md). |
| Microsoft Visual C++ Runtime and Windows API-set/UCRT DLLs | The Windows build script removes matching runtime DLLs from the stage. The user must install the official Visual C++ Redistributable x64 separately; Windows 10/11 supplies the UCRT. The final package inventory should be checked whenever a new Windows build is produced. | [Microsoft deployment guidance](https://learn.microsoft.com/en-us/cpp/windows/redistributing-visual-cpp-files), [official Redistributable download](https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist), [Qt deployment guidance](https://doc.qt.io/qt-6/windows-deployment.html). | Do not reintroduce copies from a wheel or build machine without confirming redistribution rights. |
| Software OpenGL runtime | `PySide6/opengl32sw.dll` is present in the verified Windows release. A historical CI candidate comparison found the file byte-identical to the PySide6-Essentials 6.9.3 Windows wheel; do not treat that earlier comparison as a complete provenance record for the final release. The binary contains `Mesa 11.2.2` and `llvmpipe` strings. | [Qt 6.9 identifies the prebuilt Windows software OpenGL DLL as Mesa llvmpipe](https://doc.qt.io/archives/qt-6.9/qt-attribution-llvmpipe.html) and lists MIT and Boost Software License 1.0 notices; the [attribution text](licenses/Mesa-llvmpipe-attribution.txt) is included in the package. | Verify the exact Mesa/LLVM source and build provenance and all applicable notices before publication. |
| PyInstaller 6.22.3 bootloader | Used to build `LogicSpace.exe` in the Windows package; the build tool itself is not shipped. | [PyInstaller license and bootloader exception](https://pyinstaller.org/en/stable/license.html). The published exception permits applications built with PyInstaller under their own terms, subject to dependency licenses. | Confirm the final build uses the pinned version and no modified PyInstaller bootloader. |
| NSIS installer stub | `LogicSpace-Setup.exe` is built using NSIS with its zlib compressor; the full NSIS build tool is not shipped. | [Official NSIS license](https://nsis.sourceforge.io/Docs/AppendixI.html): the installer code and zlib module use the zlib/libpng license. Its [notice and license text](licenses/NSIS-zlib-license.txt) are included. | Verify the CI-installed NSIS version and that the generated installer contains no other compression module. |
| External HDL tools | Icarus Verilog, Yosys, Verilator, GTKWave and Bubblewrap are optional system tools; they are not included in the Windows or Linux source packages. | Their own licenses remain applicable to separately installed copies. | Re-audit if any tool is later bundled. |

The verified Windows release contains additional Qt image/platform/TLS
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
binary package is identified by hash; the MySQL MSI package origin for the
3.1.0 OpenSSL 3.5.9 DLLs is now recorded, while exact OpenSSL source/build
correspondence and a complete final binary-to-license mapping remain
unresolved. See [`docs/third-party-provenance-3.2.0.md`](docs/third-party-provenance-3.2.0.md).
