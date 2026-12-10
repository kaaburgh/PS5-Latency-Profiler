# ADR 0003: Project license GPL-3.0-or-later

Status: accepted by the owner, 2026-12-10.

Context: the repository is public but had no license, so nobody else could legally reuse or redistribute its contents. The candidate payload SDK (ps5-payload-dev/sdk, pinned in research/p3/AUDIT.md at 6dfb63e80473652badecb1bbe56897a884fd0733) reports GPL-3.0-or-later as its default license. It also reports BSD licenses for include/freebsd and file-specific exceptions. A payload linked with the SDK runtime (crt, libc, sce_stubs) is likely a derivative work, so distributing one requires GPL-compatible terms for our code. P3b ([#12](https://github.com/kaaburgh/PS5-Latency-Profiler/issues/12)) was gated on this decision. Of the other audited upstreams, PS5_DevLoop is GPL-3.0-or-later and PSCapture is all rights reserved.

Decision:
- The repository's original contents (code, tests, fixtures and documentation) are licensed under the GNU General Public License, version 3 or (at the user's option) any later version: SPDX `GPL-3.0-or-later`. `LICENSE` holds the verbatim GPLv3 text. The "or later" grant is stated in README and here. New source files may carry `SPDX-License-Identifier: GPL-3.0-or-later`; existing files do not need headers.
- "Or later" matches the SDK and PS5_DevLoop.
- Contributions are accepted under the same license.
- Linking the SDK runtime into target payloads is license-compatible with this project. Distributing a linked payload requires offering its corresponding source under GPLv3 and keeping the SDK's notices, including its BSD parts and per-file exceptions. P3b evidence still keeps linked binaries out of the repository, CI artifacts and releases. Publishing target binaries needs a separate owner decision.
- License compatibility makes external code legally reusable. It does not approve reuse. AGENTS.md still applies: pin the revision, check the license of the exact files, record provenance and keep notices before incorporating anything. Restricted sources such as PSCapture stay off-limits without written permission.

Consequences: this supersedes "license undecided" statements in README, docs/SOURCES.md, the ADR 0001 consequences and the P0 handoff. Dated research records such as research/p3/AUDIT.md remain as historical evidence. Moving later to a more permissive license would need consent from every copyright holder. ADR 0002 is unaffected. This ADR records the owner's choice; it is not legal advice.
