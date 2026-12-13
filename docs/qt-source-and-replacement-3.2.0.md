# Qt/PySide6 source and replacement information — LogicSpace 3.2.0

**Status:** Release preparation. The Windows/Linux files listed below are
GitHub Actions CI candidates from main commit
`69bbaa02aead439089614f95b6b0a85ff3820a96`, not public 3.2.0 Release assets.
The prepared source archive is a separate local companion candidate. Neither
it nor the application candidates are published by this document.

## Components observed in the Windows CI candidate

The provenance artifact for [Windows run 49135901072](https://github.com/Kuattt/LogicSpace-/actions/runs/49135901072)
reports Qt 6.9.3, PySide6-Essentials 6.9.3, shiboken6 6.9.3, CPython 3.12.10
x64 and PyInstaller 6.22.3. The package inventory contains these Qt libraries:

- `Qt6Core.dll`, `Qt6Gui.dll`, `Qt6Widgets.dll`, `Qt6Network.dll`,
  `Qt6Svg.dll`;
- platform plugins `qdirect2d.dll`, `qminimal.dll`, `qoffscreen.dll`,
  `qwindows.dll`;
- image-format plugins `qgif.dll`, `qicns.dll`, `qico.dll`, `qjpeg.dll`,
  `qsvg.dll`, `qtga.dll`, `qtiff.dll`, `qwbmp.dll`, `qwebp.dll`;
- generic `qtuiotouchplugin.dll`, SVG icon engine `qsvgicon.dll`,
  network-information `qnetworklistmanager.dll`, Windows style
  `qmodernwindowsstyle.dll`, and TLS plugins `qcertonlybackend.dll`,
  `qopensslbackend.dll`, `qschannelbackend.dll`;
- PySide6 extension modules and Shiboken runtime files, plus
  `opengl32sw.dll`.

The run retained PyInstaller Analysis, COLLECT, EXE, PKG and PYZ TOCs. The
package inventory and installed package RECORD provide file-level mappings
where exact matches were found. These records establish the observed package
versions and file mapping; they do not select a license alternative or prove
that all Qt binaries were built from the source archive below.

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
license text. The candidate Windows package includes the common documents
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
