# L1 simulation layer evaluation (WP-0.7)

Checked 2026-12-22. Question source: `docs/testing/TRANSFER_RELIABILITY.md` section 5, L1. Existing baseline rows: `VERSION_BASELINE.md` (turmoil 0.7.2, kotlinx-coroutines-test 1.11.0).

## Candidates

| Item | Latest stable | Released | License | Maintenance | Notes |
|---|---|---|---|---|---|
| `turmoil` (tokio-rs) | 0.7.2 | 2026-04-24 | MIT | Repository pushed 2026-12-07 (open issues 4, not archived); 17.2 million downloads | The crate README says the network layer is being lifted into `turmoil-net` and the file system into `turmoil-fs`, and "expect the shape of this crate's API to change" |
| `turmoil-net` | 0.1.0 | 2026-05-04 | MIT | same repository | Simulated socket stack with a real TCP implementation (handshake, FIN, RST, MSS, backpressure); drop, partition, latency and reorder rules; import swapped behind `#[cfg(test)]` |
| `turmoil-fs` | 0.1.0 | 2026-10-19 | MIT | same repository | Per-host pending versus durable state, `fsync` promotes, a simulated crash discards pending state, seeded RNG drives the interleaving |
| `kotlinx-coroutines-test` | 1.11.0 (1.12.0-rc01 exists, not stable) | 2026-05-07 (baseline; Maven metadata updated 2026-12-18) | Apache-2.0 (POM) | JetBrains, tracks `kotlinx-coroutines` 1.11.0 (GitHub release 2026-05-08) | `runTest`, `StandardTestDispatcher`, `advanceTimeBy`, `advanceUntilIdle`, virtual time |
| `wdt-simulation` (this repository) | n/a | n/a | project license | 52 lines today: `seeded_sequence.rs` only | The state-machine driver is not built yet |

All licenses are permissive. None is GPL or AGPL.

## Fit against the L1 requirements

L1 needs: seeded replay of the same run; drop, delay, reorder at stream boundaries, cut at a random byte, half-open connections; a file system that keeps writes volatile until flush, tears the last write, and fails with "no space", "too large", "removed" and "permission denied"; every run checks I1 to I6; shared scenario vectors in both languages.

- Design rule 1 of the same document makes the engine a sans-IO state machine (D-25). The state machine needs a seeded scheduler and fault ports, not sockets. `turmoil` helps only the thin socket drivers.
- `turmoil` needs the production code to run on tokio sockets inside its simulated hosts, and the transfer engine would then be tested through the driver, which reintroduces tokio scheduling concerns that D-25 removes. The 0.7 API is announced to change; `turmoil-net` and `turmoil-fs` are 0.1.0.
- `turmoil-fs` models crash and torn data, but its README does not list "no space", "too large", "removed" or "permission denied" injection: Unverified (README only was read). The `Journal` and `FileStore` ports of rule 2 would need these in any case.
- Seed replay: `turmoil` is deterministic given its seed (the `rand` 0.9 dependency, README statements); how it composes with the engine's own `RandomSource` was not tested.

## Recommendation

- Rust: keep the `wdt-simulation` approach for L1. Extend it with a seeded scheduler, simulated `Transport`, `FileStore`, `Journal` and `Clock` ports, and the fault list above; these ports are required by D-25 and by the shared vectors regardless of any framework. Do not add `turmoil` as a dependency now. Re-evaluate `turmoil-net` and `turmoil-fs` when each has a release beyond 0.1.x and the `turmoil` re-organization has landed, and only for L2-style tests of the tokio socket drivers. If adopted early, pin the exact 0.x version in VERSION_BASELINE.md with the exit condition "API stable".
- Kotlin: use `kotlinx-coroutines-test` 1.11.0 for the drivers: `runTest` with a `StandardTestDispatcher`, a `TestScope` clock injected as the engine's `Clock` port, and the seeded scheduler of `android/core/simulation` as the only source of ordering. Requirement: inject every dispatcher, because code that touches `Dispatchers.IO` or `Dispatchers.Default` leaves virtual time and loses determinism. The same library is already in the baseline, so no new dependency row.
- Cross-language: both implementations must run the same vectors in `docs/protocol/vectors/reliability/`; the choice above keeps that independent of either framework.

Contradictions: none with D-25 or TRANSFER_RELIABILITY.md; section 5 says "evaluate" and this is the result. `ARCHITECTURE.md` line 220 lists this evaluation as open; the orchestrator can close it.

## Sources

- T1. crates.io API for `turmoil`: https://crates.io/api/v1/crates/turmoil (max stable 0.7.2, created 2026-04-24, MIT), checked 2026-12-22
- T2. crates.io API for `turmoil-net` and `turmoil-fs`: https://crates.io/api/v1/crates/turmoil-net , https://crates.io/api/v1/crates/turmoil-fs (0.1.0, 2026-05-04 and 2026-10-19, MIT), checked 2026-12-22
- T3. Repository and READMEs of `turmoil`, `turmoil-net`, `turmoil-fs` (default branch, last commit 2026-12-07): https://github.com/tokio-rs/turmoil , checked 2026-12-22
- T4. GitHub API for repository metadata: https://api.github.com/repos/tokio-rs/turmoil , checked 2026-12-22
- T5. Maven Central metadata and POM: https://repo1.maven.org/maven2/org/jetbrains/kotlinx/kotlinx-coroutines-test/ (latest 1.12.0-rc01, stable 1.11.0, Apache-2.0), checked 2026-12-22
- T6. kotlinx.coroutines release 1.11.0 (2026-05-08): https://github.com/Kotlin/kotlinx.coroutines/releases , checked 2026-12-22
- T7. `docs/testing/TRANSFER_RELIABILITY.md` sections 2 and 5; `desktop/crates/wdt-simulation/src`, read 2026-12-22
