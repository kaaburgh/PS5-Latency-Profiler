# Upstream research register

External references checked 2026-12-09; these are reported capabilities, not measurements performed by this project. URLs are discovery references, not pinned dependencies. Before integration record exact revision, license text, file scope, hashes, interface semantics and independent reproduction. No upstream code is vendored.

| Source | Relevance | Evidence / limitation |
| --- | --- | --- |
| https://github.com/griches/PS5_DevLoop | Virtual controller and frame capture automation | Upstream reports testing on 13.60, including controlled homebrew. Confirm timestamps, analog behavior, lifecycle and capture endpoint before using for latency. |
| https://fstat13.github.io/PSCapture/ | Display-engine-based capture | Upstream reports 13.60. Buffer identity, update timing, overhead and relation to scan-out remain unverified here. Treat source as restricted pending license review; do not copy code or implementation details without permission. |
| https://github.com/ps5-payload-dev/sdk | Candidate payload toolchain | Public SDK. Audit release/revision, licensing, compiler and ABI; symbol exports alone do not establish semantics. |
| https://github.com/ps5-payload-dev/sdk/blob/master/sce_stubs/libSceVideoOut.c | Video output symbol discovery | Export names are leads, not verified API contracts or proof of timing accuracy. |

Research process: record exact source link and revision, claim, evidence class, limitations, and reproducible validation steps in research/STATUS.md or a separate dated note. No restricted binaries, dumps, private offsets, personal identifiers or proprietary game assets in Git. Original project code is GPL-3.0-or-later ([ADR 0003](adr/0003-gpl-3-or-later.md)); a compatible upstream license still requires revision, file scope and provenance review before reuse, and imported files keep their own license and notices.
