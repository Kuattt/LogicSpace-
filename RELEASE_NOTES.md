# LogicSpace 3.2.0 — release preparation (not published)

LogicSpace 3.2.0 has not been released. CI candidate builds were produced and
validated from main commit `69bbaa02aead439089614f95b6b0a85ff3820a96`; they
are GitHub Actions artifacts, not public GitHub Release assets. The current
public downloads remain [LogicSpace 3.1.0](https://github.com/Kuattt/LogicSpace-/releases/tag/v3.1.0).
Do not use these candidate values as final release checksums without rebuilding
from the final release commit.

## Changes prepared since 3.1.0

- A unified release-document manifest and source archive checks for required
  files, content hashes, commit metadata and local Markdown links.
- Production website notices for the locked runtime dependency closure,
  generated and checked during the production build.
- Windows build provenance records for PyInstaller TOCs, DLL source/stage
  hashes and final package payload verification.
- Safe UTF-8 and `ast.literal_eval()` handling of PyInstaller TOC files, with
  raw TOCs retained as separate hashed evidence.

These are packaging, validation and documentation changes. No new simulator,
CPU/ISA, HDL or other desktop application capability is claimed.

## CI candidates (not public downloads)

- [Ubuntu and Website run 49135900959](https://github.com/Kuattt/LogicSpace-/actions/runs/49135900959):
  tests, Linux source ZIP creation, website tests, production build and notices
  verification passed.
- [Windows x64 run 49135901072](https://github.com/Kuattt/LogicSpace-/actions/runs/49135901072):
  Windows tests, portable ZIP, installer, payload checks and provenance
  collection passed.
- Locally inspected Linux source ZIP SHA-256:
  `6d2548da757933a96f7c848c75c7cd23704e8cd6b18d99ab17d4bd6461f0146f`.
- Windows CI provenance reports installer SHA-256
  `fd1f6107746007e6bd76b0b48e958778aafa0436b8035fd99d5ad248ba274112` and
  portable ZIP SHA-256
  `fc814ca2558448df4062d0930960f66545127d999c17a37872d9197bb8f71222`.
  These are nested files, not the SHA-256 of the outer Actions artifact.

## Requirements before publication

- Build and verify all distributions from the final release commit, then
  compare their inventories and SHA-256 values with the published files.
- Re-collect provenance for the exact Windows release build. The current CI
  evidence leaves the package identities for the OpenSSL 3.5.9 Qt TLS DLLs
  unknown.
- Complete Qt/PySide6 source correspondence, replacement evidence and
  specialist licensing review. This preparation record does not certify legal
  compliance.
- Attach the separately prepared `Qt-sources-6.9.3.zip` only if its source
  correspondence and licensing materials are reviewed for the final build.
  The archive is not embedded in the Windows installer/portable ZIP and is
  not currently a public asset.

## Historical v3.1.0 installation reference

The following installation notes describe the published 3.1.0 packages, not
downloads for 3.2.0.

**Windows:** download `LogicSpace-Setup.exe` from the [3.1.0 GitHub Release](https://github.com/Kuattt/LogicSpace-/releases/tag/v3.1.0)
and follow the installer, or download `LogicSpace-Windows-x64.zip`, extract
the whole archive and run `LogicSpace/LogicSpace.exe`. No separate Python
installation is required. Packages are unsigned; keep Windows security
protections enabled.

Install the [Microsoft Visual C++ Redistributable x64](https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist)
separately if it is not already present. The Windows packages do not contain
Microsoft runtime DLLs. The 3.1.0 release has the separate
`Qt-sources-6.9.3.zip` asset and [Qt/PySide6 replacement instructions](docs/qt-source-and-replacement-3.1.0.md).

**Ubuntu 24.04+:** download the source ZIP from the same release, extract it
to a directory you own, then run `./install.sh` and `./launch.sh`. Python
3.12+ and a graphical session are required. Minimal installations may need
the `libegl1` system package.

Verify 3.1.0 downloads with that release's `SHA256SUMS.txt`. The [website](https://logicspace.pages.dev/)
and [detailed guide](https://github.com/Kuattt/LogicSpace-/blob/main/docs/detailed-guide.md)
provide further instructions.

## Known limitations carried into release review

- Windows CI uses offscreen startup checks. The installer wizard, desktop
  shortcuts, interactive circuit editing, Defender/SmartScreen behavior and
  real Windows 10/11 sessions still need manual review.
- External Icarus, Yosys and Verilator execution requires Linux Bubblewrap
  and is unavailable on Windows. Internal HDL editing, import/export and
  LogicSpace simulation remain available.
- HDL covers a documented subset. FPGA export does not synthesize or program
  hardware. Simulation steps are logical, not physical time.
- Automatic in-place updates are unavailable for source checkouts and
  Windows packages; the app opens the official release page for manual updates.
- The LogicSpace license and commercial licensing notice remain drafts for
  legal review. Rights to every included asset have not been independently
  established. Third-party components retain their own terms.
