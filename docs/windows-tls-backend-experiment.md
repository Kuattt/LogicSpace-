# Windows TLS Backend Experiment — LogicSpace 3.2.0

**Status:** Isolated Windows CI experiment; technical evidence only

**Experiment run:** [Windows x64 build 49291620756](https://github.com/Kuattt/LogicSpace-/actions/runs/49291620756)

**Build commit:** `e795593dfcb43ebaeb3b7c158d28dcbaed827460`
**Portable ZIP SHA-256:** `4b03c3211b05853e8dd2fe1ab3e73b0d8139544e615e170115125178f0938983`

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

## Test-suite result and limitation

The experiment's embedded suite ran 412 tests in each copy: zero assertion failures, 29 skipped in the first recorded run and one in the final recorded run, and one error in each copy. The error was in `test_website_release_separation.WebsiteReleaseSeparationTests.test_website_files_are_not_desktop_archive_inputs`, reported as `FileNotFoundError: [WinError 2] The system cannot find the file specified`. The harness did not retain enough traceback detail to identify the exact missing process or file. This test is a packaging test, and it errored identically with and without the Qt OpenSSL files.

The normal Windows workflow's compile and full test step passed on this same build commit. That does not erase the error in the isolated suite, so the experiment's aggregate required checks were not all satisfied.

## Conclusion

**Recommendation: UNKNOWN.** The direct Qt TLS experiment demonstrates successful Schannel HTTPS on this Windows Server 2022 runner, including after the three Qt OpenSSL files were removed from a temporary portable copy. The Python updater also succeeded while retaining its distinct CPython OpenSSL runtime. However, the experiment's embedded suite recorded one unexplained environment/process error, and only one hosted runner image and public HTTPS endpoint were tested. Schannel is therefore not declared ready as the distribution configuration.

Keep the current OpenSSL files in the release configuration until the isolated-suite error is resolved and the relevant tests pass, followed by checks on representative end-user Windows 10/11 configurations. This report does not establish OpenSSL source correspondence or determine licensing obligations.
