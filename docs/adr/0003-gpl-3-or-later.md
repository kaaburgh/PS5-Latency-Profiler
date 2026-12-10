# ADR 0003: Project license GPL-3.0-or-later

Status: accepted by the owner, 2026-12-10.

Context: the repository is public but had no license, so nobody else could legally reuse or redistribute its contents. The candidate payload SDK (ps5-payload-dev/sdk, pinned in research/p3/AUDIT.md at 6dfb63e80473652badecb1bbe56897a884fd0733) reports GPL-3.0-or-later as its default license. It also reports BSD licenses for include/freebsd and file-specific exceptions. A payload linked with the SDK runtime (crt, libc, sce_stubs) is likely a derivative work, so distributing one requires GPL-compatible terms for our code. P3b ([#12](https://github.com/kaaburgh/PS5-Latency-Profiler/issues/12)) was gated on this decision. Of the other audited upstreams, PS5_DevLoop is GPL-3.0-or-later and PSCapture is all rights reserved.

Decision:
- The repository's original contents (code, tests, fixtures and documentation) are licensed under the GNU General Public License, version 3 or (at the user's option) any later version: SPDX `GPL-3.0-or-later`. `LICENSE` holds the verbatim GPLv3 text. The "or later" grant is stated in README and here. New source files may carry `SPDX-License-Identifier: GPL-3.0-or-later`; existing files do not need headers.
- "Or later" matches the SDK and PS5_DevLoop.
- Original contributions are accepted under the same license. A contributor must have the right to license their contribution that way. Third-party code inside a contribution falls under the third-party rule below, not this one.
- Linking the SDK runtime into target payloads is license-compatible with this project.
- GPL obligations for SDK-linked binaries:
  - Building and running payloads without conveying them to anyone carries no source obligation (GPLv3 section 2).
  - Conveying a payload in object code form means giving copies to others, including through repository files, CI artifacts or releases. It requires conveying the exact Corresponding Source for that binary by one of the methods of section 6. Examples are source accompanying the binary (6(a)) or equivalent access to the source from the same place (6(d)).
  - Corresponding Source (section 1) covers our code and the SDK sources at the revision actually used. It also covers the scripts used to build and install the binary. A generic link to an upstream branch head is not enough.
  - Keep the license and copyright notices of every component, including the SDK's BSD parts and per-file exceptions.
- Internal publication policy, separate from the GPL: the project itself does not publish SDK-linked binaries until the owner approves a release process that meets the obligations above. This covers the repository, CI artifacts and releases. P3b is build-only and unpublished. The policy limits what the project publishes. It adds no restriction on anyone who receives a binary: recipients keep all their GPLv3 rights, and section 10 forbids imposing further restrictions.
- Third-party files keep their exact license and notices. GPLv3 compatibility allows combining them with this project under the terms of every component. It does not relicense them as GPL-3.0-or-later. For example:
  - A GPL-3.0-only file stays GPL-3.0-only, and a combined work that contains it can be conveyed only under GPLv3.
  - BSD files keep their BSD notices.
  - Such files carry their own SPDX identifier, not ours.
- License compatibility does not by itself approve reuse. AGENTS.md still applies: pin the revision, check the license of the exact files, record provenance and keep notices before incorporating anything. Restricted sources such as PSCapture stay off-limits without written permission.

Consequences: this supersedes "license undecided" statements in README, docs/SOURCES.md, the ADR 0001 consequences and the P0 handoff. Dated research records such as research/p3/AUDIT.md remain as historical evidence. Moving later to a more permissive license would need consent from every copyright holder. ADR 0002 is unaffected. This ADR records the owner's choice; it is not legal advice.
