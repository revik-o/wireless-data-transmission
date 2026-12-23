# WDT fuzz targets

Coverage-guided fuzzing of the decoders that read bytes from the network or from a scanned code (WP-1.3d). The engine is libFuzzer through `libfuzzer-sys`, built with the pinned stable toolchain of `desktop/rust-toolchain.toml`: `.cargo/config.toml` turns on the SanitizerCoverage pass with stable `-C` flags, so no nightly toolchain and no `cargo fuzz` install are needed. AddressSanitizer needs nightly and is not used; `wdt-protocol` and `wdt-session` forbid `unsafe`, so the targets look for panics, overflow (release profile with overflow checks and debug assertions), slow inputs and runaway memory. The runner fails an input that takes longer than 1 second. It runs every target with `RLIMIT_AS` at 512 MiB, so an allocation that would take the address space past that aborts the target, and with a libFuzzer resident memory limit of 256 MB. A target needs about 60 MiB of address space, so growth that stays under these limits is not detected.

The crate is its own Cargo workspace, excluded from `desktop/Cargo.toml`, so it stays out of the normal build, `cargo test --workspace` and the `cargo deny` graph. Linux x86-64 only.

| Target | Entry point | Oracle besides "no panic" |
|---|---|---|
| `record_decoder` | `Record::decode`, then `ControlMessage::decode` on a control body | a decoded record encodes back to the same bytes |
| `control_message_decoder` | `ControlMessage::decode`, `ControlMessage::decode_first_record_of_session` | a decoded message encodes and decodes, with the same function, to the same message |
| `connection_intent_decoder` | `ConnectionIntent::decode` | a decoded intent encodes and decodes to the same intent |
| `discovery_datagram_decoder` | `DiscoveryDatagram::decode` | none |
| `qr_pairing_code_parser` | `QrPairingCode::parse` with five fixed local subnets | an accepted host is private or link-local and never a subnet's network or broadcast address |

## Running

```
python3 desktop/fuzz/fuzz_campaign.py --seconds-per-target 600
```

The script builds the targets (`cargo build --release --locked` in this folder), writes seed corpora from `docs/protocol/vectors/` (never committed), runs every target in parallel and prints one line per target with executions, duration, new corpus units and findings. It exits with 1 when any target writes a crash, timeout or out-of-memory artifact during this run, exits with a failure or reports no executed input. Artifacts of earlier runs stay on disk and are not counted; an earlier artifact that a run writes again is. Corpora, artifacts and logs live under `~/.cache/wdt-fuzz/<target>/`, never under `/tmp`. `--targets`, `--work-directory` and `--skip-build` narrow a run.

A single target by hand: `cd desktop/fuzz && cargo build --release --locked && target/x86_64-unknown-linux-gnu/release/record_decoder <corpus directory>`, without the limits of the runner. A crash artifact replays with the same binary and the artifact path as its only argument; every fixed finding becomes a regression test in the crate that owns the decoder.

## Tests

```
cd desktop/fuzz && python3 -B -m unittest discover -s tests -t . && cargo fmt --all --check && cargo clippy --locked --all-targets -- -D warnings
```
