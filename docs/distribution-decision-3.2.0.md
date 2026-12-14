# LogicSpace 3.2.0 — Distribution decision record

**Status:** technical evidence for owner and specialist review; not a legal opinion.
**Updated for:** PR #6, Schannel payload promotion after Windows run `49312352569`.
**Public release:** none. PR #6 remains open; no 3.2.0 tag or release was created.

This record summarizes the decision-relevant evidence. The file-level Windows
inventory and provenance details remain in
[`qt-source-and-replacement-3.2.0.md`](qt-source-and-replacement-3.2.0.md)
and [`third-party-provenance-3.2.0.md`](third-party-provenance-3.2.0.md).

## Confirmed facts

- The Windows Schannel packaging experiment passed in run
  [49312352569](https://github.com/Kuattt/LogicSpace-/actions/runs/49312352569)
  on commit `5a0942cfeba83aceb81b214a3e8975af46c03df2`. Qt Network used
  Schannel for HTTPS with certificate validation enabled; the tested package
  omitted `qopensslbackend.dll`, `libcrypto-3-x64.dll`, and
  `libssl-3-x64.dll`, while retaining `qschannelbackend.dll` and CPython's
  separate OpenSSL DLLs. The Windows suite passed 416 tests with one skip;
  portable and installed application startup, installer payload verification,
  and user-data preservation passed. The updater's Python `urllib` HTTPS test
  also passed. This was a separate CI candidate, not a public release asset.
- PR #6 now selects that Schannel composition for the standard Windows ZIP
  and installer instead of building a second variant. Its Windows job builds
  and validates the standard outputs; check the result and artifact hashes on
  the resulting PR commit before treating them as validated release
  candidates. No public 3.2.0 assets exist.
- The build input is MySQL Community Server 8.4.13 x64 MSI from
  `https://cdn.mysql.com/Downloads/MySQL-8.4/mysql-8.4.13-winx64.msi`, SHA-256
  `5d568c5d6525a0297c20ea3293ec221973413026ed763503237b953d5de77c37`.
  The run's acquisition record reports a valid Authenticode chain, publisher
  `Oracle America, Inc.`, MSI extraction method, source paths, sizes, and DLL
  hashes. It records the package signer; it does not establish the author or
  source build of OpenSSL.
- The extracted `libcrypto-3-x64.dll` and `libssl-3-x64.dll` match their
  expected SHA-256 values and the staged files and PyInstaller TOC entries.
  Binary strings identify OpenSSL 3.5.9. The exact OpenSSL source revision,
  patches, build configuration, toolchain, and FIPS status remain unknown.
  They are retained in build provenance only and removed from the selected
  Windows release payload.
- The recorded raw Windows PyInstaller stage contains Qt 6.9.3,
  PySide6-Essentials 6.9.3, shiboken6 6.9.3, and the modules/plugins listed
  in the companion inventory. The selected release payload removes the three
  Qt OpenSSL files described above. Installed package records identify
  package-file relationships. The Qt
  source candidate archive is intact (SHA-256
  `a5ed880900ff8e1fb1ba2b323d3bf0d0e9b1f994ec9de5577d6ed84113d9736e`) and
  contains Qt Base, Qt Image Formats, Qt SVG, PySide `pyside-setup`, and Mesa
  source archives. It has not been shown to correspond to every distributed
  binary and is not called “Corresponding Source.”
- The repository includes LGPL-3.0, GPL-3.0, and Apache-2.0 texts, but no
  GPL-2.0 text. The source candidate archives contain GPL-2.0, GPL-3.0,
  LGPL-3.0, Qt Commercial, and Qt GPL exception texts; this does not by itself
  satisfy distribution-document requirements or establish which option
  applies to a binary.

## Qt and PySide6 license evidence

The 6.9.3 source candidates contain SPDX declarations for Qt Base headers
(`qtbase/.../src/corelib/global/qglobal.h`,
`.../src/gui/kernel/qguiapplication.h`,
`.../src/widgets/kernel/qwidget.h`, and
`.../src/network/ssl/qsslsocket.h`) and the Windows platform plugin source
`qtbase/.../src/plugins/platforms/windows/main.cpp` in the form
`LicenseRef-Qt-Commercial OR LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only`.
The same expression appears in Qt SVG plugin sources such as
`qtsvg/.../src/plugins/imageformats/svg/main.cpp` and
`.../src/plugins/iconengines/svgiconengine/main.cpp`, and Qt Image Formats
sources such as `qtimageformats/.../src/plugins/imageformats/icns/main.cpp`,
`.../tiff/main.cpp`, and `.../webp/main.cpp`. PySide6's
`pyside-setup/.../sources/pyside6/PySide6/licensecomment.txt` and Shiboken's
`.../sources/shiboken6/libshiboken/basewrapper.cpp` also declare these
alternatives. Installed wheel metadata reports the same open-source `OR`
expression for PySide6 and Shiboken. An `OR` declaration identifies
alternatives; it does not record which licensing grant covers the actual
installed binary or which route LogicSpace is entitled to use. These source
candidates are not matched to the shipped binaries by build records.

| Distributed component group | Upstream evidence | Conditional distribution materials | Missing evidence |
|---|---|---|---|
| Qt Base: Core, Gui, Widgets, Network; Windows platform and other Base plugins | Qt Base 6.9.3 source headers include Commercial / LGPL-3.0 / GPL-2.0 / GPL-3.0 alternatives. This is source-tree evidence, not a per-binary SBOM. | For an LGPL route: applicable full LGPL text, prominent Qt notice/attributions, corresponding source including modifications (or a valid source offer), replacement/relink information, and installation information where required. For a GPL route: the selected full GPL text, applicable Qt exception/notices, corresponding source and other GPL-required materials; compatibility of the covered LogicSpace work needs specialist review. | Exact Windows build SBOM and file-to-component/license map; exact wheel/archive bytes and hashes; source revisions, patches and build configuration; confirmed license route. |
| Qt SVG and SVG/icon plugins | Qt SVG 6.9.3 source candidate has Commercial / LGPL-3.0 / GPL-2.0 / GPL-3.0 declarations on plugin sources. No binary/source match is established. | Materials depend on the confirmed route and any embedded third-party components. | Exact per-file declaration and source/build correspondence for the shipped plugin and module. |
| Qt Image Formats plugins, including TIFF and WebP support | 6.9.3 `icns`, `tiff`, and `webp` plugin source files declare Commercial / LGPL-3.0 / GPL-2.0 / GPL-3.0 alternatives. The source candidate's `src/3rdparty/libtiff/REUSE.toml` declares `libtiff`; `src/3rdparty/libwebp/REUSE.toml` declares BSD-3-Clause. | Qt notices plus applicable libtiff/libwebp texts and attributions if those components are present in the shipped binaries; source and replacement materials according to the selected Qt route. | Exact Windows SBOM / build configuration showing which codecs are linked or bundled and their versions, licenses, and notices. |
| PySide6-Essentials 6.9.3 (`.pyd`, `pyside6.abi3.dll`) | Wheel metadata and `pyside-setup` source state `LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only` (and Qt Commercial is present in source declarations). | Full notices/source/replacement materials for the selected route; GPL texts and Qt exception where applicable. | Exact wheel bytes/hash, per-file license map, binary/source build correspondence, and selected licensing route. |
| Shiboken6 6.9.3 (`.pyd`, `.abi3.dll`) | Its source declaration and wheel metadata state the same open-source alternatives; no route is selected by this audit. | Corresponding materials for the confirmed route, separately checked for Shiboken. | Exact wheel bytes/hash and build/source correspondence; confirmation of applicable route and notices. |
| Mesa software renderer `opengl32sw.dll` | Qt attribution material identifies Mesa/llvmpipe and permissive license texts; the source archive contains Mesa 11.2.2. | Preserve the exact Mesa and included third-party notices required for the actual binary. | Exact Mesa binary version/build, source correspondence, and per-binary third-party inventory. |
| Qt TLS plugins (`qschannelbackend`, `qcertonlybackend`) | Run 49312352569 confirmed Schannel as the active backend in its isolated package. The selected standard payload excludes `qopensslbackend` and the two Qt OpenSSL 3.5.9 DLLs. | Qt plugin notices/source follow the confirmed Qt licensing route. CPython OpenSSL remains a separate runtime dependency. | Verify this PR's standard-package CI result; desktop Windows 10/11 testing remains outstanding. |

The current runtime inventory does not identify a separately named Qt GPL-only
add-on such as Qt Quick 3D or Qt Virtual Keyboard. This is not a definitive
per-binary conclusion: a build-specific SBOM is still needed to map all
components and embedded third-party code. Qt states that some modules are
GPL-only and that LGPL use carries source, replacement/relink, installation
information, and notice conditions; the actual obligations depend on the
selected component and route. See [Qt GPL/LGPL guidance](https://www.qt.io/development/open-source-lgpl-obligations),
[Qt licensing](https://doc.qt.io/qt-6/licensing.html), and
[Qt for Python license inventory](https://doc.qt.io/qtforpython-6/licenses.html).

## LGPL and GPL materials needed

If the rights holder and counsel approve an LGPL route for a component, collect
and verify the complete corresponding source for the exact shipped version,
including patches/build changes, and provide the required license and
third-party notices. Provide user-facing instructions and a practical way to
replace/relink the library and run the resulting application; determine whether
platform installation information is required. The current version-resource
test is not a functional modified-library replacement test.

If a GPL route applies, first identify the exact GPL version and any Qt
exception for each component. Include the full applicable GPL text and
notices, and provide source and other materials required by that route. The
repository currently lacks GPL-2.0 text. Qt's guidance says use of a GPL-only
Qt module requires the application/device to be GPL-licensed; a specialist
must assess the actual components and LogicSpace licensing before selecting
such a route.

The repository's proprietary LogicSpace terms cannot be assumed to narrow
rights granted by third-party licenses. No Qt Commercial entitlement or
commercial agreement was evidenced in this review.

## Schannel experiment status

The controlled Windows CI experiment completed in run `49312352569` on
Windows Server 2022. Its isolated package used Schannel by default, completed
an HTTPS request with certificate validation enabled, and launched the app.
The Windows suite passed 416 tests with no failures or errors and one skip.
Python `urllib` used the separate CPython OpenSSL 3.0.16 runtime and completed
its HTTPS updater request. Installer payload hashes and user-data preservation
checks passed. The run retains the experiment report and package manifests in
CI artifacts.

The exact three-file removal is selected for standard Windows packaging:
`qopensslbackend.dll`, `libcrypto-3-x64.dll`, and `libssl-3-x64.dll` are
excluded; `qschannelbackend.dll` and Python's `libcrypto-3.dll` /
`libssl-3.dll` remain. Run 49312352569 tested the isolated candidate; check
the standard-package workflow result on the resulting PR commit separately.
The experiment does not establish compatibility on desktop Windows 10/11 or
resolve Qt licensing or source correspondence.

## OpenSSL upstream evidence

The selected Windows release payload excludes the MySQL-sourced OpenSSL 3.5.9
DLLs. The following evidence is still needed if a future distribution
includes them; it is not a current payload requirement:

1. OpenSSL 3.5.9 source archive or exact commit corresponding to these MSI DLLs.
2. Patch set and source/build manifest linking that source to the binaries.
3. Build configuration, compiler/toolchain, architecture, and FIPS status.
4. The exact OpenSSL license/NOTICE materials applicable to the MySQL 8.4.13
   MSI's OpenSSL 3.5.9 files. The historical MSI license material observed in
   the audit refers to OpenSSL 3.0 and should not be assumed to settle the
   3.5.9 notice question.

OpenSSL states that its 3.0-and-later releases use Apache License 2.0; this
version-level statement does not prove binary/source correspondence or the
sufficiency of the current package notices. See the [OpenSSL license page](https://www.openssl-library.org/source/license/)
and the [Apache License 2.0 text](https://www.apache.org/licenses/LICENSE-2.0).

## Decisions required before public distribution

1. The rights holder must confirm authority and approve the licensing route for
   each Qt, PySide6, Shiboken, and third-party component, or provide evidence
   of a relevant commercial license.
2. A qualified licensing specialist must review the selected routes, notices,
   source availability, replacement/relink procedure, installation
   information, and compatibility with LogicSpace's proprietary terms.
3. Obtain the exact Qt/PySide build-specific SBOM, wheel and build records; map
   each shipped file to its source, license, third-party notices, and
   corresponding source.
4. Keep the Qt OpenSSL 3.5.9 DLLs excluded. If a future release includes
   them, first resolve their source/build provenance and version-specific
   MySQL MSI notices; do not represent source materials as corresponding
   without evidence.
5. If relying on LGPL replacement, complete the functional modified-library
   replacement/relink test and provide usable instructions and required
   materials. The Schannel experiment is complete on Windows Server 2022;
   desktop Windows 10/11 validation remains necessary for the advertised
   client platforms.
6. Recheck the final release candidate's packaged notice/source files and
   hashes after the licensing decisions; current CI success does not certify
   licensing completeness.

## Decision

**NOT READY for public distribution.** The Schannel runtime test passed on the
hosted Windows Server runner, and the Qt OpenSSL 3.5.9 DLLs are excluded from
the selected payload. The promoted standard-package CI run, desktop Windows
10/11 testing, applicable Qt/PySide6 license route, corresponding-source/build
records, and specialist review remain open. This is a readiness assessment,
not a determination that distribution would be lawful or unlawful.
