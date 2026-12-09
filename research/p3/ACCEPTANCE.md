# P3 acceptance (offline research)

- Pin SDK, DevLoop and PSCapture revisions and inspected license/file blob IDs; record source-specific claims, permitted use, uncertainties and blockers without copying upstream source or restricted implementation details.
- Inspect exact-revision SDK CI (upstream-reported), distinguish an advertised artifact digest from a locally computed hash. Do not fetch or execute upstream binaries.
- Run a reproducible compile-only spike using an explicitly selected trusted local Clang, original freestanding C11, the SDK target triple, and no SDK headers/libraries. Confirm ELF64 little-endian x86-64 relocatable output and identical SHA-256 across two builds. Save synthetic evidence. This does not prove SDK linkability, ABI or target execution.
- Unit-test the object header check and rejection cases without a compiler/network. Full SDK cross-link requires an audited installed SDK, license decision and compatible pinned LLVM; record explicit blockers and a non-deployment reproduction procedure.
- Review follow-up: track the full SDK cross-link as P3b; distinguish owner approvals from environment constraints. Fingerprint the selected compiler executable (invocation path, resolved path and SHA-256), test with a symlink fixture, and rerun the compile-only experiment.
- make check passes without a compiler or console. No shared roadmap/status edits or physical actions.
