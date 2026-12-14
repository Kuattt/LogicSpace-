LogicSpace Windows x64 build
============================

Build on Windows 10/11 x64 with 64-bit Python 3.12 and NSIS 3 installed.

  py -3.12 -m venv .venv
  .venv\Scripts\python.exe -m pip install -r windows\requirements-build.txt
  .venv\Scripts\python.exe -m unittest discover -s tests -q
  .venv\Scripts\python.exe windows\build.py

The build writes dist\windows\LogicSpace-Windows-x64.zip,
LogicSpace-Setup.exe, windows-package-manifest.json, SHA256SUMS.txt and
README-Windows.txt. The release manifest records the filtered package
inventory, the three excluded Qt OpenSSL files, PyInstaller TOC inventory
hash, and artifact hashes. Both packages use the same verified Schannel
release stage derived from the PyInstaller onedir stage under
build\windows\dist\LogicSpace.
The build removes copies of Microsoft Visual C++ and UCRT runtime DLLs.
Users need the official Microsoft Visual C++ Redistributable x64 installed
separately before launch. A separate Qt/PySide6 source companion can be
prepared from previously downloaded, hash-verified upstream archives with
windows\package_qt_sources.py. It is not included in the installer, portable
ZIP or standard Windows CI artifact; attach it to a future public release only
after reviewing source correspondence and applicable license requirements.
Release version is read from version.py; do not add another version constant here.

The installer is per-user and uses HKCU; no administrator rights are requested.
Its uninstaller removes only the files in the build manifest. Projects and
settings are stored outside the installation directory under LocalAppData.

The GitHub workflow at .github/workflows/windows-build.yml runs native Windows
tests and packaging on pushes to windows-support. It can also be dispatched
manually. Check its test and smoke-test results before distribution.

External Icarus, Yosys and Verilator execution uses the Linux Bubblewrap
sandbox in the current application and is therefore disabled on Windows.
Internal HDL parsing, import/export, vector tests and LogicSpace simulation
still work. GTKWave can open VCD files when installed separately.

The executables are not code signed. A release requires Windows 10/11 GUI
testing, installer uninstall/reinstall testing and a review of third-party
license notices before public distribution.
