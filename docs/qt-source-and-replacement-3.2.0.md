# Qt/PySide6 source and replacement information — LogicSpace 3.2.0

**Status:** Release preparation. The Windows/Linux files listed below are
GitHub Actions CI candidates from main commit
`69bbaa02aead439089614f95b6b0a85ff3820a96`, not public 3.2.0 Release assets.
The prepared source archive is a separate local companion candidate. Neither
it nor the application candidates are published by this document.

## Components observed in the Windows CI candidate

The provenance artifact for [PR #6 Windows run 49139844421](https://github.com/Kuattt/LogicSpace-/actions/runs/49139844421)
reports Qt 6.9.3, PySide6-Essentials 6.9.3, shiboken6 6.9.3, CPython 3.12.10
x64 and PyInstaller 6.22.3. Its staged inventory contains the following
Qt/PySide-related files. “Source candidate” names a version-pinned archive in
the separate local source candidate ZIP; it is not a binary-to-source match.

| Observed raw-stage file(s) | Package recorded by installed `RECORD` | Qt component / source candidate | License evidence | Binary-to-source match |
| --- | --- | --- | --- | --- |
| `PySide6/Qt6Core.dll`, `Qt6Gui.dll`, `Qt6Widgets.dll`, `Qt6Network.dll` | `PySide6_Essentials` 6.9.3 | Qt Base 6.9.3 candidate | Wheel metadata: `LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only`; applicable option per binary unresolved | No |
| `PySide6/Qt6Svg.dll` | `PySide6_Essentials` 6.9.3 | Qt SVG 6.9.3 candidate | Same unresolved wheel expression; component-specific route not established | No |
| `PySide6/QtCore.pyd`, `QtGui.pyd`, `QtWidgets.pyd`, `QtNetwork.pyd`, `pyside6.abi3.dll` | `PySide6_Essentials` 6.9.3 | Qt for Python `pyside-setup` 6.9.3 candidate | Same unresolved wheel expression | No |
| `shiboken6/Shiboken.pyd`, `shiboken6.abi3.dll` | `shiboken6` 6.9.3 | Qt for Python `pyside-setup` 6.9.3 candidate | Wheel metadata: `LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only`; applicable option unresolved | No |
| `plugins/platforms/qwindows.dll`, `qminimal.dll`, `qoffscreen.dll`, `qdirect2d.dll` | `PySide6_Essentials` 6.9.3 | Qt Base 6.9.3 candidate | Component-specific Qt route not established from package metadata | No |
| `plugins/imageformats/qgif.dll`, `qico.dll`, `qjpeg.dll` | `PySide6_Essentials` 6.9.3 | Qt Base 6.9.3 candidate | Component-specific Qt route not established | No |
| `plugins/imageformats/qicns.dll`, `qtga.dll`, `qtiff.dll`, `qwbmp.dll`, `qwebp.dll` | `PySide6_Essentials` 6.9.3 | Qt Image Formats 6.9.3 candidate | Component-specific Qt/third-party terms not established | No |
| `plugins/imageformats/qsvg.dll`, `plugins/iconengines/qsvgicon.dll` | `PySide6_Essentials` 6.9.3 | Qt SVG 6.9.3 candidate | Component-specific Qt route not established | No |
| `plugins/generic/qtuiotouchplugin.dll`, `plugins/networkinformation/qnetworklistmanager.dll`, `plugins/styles/qmodernwindowsstyle.dll` | `PySide6_Essentials` 6.9.3 | Qt Base 6.9.3 candidate | Component-specific Qt route not established | No |
| `plugins/tls/qcertonlybackend.dll`, `qschannelbackend.dll` | `PySide6_Essentials` 6.9.3 | Qt Base 6.9.3 candidate | Component-specific Qt route not established | No |
| `PySide6/opengl32sw.dll` | `PySide6_Essentials` 6.9.3 | Mesa 11.2.2 candidate; Qt attribution identifies Mesa/llvmpipe | Qt attribution lists MIT and Boost Software License 1.0 materials; exact binary/build mapping not established | No |

The table describes the full PyInstaller-collected set in run 49139844421.
The later Schannel experiment and selected packaging configuration exclude
`plugins/tls/qopensslbackend.dll` and the separate MySQL MSI OpenSSL 3.5.9
DLLs from the Windows release payload. They remain visible in build provenance
as collected inputs, not in the selected release inventory.

The source and staging paths for these package-record matches are in the
preserved provenance artifact; the pip report records the PyPI source and a
reported wheel archive hash, but the wheel bytes were not retained for an
independent archive-hash check. The report establishes the installed package
file matches, not that the source candidate ZIP produced those binaries.

The source candidate ZIP passed ZIP and pinned-member hash checks. It contains
Qt Base, Qt Image Formats, Qt SVG, PySide `pyside-setup`, and Mesa archives.
It does not contain the corresponding MySQL MSI package records, OpenSSL
3.5.9 source/build records, Qt/PySide binary build configurations, applied
patch manifests, or a build-specific SBOM. Thus it is not labelled
“Corresponding Source.”

## Code-level plugin-use observations

Static inspection finds direct application use of QtCore, QtGui and
QtWidgets. The Windows platform plugin `qwindows.dll` is required for the
normal GUI; CI launches with `QT_QPA_PLATFORM=offscreen`, which explains the
test environment's use of `qoffscreen.dll`. The application sets the built-in
`Fusion` style. No direct `PySide6.QtNetwork`/`QSslSocket` or `PySide6.QtSvg`
imports were found; the update check uses Python `urllib`, and the app icon is
PNG. PyInstaller nevertheless collected QtNetwork, SVG, image, style and TLS
plugins. Static search does not prove a plugin is never loaded dynamically;
none is removed by this audit.

## Licensing status and notices

PySide6-Essentials and shiboken6 wheel metadata reports
`LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only`. That expression describes
available license alternatives but does not establish which option covers a
particular binary or what licensing route LogicSpace has selected. Qt also
contains modules/plugins and third-party components with component-specific
terms. Qt's documentation states that some modules are GPL-only and that the
exact modules and third-party material must be reviewed individually.

The repository includes LGPL-3.0 and GPL-3.0 texts, Qt 6.9.3 attribution
material and third-party notices. It currently does not include a GPL-2.0
license text. If the GPL-2.0 alternative is selected for any distributed
component, obtain and include the applicable full text and any component
exceptions/notices from the authoritative upstream package. The candidate Windows package includes the common documents
listed by `release_document_manifest.py`; the GitHub Actions source and
Windows candidate artifacts passed their respective manifest/build checks.
This does not determine which license terms apply or certify completeness of
the required notices/source for every shipped component.

Official guidance describes, among other things, providing complete
corresponding source (including modifications) or an appropriate written
offer, preserving a user's ability to replace/relink applicable libraries,
providing required installation information and license notices, and not
contractually restricting rights granted by the selected license. The
precise requirements depend on the applicable component/license route and
need specialist review. The proprietary LogicSpace draft cannot be treated
as overriding rights granted by third-party licenses.

References: [Qt GPL/LGPL obligations](https://www.qt.io/development/open-source-lgpl-obligations),
[Qt licensing and SBOM information](https://doc.qt.io/qt-6/licensing.html),
[Qt for Python license inventory](https://doc.qt.io/qtforpython-6/licenses.html).

## Prepared source candidate archive

`Qt-sources-6.9.3.zip` is a separate companion candidate with SHA-256
`a5ed880900ff8e1fb1ba2b323d3bf0d0e9b1f994ec9de5577d6ed84113d9736e`. Its
manifest covers verified upstream archives for Qt Base, Qt Image Formats, Qt
SVG, PySide `pyside-setup`, and Mesa 11.2.2. Each embedded archive was checked
against its pinned SHA-256 and the ZIP integrity test passed.

The source set is a candidate collection, not a demonstrated source bundle
for every Qt/PySide DLL, extension module, plugin, patch or compile option in
the Windows candidate. It is not included in the installer or portable ZIP.
It should only accompany a future public release as a separate asset after
review of source correspondence and the applicable licensing route.

## Evidence still needed from upstream

Request or preserve the following before treating the candidate source set as
complete distribution material:

- **Qt / Qt for Python:** an SPDX SBOM or equivalent for the exact Windows
  Qt 6.9.3 and PySide6 6.9.3 binaries, including per-file/module/plugin
  license, source repository revision, checksums and third-party components;
  the actual wheel files and their SHA-256/RECORD; source commit identifiers,
  patches and build/configuration records for the released binaries; and all
  applicable component license and attribution texts.
- **MySQL / OpenSSL:** the selected Windows release payload excludes the
  MySQL-sourced OpenSSL 3.5.9 DLLs. If a future distribution includes them,
  obtain the exact MSI component inventory and OpenSSL notices, source
  revision/archive, patches, build flags, and compiler/toolchain records from
  the upstream producer. The previously observed MSI notice referred to
  OpenSSL 3.0 and must not be treated as a version-specific notice for 3.5.9.
- **License texts:** confirm the license option applicable to every shipped
  Qt/PySide component. If a GPL-2.0 route is selected, obtain the full
  applicable GPL-2.0 text and any Qt/PySide exceptions/notices; this repository
  currently has LGPL-3.0 and GPL-3.0 texts but no GPL-2.0 text.
- **Replacement evidence:** a recipient-style test that replaces a Qt library
  with a functionally modified, compatible build, relinks/runs the app using
  the provided instructions, and records any platform installation
  information required by the selected license route.

These are evidence requests for technical and specialist review; they do not
select a license path or establish compliance.

## Qt OpenSSL and Windows Schannel option

The Windows CI experiment in run
[49312352569](https://github.com/Kuattt/LogicSpace-/actions/runs/49312352569)
tested an isolated package with `qopensslbackend.dll`,
`libcrypto-3-x64.dll`, and `libssl-3-x64.dll` removed. Qt Network selected
Schannel by default and completed HTTPS with certificate validation enabled.
The package retained `qschannelbackend.dll` and CPython's separate
`libcrypto-3.dll` / `libssl-3.dll` runtime. Python `urllib` updater HTTPS,
portable startup, installer payload verification, and user-data preservation
also passed; 416 Windows tests passed with one skip.

PR #6 now selects this Schannel composition for the standard Windows release
ZIP and installer rather than producing a parallel variant. Check the
standard-package CI result on the resulting PR commit before treating its
ordinary artifacts as validated release candidates. Run 49312352569 used a
Windows Server 2022 hosted runner and does not establish desktop Windows
10/11 compatibility.
The result is technical evidence only; Qt/PySide6 licensing and
binary-to-source correspondence remain unresolved.

See [Qt TLS backend packaging guidance](https://doc.qt.io/qt-6/ssl.html).

## Replacement test limits

The Windows CI test launches the app after changing the version resource of a
copy of `Qt6Core.dll`. It checks startup with that copied file, but it does
not rebuild Qt or make a functional code change. It therefore does not
demonstrate replacement with a modified library in the sense relevant to a
relink/replacement review. A separate test using a functionally modified,
compatible library and the recipient-facing installation procedure remains
unperformed.

The Windows candidate's README points to these instructions and to the
separate source companion only if it is listed alongside a future release.
No functional modified-library replacement result is claimed here.

This document is technical preparation, not a legal opinion or certification
of compliance.
