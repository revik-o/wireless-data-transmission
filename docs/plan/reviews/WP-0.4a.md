# Reviews: WP-0.4a Desktop skeleton, Rust workspace and IPC contract

## wdt-code-reviewer, round 1

Verdict: REQUEST_CHANGES

Blocking:

1. `wdt-eventstream/src/event_stream.rs`: `Err(_lagged) => None` discarded the broadcast `Lagged(n)` error. One shared channel of 64 for all event types meant a burst of one type evicted others; the reviewer proved a `TransferCompleted` is lost silently behind 64 progress events. Violates CODING_STYLE.md section 7 and TRANSFER_RELIABILITY.md I6.

Non-blocking: no range check on protocol `u64` fields; the 2^53 − 1 limit defined twice; pixel fields without units in `wdt-window-chrome`; a `DesktopPlatform` test that could not fail; `ControlMessage` variants built with struct literals instead of builders; public fields on `TransferStateChanged`; 16 copies of `#![forbid(unsafe_code)]`; stale `desktop/README.md`. For the orchestrator: `displayTitle?: string | null` in IPC exports, a root `.gitattributes` for LF line endings before Windows CI, the `Cargo.lock` header note, and the `**/generated/**` style gate exclusion against D-43.

Orchestrator direction: surface the lag in the stream (option a).

## wdt-code-reviewer, round 2

Verdict: APPROVE

- `subscribe::<E>()` yields `Result<Arc<E>, EventStreamLagged { skipped_event_count }>`, with one broadcast channel per event type (capacity 64 each). Tests `slow_subscriber_learns_the_count_of_missed_events` and `a_burst_of_one_event_type_does_not_evict_another_type` pin the behavior. The lock is released before `send` and never held across `.await`.
- All round 1 non-blocking items fixed: `SafeJsonInteger` with a single limit in `ProtocolLimits::MAXIMUM_JSON_INTEGER`, physical-pixel names, per-target platform tests, `ChunkRejection` and `EntryRestart` builders with unchanged wire JSON, private fields, workspace-level `unsafe_code = "forbid"`, accurate README.
- The scoped `clippy::struct_field_names` suppression is acceptable (CODING_STYLE.md section 2 allows attribute suppressions; it does not hide a defect). Applied before the commit: `#[expect]` instead of `#[allow]`.
- Checks: 60 tests pass; clippy (fresh copy), fmt and the style gate (80 files) clean; `ipc-contract.ts` byte-identical to round 1.

Open items routed by the orchestrator: lag contract and Kotlin parity (`MutableSharedFlow` suspends instead of reporting lag) to the architect (FU-6) and CODING_STYLE.md section 5; `.gitattributes` to the WP-0.5 brief; `Cargo.lock` header recorded in VERSION_BASELINE.md (36bd3da); the generated-file exclusion to the architect (FU-6).

Security and design reviews: not required (no tags).
