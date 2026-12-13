# Reviews: WP-0.2 Version baseline

## wdt-code-reviewer, round 1

Verdict: REQUEST_CHANGES

Blocking:

1. `docs/research/binding-generator.md` was untracked; ENGINEERING_WORKFLOW.md requires intent-to-add.
2. `VERSION_BASELINE.md` toolchain set (AGP 9.5.3, Gradle 9.8.2) lay outside the KGP 2.5.0 documented range (Gradle 8.14 to 9.8.1, AGP 8.8.2 to 9.4.1); summary and line 26 contradicted the source.
3. Acceptance criterion 4: no rows for `tauri-driver`, `actionlint` and the winapp CLI, which the agent files name.
4. The comment-free generator test could not be reproduced (spike source missing, hash truncated).
5. Pre-release pins for `specta`, `specta-serde`, `specta-typescript` deviate from CLAUDE.md rule 7 without a stated conflict.

Non-blocking: criterion note, `/** @deprecated */` as a second comment source, single-file layout, direct `Exporter::export_to`, duplicate cargo-deny and Renovate rows, empty "Engines or peers" cells, Rust date, D-18 crates (deferred to Phase 7).

Orchestrator direction for finding 2: the sourced set is the compatible set; AGP 9.5.3 is a separate candidate.

## wdt-code-reviewer, round 2

Verdict: APPROVE

All five blocking findings fixed. The reviewer rebuilt the binding spike from the Cargo.toml and main.rs in the document: output SHA-256 `6b41131fbc519951071d187569d44507796446ac9d2ec8bc5815a99fb2aac713` reproduced, zero comment markers. Spot checks matched primary sources: tauri-driver 2.2.0, `@microsoft/winappcli` 0.8.0, actionlint 1.7.12, AGP 9.4.1 date 2026-09-18. `grep -n -i "seed\|verify"` prints nothing; style gate clean.

Non-blocking, applied by the orchestrator before the commit:

- Line 14 said WP-0.3 builds the sourced set while line 32 says WP-0.3 tries AGP 9.5.3 first; line 14 now calls it the sourced fallback set.
- Source [S13] carried the Rust build date; now shows the manifest date 2026-11-27 and the build date.

Deferred by design: protobuf and mDNS crates for D-18 (Phase 7 dependency refresh).

Security and design reviews: not required (no tags).
