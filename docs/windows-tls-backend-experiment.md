# Windows TLS Backend Experiment — LogicSpace 3.2.0

**Status:** Isolated Windows CI experiment; technical evidence only

**Experiment run:** [Windows x64 build 49293695201](https://github.com/Kuattt/LogicSpace-/actions/runs/49293695201)

**Build commit:** `73241df90c5e95a7dfbe7f4b9674c9b49d964372`

**Portable ZIP SHA-256:** `50b5c1a37d605be054218fede6383f5843a3f9005e021906dd7572be5e003f8a`

## Environment

- GitHub Actions runner: `windows-2022`, Windows Server 2022 x64, image `win22` / `20261207.389.1`.
- Python: 3.12.10 x64.
- PySide6 and Qt runtime: 6.9.3.
- HTTPS endpoint: `https://api.github.com/`.
- The test used the default certificate verification policy; it did not ignore TLS errors or install a custom trust override.

## Available and active Qt TLS backends

With the unmodified portable archive, Qt reported `cert-only`, `openssl`, and `schannel`. The default active backend was `openssl`.

An explicit `QSslSocket.setActiveBackend("schannel")` succeeded. Qt Network then completed HTTPS with HTTP 200, `NetworkError.NoError`, a peer certificate present, `AutoVerifyPeer`, certificate verification enabled, and no SSL errors. The active backend remained `schannel` for the request.

## Isolated package without Qt OpenSSL files

The experiment extracted the same portable ZIP into temporary baseline and experimental directories. In the experimental copy only, it removed these files and recorded their original hashes:

| File in portable package | SHA-256 |
|---|---|
| `LogicSpace/_internal/PySide6/plugins/tls/qopensslbackend.dll` | `26a196465292958024cdd98960fc35b0863b5413ecfde3cec85103ea8b7019a5` |
| `LogicSpace/_internal/libcrypto-3-x64.dll` | `d51f2b081e5ac0f94c2bf15650a6b55cf48da1de8c313c9f90003d9ed08ccc9e` |
| `LogicSpace/_internal/libssl-3-x64.dll` | `a2cb46897a5365a740c8f898bf1b9119ba23f01807ad0ba1efb69a9997b43ba0` |

All three target files were verified absent from that temporary copy. Qt then reported only `cert-only` and `schannel`; its default active backend was `schannel`. Qt Network again completed HTTPS with HTTP 200, a peer certificate, `AutoVerifyPeer`, verification enabled, and no SSL errors.

The portable application process stayed alive for the eight-second startup smoke check in both the baseline and experimental copies.

## Python updater

The updater check was performed separately through the packaged Python runtime using `urllib` and the project's release-fetch path. It succeeded in both copies, identified Python OpenSSL `3.0.16`, loaded the unsuffixed `libssl-3.dll` and `libcrypto-3.dll` from the candidate's `_internal` directory, and retained `CERT_REQUIRED` default certificate verification. The check read release tag `v3.1.0`; no newer update was available, and automatic installation is not supported.

The experiment removed only the Qt TLS backend and the two `-x64` DLLs. It did **not** remove CPython's separate OpenSSL DLLs. These results therefore do not show that Python `urllib` works without its own OpenSSL runtime.

## Test-suite result and limitations

The final experiment ran 412 tests in each copy: zero failures, zero errors, and one skip in each. The normal Windows workflow's compile and full test step also passed. The baseline and experimental portable application processes both stayed alive during the eight-second startup smoke check.

This tested one Windows Server 2022 hosted runner image and one public HTTPS endpoint. It does not replace interactive testing on representative end-user Windows 10/11 systems or cover every certificate store, proxy, or network policy.

## Conclusion

**Recommendation: SCHANNEL VIABLE (within the tested scope).** Qt Network completed HTTPS through Schannel with normal certificate verification, both with Schannel explicitly selected and by default after the three Qt OpenSSL files were removed from the temporary portable copy. The complete embedded suite and application startup smoke checks passed in both variants. The Python updater also succeeded while retaining its separate CPython OpenSSL 3.0.16 runtime. This supports removing the Qt OpenSSL backend and its two `-x64` DLLs after a separately reviewed packaging change; it does not support removing CPython's OpenSSL DLLs.

This experiment does not establish OpenSSL source correspondence or determine licensing obligations. The production packaging configuration was not changed by this experiment.
