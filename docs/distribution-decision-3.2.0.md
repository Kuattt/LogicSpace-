# LogicSpace 3.2.0 — Distribution decision record

**Status:** technical evidence for owner and specialist review; not a legal opinion.
**Prepared against:** PR #6, commit `1e9ba590312f0aa6ac652843651bacbc4795472c`.
**Public release:** none. PR #6 remains open; no 3.2.0 tag or release was created.

This record summarizes the decision-relevant evidence. The file-level Windows
inventory and provenance details remain in
[`qt-source-and-replacement-3.2.0.md`](qt-source-and-replacement-3.2.0.md)
and [`third-party-provenance-3.2.0.md`](third-party-provenance-3.2.0.md).

## Confirmed facts

- CI for this commit passed on Ubuntu, Website, and Windows x64. Windows run
  [49148238600](https://github.com/Kuattt/LogicSpace-/actions/runs/49148238600)
  acquired the pinned MySQL MSI, built the Portable ZIP and installer, verified
  their payloads, and uploaded distribution and provenance artifacts
  separately. These are CI candidates, not public release assets.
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
- The Windows candidate contains Qt 6.9.3, PySide6-Essentials 6.9.3,
  shiboken6 6.9.3, and the modules/plugins listed in the companion inventory.
  Installed package records identify package-file relationships. The Qt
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
| Qt TLS plugins (`qopensslbackend`, `qschannelbackend`, `qcertonlybackend`) | The Windows candidate includes all three. The OpenSSL backend dynamically resolves the separately staged OpenSSL DLLs. | Qt plugin notices/source follow the confirmed Qt licensing route; OpenSSL materials are separate. | Active backend and feature use were not tested in a real Windows Schannel experiment. |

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

**Not performed.** This audit ran on Linux and found no `pwsh`, Windows
PowerShell, Wine, or Windows host. Existing Windows CI evidence shows the
candidate carries both Qt OpenSSL and Schannel plugins; it does not show which
backend a live Qt TLS request selects. Static source review found no direct
LogicSpace Qt TLS call and the updater uses Python `urllib`, but that is not a
runtime test.

Do not remove `qopensslbackend.dll` or either OpenSSL DLL on this evidence.
The controlled Windows test should compare an unchanged baseline against an
isolated copy with `qopensslbackend.dll` and the Qt-specific
`libcrypto-3-x64.dll` / `libssl-3-x64.dll` removed. Retain Python's separate
`libcrypto-3.dll` / `libssl-3.dll` runtime files. Record
`QSslSocket::activeBackend()` and successful certificate-validated HTTPS
requests through Qt Network in both configurations, then separately exercise
the real updater path through Python `urllib`. Also test startup and core GUI
functions. Only a passing comparison can support a future packaging decision;
it does not resolve license or source correspondence.

## OpenSSL upstream evidence still required

Request from the MySQL package producer or other authoritative upstream:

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
4. Resolve OpenSSL 3.5.9 source/build provenance and the version-specific
   MySQL MSI notices, or retain the issue as unresolved and do not represent
   the source materials as corresponding.
5. If relying on LGPL replacement, complete the functional Windows
   replacement/relink test and publish usable instructions and required
   materials. If considering Schannel-only packaging, first complete the
   controlled before/after Windows compatibility experiment above.
6. Recheck the final release candidate's packaged notice/source files and
   hashes after the licensing decisions; current CI success does not certify
   licensing completeness.

## Decision

**NOT READY for public distribution.** CI and the pinned MySQL MSI-to-staging
chain are technically verified for this candidate. The applicable Qt/PySide6
license route, exact corresponding source/build records, OpenSSL 3.5.9 source
and notice evidence, and Windows replacement/Schannel runtime evidence remain
open. This is a readiness assessment, not a determination that distribution
would be lawful or unlawful.
