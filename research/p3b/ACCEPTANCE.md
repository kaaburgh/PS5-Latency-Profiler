# P3b acceptance and preflight

**Historical record:** failed environment preflight, 2026-12-10. Superseded for build status by [BUILD_RESULT.md](BUILD_RESULT.md) (successful offline cross-link, 2026-12-13). The pinned build-path review and original acceptance criteria remain applicable. P3b's integration gate still requires owner review and merge.

Issue #12; P3 merged at 6c8fbfe, owner approval in #12 comment 7570809454, ADR 0003 merged at 1151618. No remaining approval gate for the specified isolated local build.

Acceptance:
- Exact approved SDK source commit 6dfb63e80473652badecb1bbe56897a884fd0733, independently checked clean checkout and source archive SHA-256; review all invoked build scripts and file-level license notices.
- Distro LLVM/Clang/LLD 18, package versions/digests and resolved executable hashes, no unpinned downloads, non-root isolated offline build without credentials or devices. No upstream prebuilt SDK or Actions artifacts.
- Compile and link an original minimal C11 target twice in the same pinned environment; inspect ELF metadata and record commands, versions, logs, SHA-256 and repeatability. Do not execute or publish output. No SDK job in make check or CI.
- Record explicit blocker if any prerequisite fails; blocked is not successful target-build evidence or P4 acceptance.

## Reproducible failed prerequisite investigation (2026-12-10)

Execution environment: Linux x86_64, Debian GNU/Linux 13.3 (trixie).

Commands and observed results:
- command -v clang-18 llvm-config-18 ld.lld-18 llvm-readelf-18: each missing.
- command -v clang; clang --version: /usr/local/swift/usr/bin/clang, Swift LLVM 17.0.0, commit 10999b6d034fe318f3d56c83bddb6572593a8bb0. Not the owner-approved distro LLVM 18.
- make --version: GNU Make 4.4.1; git --version: 2.47.3.
- ls -d /usr/lib/llvm-18 /opt/ps5-payload-sdk: both absent.
- No cached LLVM/Clang/LLD 18 package artifacts found in /var/cache/apt/archives; apt-cache policy clang-18 llvm-18 lld-18 returned no entries.
- GIT_TERMINAL_PROMPT=0 git -c credential.helper= -c http.connectTimeout=5 ls-remote https://github.com/ps5-payload-dev/sdk.git HEAD: exit 128, "Could not resolve host: github.com".

No SDK checkout, source archive hash, SDK toolchain installation, compile or link performed. No substitute Clang 17 run or use of upstream binary artifacts. This is a local environment blocker, not an owner-approval blocker. The connected GitHub API can read pinned source metadata separately, but cannot provide the approved installed distro toolchain in this shell.
