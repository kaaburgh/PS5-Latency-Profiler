# P3b pinned build-path review and handoff (blocked)

**Historical record:** failed environment preflight, 2026-12-10. Superseded for build status by [BUILD_RESULT.md](BUILD_RESULT.md) (successful offline cross-link, 2026-12-13). The pinned build-path review and original acceptance criteria remain applicable. P3b's integration gate still requires owner review and merge.

This note is an upstream-source inspection plus local prerequisite failure, not a successful cross-build. Evidence origin: synthetic for planned probe; upstream-reported for SDK source/build claims. No binaries or copied upstream code are included.

## Approved scope

- P3 PR #11 merged at 6c8fbfe063d41dbd275ca81e23f307d350a0a8da; ADR 0003 PR #13 merged at 1151618b03170a60cd498b27b8eb23d4bfeda101.
- [Owner approval](https://github.com/kaaburgh/PS5-Latency-Profiler/issues/12#issuecomment-7570809454) specifies pinned source and distro LLVM 18, isolated local build, no credentials/devices, no upstream binaries, no linked output in repository/CI/releases, no execution. This supersedes historical P3 approval blockers, not its license/provenance checks.
- Exact SDK commit [6dfb63e](https://github.com/ps5-payload-dev/sdk/tree/6dfb63e80473652badecb1bbe56897a884fd0733); inspected GitHub tree reports not truncated. Git blob IDs below identify inspected source files, not a locally verified source archive or SHA-256.

## Invoked build path review (read-only)

| Path at pinned SDK commit | Git blob | Finding |
|---|---|---|
| Makefile | 84e00a93c71ecf9fe59684a7f839239058fe2d4f | Serial sub-make calls for crt, sce_stubs, libc, libufs, include, host; WIN adds host/win, unnecessary here. install also copies samples. |
| Makefile.inc | 72ef7461bf4d92d7c4d2d95ac3b8b034f15571af | Defaults to first installed llvm-config from a version list; force absolute LLVM_CONFIG for 18 both at SDK install and wrapper invocation. |
| crt/Makefile | 0d117f429254b2779d420fafdc7fbb8e007bfd1f | Compiles checked-in source/assembly and links relocatable runtime, installs into DESTDIR. |
| sce_stubs/Makefile | 1d1080a255066b02e354ae6a7f17e0d9233a5338 | install compiles checked-in C stubs into shared objects. Separate stubs target fetches unpinned aerolib.csv and generates C from .sprx; do not invoke, and ensure clean checkout has no .sprx. |
| libc/Makefile | 8a68fd39445966bc712e55e4a4cc142c3632c9ad | Compiles checked-in C/assembly and creates static archives. |
| libufs/Makefile | 3c14e47a8689792efafae48c3f70fd545a6ce04f | Builds static archive from checked-in C. |
| include/Makefile | d1ae4921c1725093acf541f1c9cc08c95ed34e69 | Copies checked-in FreeBSD, Khronos and PS5 headers; preserve exact file-level notices. |
| host/Makefile | d9f43b9bea2b5ec8502c644f85bf8fbb2d3acc5c | Installs wrappers, linker script and symlinks. Copies deploy/fetch tools but normal C build does not require invoking them. |
| host/bin/prospero-clang | 0f91935aa784150a59a52eb62107e6608ea03f01 | Uses target triple, SDK sysroot and runtime/stub libraries; LLVM >=20 has different startup behavior, another reason to pin 18. |
| host/bin/prospero-llvm-config | ac95766873bfcf09694240fd75732bb7207b4b6b | Honors LLVM_CONFIG when executable and not self; otherwise chooses installed candidate. |
| host/bin/prospero-llvm | 6a3531e2e11c2fae2efc1be59890d2e44ee986c5 | Resolves installed LLVM tool through wrapper/config. |
| host/bin/prospero-lld | 245386ceec97c9376b96bb3901dbec0a07b5e8d6 | ELF x86-64 link with SDK script and target options. |
| libcxx.sh | f75feeb60c6e2864e8a0836f41f43010ed8e2857 | Downloads LLVM 18.1.8 source and builds C++ runtime. Not needed for original C11 probe; do not invoke. |

Read complete above files through GitHub connector. No direct fetch in the ordinary C install path was found in the inspected make recipes/wrappers, but this is not a full executable dependency audit. Build in an enforced offline sandbox; review the actual clean checkout, all invoked scripts, compiler/linker configs, symlinks, and source/header licenses before running any upstream command. Do not invoke optional stubs, libcxx, deploy, debug, package fetch or test targets that can contact a device/network. Do not reuse restricted PSCapture code. Do not copy upstream sources into the project.

## Next reproducible experiment (not executed here)

Use an isolated unprivileged Linux environment with distro LLVM 18 available (reviewer's Ubuntu 24.04 environment previously reported it). Acquire approved exact source and distro package inputs before disconnecting network; record package versions, hashes, dependency manifest and environment/image identifier. Use a disposable workspace with no spaces in SDK path (upstream make recipes have unquoted paths); do not use sudo or a shared SDK install directory.

1. Fetch only the approved Git commit into a fresh SDK checkout (no credentials, no recursive submodules unless pinned and reviewed). Confirm git rev-parse HEAD equals the full expected SHA, verify tree cleanliness and absence of proprietary binaries; independently hash a deterministic git archive of the exact source revision and record the archive method/Git version. Preserve local raw inputs; no archive upload required.
2. Review exact invoked build path and file-specific licenses; record all resolved paths, versions and SHA-256 for distro llvm-config-18, clang, llvm-ar, ld.lld, inspection tools and other package inputs. Explicitly set LLVM_CONFIG to the approved absolute path for both install and invocation. Verify reported major version 18. Inspect compiler search dirs and avoid unintended host libraries/configs. Fail closed if unexpected fetching or unpinned dependency is needed.
3. In the network-denied environment, with clean source and a private empty destination, use the SDK's reviewed make install path (make -j1 install DESTDIR=<absolute-private-sdk-dir> LLVM_CONFIG=<absolute-llvm-config-18>; unset WIN). Capture exit/logs. Do not execute any newly built target artifact. A second isolated clean build is needed for repeat evidence; retain differences rather than assuming byte reproducibility.
4. Use the reviewed installed prospero-clang wrapper for an original minimal C11 program with main, no platform APIs, no external dependencies other than its SDK runtime. Build and link in two independent private directories with identical source/flags/toolchain. Inspect ELF headers, sections, symbols and dynamic dependencies using trusted local readelf/LLVM tools; confirm x86-64 target metadata and report unresolved dependencies or unsupported formats. Record SHA-256 of source, SDK archives/runtime and linked outputs, sizes, commands, exact versions and logs. Never execute linked output. Keep linked binaries out of repository, CI artifacts and releases; store only sanitized textual evidence/hashes. Full target runtime/ABI remains unverified even if link succeeds.
5. Update P3b handoff/PR with real results and status review; integration owner merges only successful acceptance evidence. P4's target-build gate remains blocked until then.

Current attempt stopped at the prerequisite investigation in ACCEPTANCE.md. No claim of compiler availability, successful SDK checkout or build/link, no target artifact hash. A connected API metadata review is not an isolated source build. No change to ADR 0002 or other task gates.
