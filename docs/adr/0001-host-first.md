# ADR 0001: Host-first, evidence-first

Status: proposed in bootstrap.

Use Python standard library for host CLI, analysis, test fixtures and orchestration. Prefer a small portable C11 core for eventual PS5 payload integration, subject to a verified toolchain spike. Keep all timing-critical acquisition on the console, not host transport.

Alternatives: a single platform-specific payload would reduce initial interfaces but block almost all agent tests on hardware; a full emulator would not reproduce undocumented DCE timing and is outside scope. A Python-only console runtime is not assumed available.

Consequences: host tests are quick and reproducible; hardware adapters remain unverified until separately calibrated. Versioned trace contracts are the integration boundary. No license selection or device deployment is implied.
