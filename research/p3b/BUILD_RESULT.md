# P3b successful offline SDK cross-link — 2026-12-13

**Evidence: synthetic build/link only.** Supersedes the environment blocker recorded in ACCEPTANCE.md and BUILD_REVIEW.md; those files remain the historical failed attempt. Both owner approvals remain as recorded in issue #12 and ADR 0003. No target execution, deployment, console access or trace changes.

## Input and verification

The owner supplied p3b-linux-amd64-llvm18-rootfs.tar.gz, acquired by the previously supplied macOS Docker acquisition script. 379479431 bytes; locally measured SHA-256 baef0e8390dbcf09bbf532a86f8005f150f4ba9b017d4324d8e6741606e4404a. No separate checksum was attached: the outer hash identifies these exact bytes, not independent source authentication. Archive inspection checked 18599 members, rejected traversal/device entries and checked symlink ancestors/hardlink names before extracting into a private root.

SDK Git commit and tree were independently compared against the connected GitHub API: 6dfb63e80473652badecb1bbe56897a884fd0733 / d9a19ff6f8d2ccb9adbe211a5d37dc3f9cfd88c6. Inside the extracted Ubuntu environment, clean status, git fsck --full, and git archive --format=tar HEAD reproduced the manifest source archive SHA-256 c81d086357516dfc891df09780b54f50c05ba0a599bafb740ccc7f818862b0e5. No submodules or tracked target binary inputs were present. The actual checkout's 13 previously audited Makefile/wrapper/script blob IDs match BUILD_REVIEW.md; README and LICENSE also match P3. No optional stubs generation, libcxx.sh, deploy, fetch or target execution was invoked.

The exact pinned checkout retains all notices. README describes default GPLv3-or-later and BSD headers in include/freebsd. Examined source notice inventory across crt, sce_stubs, libc, libufs and include trees; file-specific exceptions include BSD/MIT-style terms, Apache-2.0 WITH LLVM-exception (libc/emutls.c) and Apache-2.0 Khronos headers. Some files have no individually recognized header; do not infer a new license from heuristic matching. This is local-only build permission, not a complete file-by-file legal clearance for distribution. No upstream source files or linked binaries are introduced into this repository.

## Isolated build

Ubuntu 24.04.5 amd64 from the supplied image; Clang, LLD and LLVM 18.1.3 (1ubuntu1), GNU Make 4.3, Git 2.43.0, GNU readelf 2.42. Recomputed all nine recorded executable hashes (tools.tsv), compared all 194 installed package entries against the acquisition manifest. Package archive hashes (108 .deb entries) were recorded at acquisition; the original .debs were deliberately cleaned before export and cannot be independently rehashed here. Key versions and manifest digests are in build-evidence.json. Base image digests are from acquisition manifest, not independently pulled.

Used Linux user/network/PID/mount namespaces, chroot into the private root filesystem, UID/GID 1000 outside and inside the user namespace, no_new_privs and empty inheritable/ambient/bounding capability sets. Only /dev/null, /dev/zero and /dev/urandom were bind-mounted inside private mount namespace; no host filesystem, credentials, console, proc or sys mounts. Cleared environment, set PATH/HOME/LC_ALL/TZ explicitly. Network connection probe returned ENETUNREACH (101). Initial attempts at mknod and a privileged unshare failed; switched to unprivileged user namespace before building. This is OS isolation, not a full VM.

For each of two new independent directories (/work/run-a, /work/run-b), extract the verified git archive, set SOURCE_DATE_EPOCH=1795973612 and LLVM_CONFIG=/usr/bin/llvm-config-18, and execute the reviewed SDK make install with -j1 and private DESTDIR. Then compile the original 176-byte C11 probe and link with that installation's wrapper; inspect with llvm-readelf-18. See reproduce-link.sh for the equivalent manual procedure including additional fail-closed input checks. The recorded experiment used the same build commands, with prerequisite verification run separately. The consolidated script was then checked against its committed Git blob a44d1e6286861e5f77fad71caa4accedefef4d40, passed bash -n and was independently rerun in a fresh run-a directory after preserving the original. This third run reproduced the same ELF bytes and all 43 library hashes. The committed tools.tsv and sdk-libs.sha256 blob IDs also match the actual verified local manifests. No SDK job added to make check/CI. Do not execute the target output.

## Actual results

| Artifact | Size | SHA-256 (both runs) |
| --- | ---: | --- |
| probe.c | 176 | 288183fe2980420a1b5487e68e1e6a0422182877fc6bf15c66596619272dd809 |
| probe.o | 1032 | e432cd02d35571f9b029313947e9a818f255fa5f03e73f522fc41b29f5401adb |
| probe.elf | 110848 | 84a8e7dd0f3c2f74779dfc7cf0f29eb7bd005da1a314b1714d987a06f5a9a57d |

