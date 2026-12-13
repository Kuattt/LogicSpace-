# Qt/PySide6 source and replacement information — LogicSpace 3.2.0 preparation

**Preparation status:** No 3.2.0 binary or Qt source bundle has been built or
published. The current public downloads remain those for 3.1.0.

The 3.1.0 Windows build used Qt 6.9.3, PySide6-Essentials 6.9.3 and shiboken6
6.9.3. The build requirements continue to pin PySide6-Essentials 6.9.3 and
PyInstaller 6.22.3. The available Qt/PySide6 source archives are candidates for
review; their presence does not by itself prove correspondence to every
distributed binary, patch or build option. A 3.2.0 distribution should include
source materials matched to the final binaries or other materials required by
the applicable licensing route, with a manifest of source hashes.

The Qt TLS plugin was observed to dynamically resolve OpenSSL DLLs. For the
verified 3.1.0 release, the two OpenSSL 3.5.9 DLL hashes were matched to the
MySQL Community Server 8.4.13 x64 MSI package; see
[`third-party-provenance-3.2.0.md`](third-party-provenance-3.2.0.md). Their
exact OpenSSL source commit, patches and build configuration remain unknown.
This MSI finding must not be treated as the source record for a future 3.2.0
build without checking that build's evidence.

The 3.1.0 Windows CI test started the application after changing the version
resource of a copied `Qt6Core.dll`. It did **not** test a rebuilt or
functionally modified Qt library. No functional modified-library replacement
test is claimed for 3.2.0 by this document.

For any 3.2.0 Windows package, retain the applicable Qt/PySide6 license and
third-party notices, identify the licensing terms that actually apply to each
shipped component, provide verified corresponding source or another applicable
source route, and test installation and execution with a compatible modified
library where required. These requirements and the proprietary LogicSpace
terms need specialist review; this document does not certify compliance.

The previously published [3.1.0 replacement instructions](qt-source-and-replacement-3.1.0.md)
and its source asset remain historical and unchanged. Do not replace their
links or claim a 3.2.0 source asset exists until a corresponding artifact is
built and verified.
