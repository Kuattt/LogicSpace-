# Third-Party Binary Provenance — LogicSpace 3.2.0 preparation

**Status:** Release-preparation record; not a legal opinion or compliance
certification. No LogicSpace 3.2.0 binary artifact has been built or published
as of this document's preparation.

## Confirmed historical binary evidence

The two Qt TLS OpenSSL DLLs in the verified LogicSpace 3.1.0 Windows portable
release were traced to the Windows x64 MySQL Community Server 8.4.13 MSI
package. The MSI itself is not part of the LogicSpace distribution.
See the official [MySQL 8.4.13 release notes](https://dev.mysql.com/doc/relnotes/mysql/8.4/en/news-8-4-13.html)
and [Windows MSI signature-checking instructions](https://dev.mysql.com/doc/refman/8.4/en/checking-gpg-signature-windows.html).

| Item | Evidence |
| --- | --- |
| MySQL installer | `mysql-8.4.13-winx64.msi` |
| MSI SHA-256 | `5d568c5d6525a0297c20ea3293ec221973413026ed763503237b953d5de77c37` |
| MySQL Release Engineering GPG fingerprint | `BCA43417C3B485DD128EC6D4B7B3B788A8D3785C` |
| `libcrypto-3-x64.dll` SHA-256 | `d51f2b081e5ac0f94c2bf15650a6b55cf48da1de8c313c9f90003d9ed08ccc9e` |
| `libssl-3-x64.dll` SHA-256 | `a2cb46897a5365a740c8f898bf1b9119ba23f01807ad0ba1efb69a9997b43ba0` |
| Binary version evidence | Strings identify OpenSSL 3.5.9; the PDB path contains `openssl-3.5.9-export-6120718`. |
| Binary relationship | `qopensslbackend.dll` dynamically resolves symbols from these DLL names; `libssl-3-x64.dll` imports `libcrypto-3-x64.dll`. |

The MSI's embedded CAB member hashes match the two release DLLs. The MSI
signature was verified against the fingerprint above. This establishes the
binary package source for those specific 3.1.0 DLL hashes; it does not establish
that the MSI was built from a particular OpenSSL source tree or that a later
LogicSpace build will contain the same files.

## OpenSSL source and build information still unknown

The binary version is identified as OpenSSL 3.5.9. The exact OpenSSL source
commit, downstream patches, compiler/toolchain, build options and configuration
are **UNKNOWN**. The PDB path and PE certificate subject are metadata clues,
not proof of source correspondence or supplier identity. No conclusion that
Oracle, Git for Windows, Qt or PySide6 supplied these DLLs is made here.

The MySQL MSI's extracted `F.LICENSE` contains Apache License 2.0 text and an
OpenSSL notice, but its OpenSSL component section describes OpenSSL 3.0 while
the DLL strings identify 3.5.9. The [official OpenSSL license information](https://openssl-library.org/source/license/index.html)
states that OpenSSL 3.0 and later releases use Apache License 2.0. The exact
notice material and terms applicable to redistribution of these particular
DLLs still require specialist review. The repository copy of Apache 2.0 text
is [`../licenses/Apache-2.0.txt`](../licenses/Apache-2.0.txt); this copy alone
does not establish that every notice obligation has been met.

## Required evidence for 3.2.0

For a future Windows 3.2.0 candidate, retain the actual runner package
inventory and installer identity, package digest and signature verification
record, source-to-stage DLL paths and SHA-256 values, final archive hashes, and
the notices shipped with the artifact. Compare the new DLL hashes with the
3.1.0 values above. Do not carry over the 3.1.0 source attribution if the new
build's evidence differs or is unavailable.

This record documents technical evidence and remaining questions. It does not
determine license compliance or grant rights in third-party materials.