Both installs, compiles and links returned zero. Byte comparison of probe.elf passed. The two 43-file SDK target/lib hash manifests match exactly; sdk-libs.sha256 contains those hashes. ELF object is REL, linked ELF is DYN with PIE flag, ELF64 little-endian x86-64. Dynamic dependencies are libkernel_web.sprx, libSceLibcInternal.sprx, libSceNet.sprx; no named undefined symbols in inspected symbol tables. Those dependencies are not provided or verified on a real console. Link output has an RWE LOAD segment from upstream linker configuration; this is a runtime/security review concern, not proof of safe execution. Both SDK builds emitted the same warnings: unimplemented grp/netdb/popen/syslog functions, vfork redeclaration, libufs pointer signedness. The original C probe compiled with -Werror and empty compiler log. Do not suppress or interpret SDK warnings as verified functionality.

Full textual logs and manifests (no target files) were separately prepared for the owner as p3b-build-evidence.tar.gz, SHA-256 34057165f62b5cf6394f1a2de1c25d6a31b1282a2deff07c0a97f28e2db709b4. The repository records commands, raw log hashes and summarized output in build-evidence.json and build-transcript.txt. No archive, SDK runtime, object or ELF is committed or attached to CI.

## Acceptance and next work

Local cross-link evidence is successful and reproducible within this exact rootfs; status review until integration owner accepts and merges PR #16. P4 remains dependent on merged P2 and P3 and a successful merged P3b for target-build acceptance. P4 should build its own original target using the pinned environment and independently record its evidence; this minimal probe does not establish P4 build success. No runtime, privilege, firmware compatibility, input/capture ABI or latency claim. ADR 0002 and ADR 0003 are unchanged.


## Review follow-up: acquisition provenance and fail-closed reproduction

The repository now includes the exact original [macOS Docker acquisition script](prepare-p3b-toolchain.sh) (Git blob 541cf64f90a4921ab40b5f522556a78582448da3, SHA-256 8b5ace0b2533b3310495d0f7fc42ed65647f0b3d6b7727fbf53ad48380f5c4f7), [installed package inventory](installed-packages.tsv) (194 entries), and [downloaded .deb digest inventory](downloaded-debs.sha256) (108 entries). Both manifests were recovered from the original text evidence archive (SHA-256 recorded above), match the digests in build-evidence.json and are byte-for-byte copies (Git blobs 463c3b323a17df7c48167d289a25d8f3e464d80b and 20bb5c7e8f2dcb314717c38c11e4c62ce96ededf). These files contain package names, versions, architecture and hashes only; no binaries, host paths or secrets.

For a new acquisition on a local Docker engine, specify the recorded immutable base image rather than the historical script's default floating tag:

    BASE_IMAGE=ubuntu@sha256:168a88cc61bdd95c8f871e3903d4e0a525e340c2b28a70dadd6d1503ecc7c391 bash research/p3b/prepare-p3b-toolchain.sh p3b-reacquired
    for name in installed-packages.tsv downloaded-debs.sha256 tools.tsv; do
        cmp "research/p3b/$name" "p3b-reacquired/manifest/$name" || exit 1
    done

The original acquisition script is preserved unchanged for provenance, not a claim that today's apt mirrors still provide exactly the December 13 versions. If mirror resolution drifts, obtain the exact distro packages from an approved snapshot/cache, pin versions from installed-packages.tsv (APT package=version syntax; retain architecture qualifiers), check each downloaded archive against downloaded-debs.sha256 before installing and compare the resulting full inventory and tool hashes. Do not silently use newer packages or regenerate the expected manifests. The package manifests, base digest and original acquisition procedure are sufficient to identify the inputs even without the owner's tarball, but availability of historical packages and a fresh Docker acquisition were not tested in this review cycle. The supplied rootfs remains the verified reference.

The revised reproduce-link.sh resets PATH to /usr/bin:/bin, checks the exact SHA-256 and line count of all three manifests before using their contents, recomputes the installed package inventory, verifies executable hashes, then checks source commit/tree/archive. SOURCE_DATE_EPOCH assignment now propagates command failure and checks the pinned commit timestamp. The original acquisition script and the revised reproduction script passed bash -n. In a fresh private extraction of the same rootfs, three negative trials (individually empty tools.tsv, installed-packages.tsv, downloaded-debs.sha256) each exited 1 before creating a build directory. The positive run used a deliberately poisoned inherited PATH with shadow git, make, python3, sha256sum, tar and llvm-readelf-18 executables that would fail; none were called. An initial build attempt failed because the extraction's --no-same-permissions stripped the writable mode of /tmp (Clang could not create a temporary file); after restoring the private rootfs /tmp to mode 1777 and preserving the failed directory, a clean isolated run of script blob efc53a2a993278c7926ff3e90b7684a3016178dd succeeded, with the original 110848-byte ELF hash and all 43 library hashes unchanged. No target execution. The original three successful runs remain historical evidence.

All inputs remain synthetic build/link evidence; no claim of independent reacquisition or of hardware compatibility.