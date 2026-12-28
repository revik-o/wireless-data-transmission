# Transfer reliability: invariants, failure catalog and test lab

Owner: `wdt-test-engineer` for the lab and the suites, `wdt-architect` for the rules in PROTOCOL.md. Decision D-25.

Goal: a transfer either finishes with every byte verified, or stops in a clear state that tells the user what happened and what to do. It never corrupts data, never loses acknowledged data, never overwrites a user's file, and never hangs without an explanation. This document lists what must hold, every failure we expect, how each one is handled, and how the lab proves it.

## 1. Invariants

Every test in every layer checks these. A violation of I1, I2 or I5 is a release blocker, with no exceptions.

| ID | Invariant | Checked by |
|---|---|---|
| I1 Integrity | A file under its final name is byte-identical to the source as it was listed: every chunk digest and the entry digest verified. Unverified data is never visible under a final name. | Tree digest of source and destination; no final file without a verified journal record |
| I2 Durability | Every chunk the receiver acknowledged survives a process kill and a power loss on storage that honors flush. | Crash scenarios compare the sender's acknowledged set with the receiver's data after restart |
| I3 Automatic recovery | After any transient fault (network loss, process kill, reboot, sleep, address change) the transfer continues from the last acknowledged chunk without user action, as long as both devices run WDT and can reach each other. Exception: Android force-stop waits until the user opens the app. | Scenario deadline reached in a terminal state; re-sent bytes within the bound in section 8 |
| I4 No leaks | After every terminal state, open files, sockets, threads and coroutines return to the baseline; no temporary files remain except paused transfers; memory does not grow across transfers. | Resource counts from `/proc/<pid>` or the peer's `--json` status before and after; soak drift |
| I5 Safety | No write outside the save folder; no existing file modified or replaced; links never followed; no data accepted from an unauthenticated peer. | Canary files with known digests in the destination; path audit of every created file |
| I6 Clear outcome | Each side reaches exactly one terminal state, the same on both sides except in the four cases of PROTOCOL.md 7.5 step 9: completed, completed with failed items (each with a reason), cancelled, or failed (with a reason). Every waiting state names its cause and offers an action. No waiting state lasts forever without a timeout or a user choice. | Trace has one terminal event per side and they agree outside those cases; UI tests for every waiting state |

## 2. Design rules that make this testable

1. The transfer engine is a deterministic state machine without I/O in both languages ("sans-IO"). Inputs: decoded records and control messages, timer expirations, storage results, network change notices and user commands. Outputs: records to send, storage operations, timers to start, and events. Thin drivers execute the outputs with real sockets, files and clocks. Decision D-25.
2. Every dependency of the engine sits behind a port: `Transport`, `FileStore`, `Journal`, `Clock` (monotonic), `RandomSource`, `NetworkMonitor`. The lab swaps them for simulated versions.
3. All timeouts use a monotonic clock. Wall-clock time is used only for display and file modification times.
4. The engine emits the trace events in section 6 with identical names and fields in Kotlin and Rust.
5. Every constant that affects recovery (timeouts, backoff, retry counts, reserves) lives in one configuration object per implementation, with the values from PROTOCOL.md section 8. The lab may shorten them for fast runs. Production code never reads test values.
6. The peers used by the lab are `wdt-cli` (Rust) and `android/core/jvm-peer` (Kotlin on the JVM). Both offer `--trace <file>`, `--json` status output and, in test builds only, `--fault-plan <file>` for faults that the network cannot produce, such as corrupting one chunk on one stream.

## 3. Failure catalog

Lab layers: L1 deterministic simulation, L2 fault-injection lab on Linux, L3 platform suites (Android emulators, Windows and Linux CI), L4 owner's real devices, L5 soak. Details in section 5.

### 3.1 Network

| ID | Failure | Required behavior | Layers |
|---|---|---|---|
| F-N1 | Wi-Fi or link drops for seconds | Reconnect with backoff and resume from the acknowledged chunks. Never restart from zero. | L1 L2 L3 L4 |
| F-N2 | Outage of minutes or hours | Timed attempts for 15 minutes, then "Waiting for <device>"; resume at once when discovery sees the device again or the user taps Retry. The receiver keeps partial data for the retention period. | L1 L2 L4 |
| F-N3 | Silent blackhole or half-open connection (no reset arrives) | Detected within 60 seconds by the receive timeout or the write stall timeout, then reconnect. | L1 L2 |
| F-N4 | Connection reset | Immediate reconnect attempt. | L1 L2 |
| F-N5 | High latency, jitter, low bandwidth | Completes without spurious timeouts, because timeouts measure silence, not duration. | L2 |
| F-N6 | Packet loss and reordering | Completes; TCP recovers; no protocol errors. | L2 (needs netem) |
| F-N7 | One data stream dies or stalls while others work | Its unacknowledged chunks are re-queued on other streams; the stream reopens; a stream without progress for 30 seconds while others progress is closed and reopened. One stream never fails a transfer. | L1 L2 (fault plan) |
| F-N8 | IP address of either peer changes (DHCP, roaming, other network) | The sender finds the receiver by fingerprint through discovery and reconnects to the new address. | L1 L2 L4 |
| F-N9 | Several interfaces, virtual adapters (Docker, VirtualBox, VPN) | Beacons on every suitable interface, virtual ones skipped by default; peers deduplicated by fingerprint; the next known address is tried when one fails. | L2 L4 |
| F-N10 | Multicast blocked or filtered | Broadcast fallback, unicast queries to last-known addresses of trusted devices, manual address and QR. Reconnecting an ongoing transfer never depends on multicast. | L2 L4 |
| F-N11 | Client isolation (guest Wi-Fi, hotels) | The reachability self-test explains that the network blocks device-to-device traffic and suggests a hotspot or the relay. Nothing hangs. | L2 L4 |
| F-N12 | Inbound connections blocked by a firewall (Windows Public profile, firewalld, ufw) | Diagnostics show which direction fails and how to fix it; the installer adds a rule for private networks. | L3 L4 |
| F-N13 | VPN captures or blocks local traffic | Android binds sockets to the Wi-Fi network (API 21+); desktop binds to the LAN interface address; diagnostics name the VPN. | L4 |
| F-N14 | Android Wi-Fi without internet, system prefers mobile data | Sockets bound to the Wi-Fi `Network` keep LAN traffic on Wi-Fi (API 21+). | L3 L4 |
| F-N15 | The phone is the hotspot | Discovery and sessions on the tethering interface with unbound sockets. | L4 |
| F-N16 | Wi-Fi power saving with the screen off (KitKat sleep policy, Doze) | Foreground service, partial wake lock and Wi-Fi lock while a transfer is active; none while idle. | L3 L4 |
| F-N17 | Old half-open sessions still registered when the sender reconnects | Newest session for a transfer wins; older ones are closed; session limits never block the reconnect of a trusted device; a device unknown to the receiver can get `limitExceeded` (transient) until its earlier session is done. | L1 L2 |

### 3.2 Processes and power

| ID | Failure | Required behavior | Layers |
|---|---|---|---|
| F-P1 | Receiver killed (kill -9, low-memory killer, OEM battery killer) | On restart the journal is intact, partial files are validated, and the sender's reconnect resumes the transfer. | L1 L2 L3 L4 |
| F-P2 | Sender killed | On restart, unfinished outgoing transfers resume from the sender's journal. Sources that are no longer readable (for example an Android share grant that ended) ask the user to share again; other entries continue. | L1 L2 L3 |
| F-P3 | Android force-stop | Nothing runs until the user opens the app, then everything resumes. Documented limitation; the receiver waits within its retention period. | L3 |
| F-P4 | Sleep or suspend (lid closed, Doze) | Desktop prevents idle sleep during transfers (Windows `SetThreadExecutionState`, Linux logind inhibitor), but not forced sleep. After wake, dead sessions are detected through network change and resume notices, then reconnect. | L2 (freeze with SIGSTOP and SIGCONT) L4 |
| F-P5 | Reboot of either device | As F-P1 and F-P2, plus start at sign-in on desktop (opt-in) and the boot rules of ANDROID_PLATFORM_MATRIX.md for the receiver service. | L3 L4 |
| F-P6 | App update installed during a transfer | Resume after the update; journal migrations are tested with journals written by the previous version. | L1 L3 |
| F-P7 | Memory pressure on old phones (512 MiB to 1 GiB RAM) | Bounded buffers; chunks are hashed and written as segments arrive, never held whole; manifests are paged from SQLite. | L1 L3 L4 |
| F-P8 | Desktop WebView crash or reload | The Rust engine keeps running; the UI subscribes again and shows the current state. | L3 |
| F-P9 | Wall clock jumps (manual change, NTP, daylight saving time) | No effect on timeouts, because they use the monotonic clock. | L1 |

### 3.3 Storage and files

| ID | Failure | Required behavior | Layers |
|---|---|---|---|
| F-S1 | Not enough space before the start | Decision `insufficientStorage` with the needed and available bytes. | L1 L2 |
| F-S2 | Disk fills up during the transfer | Pause with reason `insufficientStorage`, keep verified data, check free space every 10 seconds, continue automatically when there is room, or cancel on request. | L1 L2 L3 |
| F-S3 | File larger than the destination file system allows (FAT32: 4 GiB minus 1 byte) | That entry fails with `fileTooLargeForDestination`; the others continue. Detected at entry start by pre-allocation or the file system type. | L2 L3 L4 |
| F-S4 | Removable storage removed or unmounted (SD card, USB drive) | Pause with `storageUnavailable`; after remount validate partial files and continue; on a different or formatted volume restart the affected entries. | L2 L3 L4 |
| F-S5 | Destination folder deleted or renamed, or access revoked | Recreate subfolders while the save folder exists; otherwise pause with `storageUnavailable` and ask for a folder. | L1 L2 L3 |
| F-S6 | Crash between data write and journal update, torn writes, storage that ignores flush | Durability order (data flush, then journal commit, then acknowledgement). On resume, re-hash the last verified chunk of each partial entry; on mismatch, mark it missing and receive it again. | L1 L2 |
| F-S7 | Final name already exists, including case-insensitive matches (`README.md` and `Readme.md` on NTFS, FAT or Android shared storage) | Never overwrite. Reserve the name with an exclusive create, then move the verified file onto the reservation. Collisions get ` (1)`, ` (2)`. | L1 L2 L3 |
| F-S8 | Name not valid on the destination (reserved names such as `CON`, characters such as `<`, `>`, `:`, `?`, `*`, backslash and the vertical bar, a trailing dot or space, control characters) | Deterministic receiver-side mapping from PROTOCOL.md; the transfer details show original and saved names. | L1 L2 L3 |
| F-S9 | Path too long (Windows 260 characters, components over 255 bytes, deep trees) | Mapping shortens components with a hash suffix; Windows uses extended-length paths internally and warns about paths longer than 259 characters. | L1 L3 |
| F-S10 | Source changes while being sent (growing log file, edited document) | `entryRestart` with reason `sourceChanged`; after three restarts the entry fails with `sourceChanged`. | L1 L2 |
| F-S11 | Source deleted or unreadable (permission, Windows exclusive lock, ejected media, expired Android share grant) | Three read attempts within 10 seconds, then `entryUnavailable`; other entries continue. | L1 L2 L3 |
| F-S12 | Special entries in a sent folder: links, link loops, FIFOs, sockets, device files, names that are not valid UTF-8 | Directory links are never followed; special files are skipped and listed to the user; undecodable names are mapped with a hash suffix. A FIFO is never opened, because reading it can block forever. | L2 L3 |
| F-S13 | Windows antivirus or indexer holds a handle on the finished file | Retry the final move with backoff for up to 15 seconds, then fail the entry with a clear reason. | L3 |
| F-S14 | Destination supports only sequential writes (some Android document providers) | Receive into app-private staging with random access and copy at entry completion; the free-space check covers both copies. | L3 L4 |

### 3.4 Protocol and peers

| ID | Failure | Required behavior | Layers |
|---|---|---|---|
| F-R1 | Duplicate chunk (acknowledgement lost, or after a resume) | Idempotent: an identical verified chunk is acknowledged again without writing. | L1 |
| F-R2 | Chunk digest mismatch | `chunkRejection` and resend; after three mismatches of the same chunk the entry fails with `digestMismatch` and the traces are kept. | L1 L2 (fault plan) |
| F-R3 | Entry digest mismatch at the end of an entry | The receiver keeps the file unpublished, sends `entryRestart` with `entryDigestMismatch`; a second mismatch fails the entry. | L1 |
| F-R4 | Journals disagree after a crash | The receiver's `resumeState` is authoritative; the sender re-sends whatever the receiver lacks. | L1 |
| F-R5 | Offer repeated after a reconnect, before the decision arrived | Same transfer identifier, same stored decision; the user is never asked twice. | L1 |
| F-R6 | Malformed or hostile input (lengths, JSON, unknown records, ranges, paths) | Error and close; never crash; never allocate beyond the limits. Fuzzed where a target exists (TEST_STRATEGY.md section 1.1). | L1 L2 |
| F-R7 | Version mismatch | Preamble status `01`; the UI says which device needs an update. | L2 |
| F-R8 | Peer stops reading (frozen process, full buffers) | Write stall timeout of 60 seconds, then reconnect; the unacknowledged window bounds memory. | L1 L2 |
| F-R9 | Large numbers: files over 4 GiB, chunk index 512 and higher, 10,000,000 entries | 64-bit offsets everywhere; vectors with offsets above 2^32. | L1 L2 |
| F-R10 | Cancel races (during reconnect, on both sides at once, during the final move) | Exactly one terminal state per side, partial files removed, a cancelled transfer never comes back after a restart. | L1 |

### 3.5 User experience

| ID | Failure | Required behavior | Layers |
|---|---|---|---|
| F-U1 | A waiting state without explanation | Every waiting state names its cause and offers an action (section 7). | L3 L4 |
| F-U2 | Partial success hidden | "Completed with N failed items" lists each item, its reason and a retry action on both devices. | L1 L3 |
| F-U3 | A bug cannot be diagnosed | "Copy diagnostics" builds a bundle: traces, versions, network self-test, no file names unless the user opts in. | L3 L4 |

## 4. Recovery classes

The engine classifies every failure before it acts. A test checks the class of every error code.

| Class | Examples | Action |
|---|---|---|
| Transient | Timeouts, resets, unreachable peer, network change, process restart | Retry automatically (PROTOCOL.md reliability rules) |
| Needs the user | Storage full, storage removed, permission missing, share grant lost, peer not found after the timed window | Pause, explain, offer an action, continue automatically when the cause disappears where that can be detected |
| Per entry | Too large for the destination, source unreadable, source keeps changing, repeated digest failures of one entry | Fail that entry only, continue the rest; the transfer never sends a failed entry again |
| Permanent | Malformed messages | Stop with a clear reason; never retry in a loop |
| Permanent, for the session or the attempt only | Version mismatch, untrusted peer, over the rate for unknown devices | End that session or attempt. A transfer tries again with backoff in its timed window, then waits for the device, and meanwhile shows the reason and offers the cancel (PROTOCOL.md section 9 and 7.14) |

## 5. The lab

### L1 Deterministic simulation (every push; 10,000 seeds nightly)

- Rust: the engine state machines driven by a seeded scheduler in `desktop/crates/wdt-simulation`. Decision (architect batch 6, evidence in `docs/research/simulation-layer.md`): keep `wdt-simulation` and do not adopt `turmoil` now. The state machines need no framework, `turmoil` would pull tokio scheduling back into the engine tests that D-25 removes, its 0.7 API is announced to change, and `turmoil-net` and `turmoil-fs` are 0.1.0. Re-evaluate when both have a release beyond 0.1.x, and then only for L2-style tests of the socket drivers.
- Kotlin: a seeded scheduler in `android/core/simulation` with `kotlinx-coroutines-test` 1.11.0 virtual time (`runTest`, `StandardTestDispatcher`) for the drivers. Every dispatcher is injected, because code that touches `Dispatchers.IO` or `Dispatchers.Default` leaves virtual time and loses determinism.
- The simulated network can drop, delay, reorder at stream boundaries, cut connections at a random byte, and leave connections half-open.
- The simulated file system keeps writes volatile until flush. A crash discards unflushed data and may tear the last write. It can fail with "no space", "too large", "removed" and "permission denied" at chosen operations.
- Every run checks I1 to I6. A failure prints the seed; the same seed replays the same run in that language.
- Shared scenario vectors in `docs/protocol/vectors/reliability/`: input event sequences with the expected outputs, run by both state machines. This keeps recovery behavior identical across languages.

### L2 Fault-injection lab on Linux (CI scenarios on every push, full suite on pull requests into main and nightly)

- `tools/transfer-lab/transfer_lab.py` (Python standard library only) re-executes itself inside `unshare`, rootless on a workstation (`--user --map-root-user --net --mount`) and under `sudo` in CI (`--net --mount`, because Ubuntu 24.04 restricts unprivileged user namespaces). Inside it, each peer lives in its own network namespace. Two veth pairs join them to the lab root namespace (sender to lab root, lab root to receiver), and Toxiproxy runs in the lab root namespace between them. Each peer has its own address, the link can be cut, and nothing touches the host's interfaces, routes or firewall.
- Faults: `ip link set down/up`, address changes, `iptables` drops for blackholes and multicast blocking, Toxiproxy (MIT) for latency, bandwidth, timeout, reset and data limits, and `tc netem` for loss, reordering and jitter when the kernel has `sch_netem`. The lab applies netem to both ends of the receiver's veth pair, so each direction is impaired once, with a seed taken from the scenario. Netem scenarios run only on the owner's workstation, never in GitHub CI (owner answer Q-37): they form the suite `netem`, and the owner runs `python3 tools/transfer-lab/transfer_lab.py run --suite netem` before each promotion (rootless or under `sudo`). A CI run (`--environment ci`) lists every netem scenario with the result `localOnly` and the reason "netem scenarios run on the owner's workstation (Q-37)", without touching `tc`: not passed, not skipped, not failing. A local run reports a netem scenario as skipped when `tc` or the module is missing, never as passed; when `tc` has no `seed` option the scenario runs unseeded and the report says so.
- Process faults: kill -9, SIGSTOP and SIGCONT to freeze a peer, restarts.
- Storage faults: size-limited tmpfs for disk full (a size at the start, or `limitFreeSpace` and `releaseFreeSpace` during the run), loop-mounted FAT32 image for the 4 GiB limit and name rules, unmount and remount, permission changes, deleting the destination folder, modifying and deleting source files during the transfer. A loop device needs real root: the rootless local lab reports the FAT32 scenarios as skipped with the reason, and CI runs them under `sudo`.
- A scenario can carry `pendingProductionEngine`: invariants that the S3 prototype cannot meet because the production engine does not exist yet. The run reports `expectedFailure` with the reason, keeps the evidence of the failed checks, and reports `unexpectedPass` (a failing result) as soon as the pending invariants hold, so the marker is removed. A failure outside the pending list is a plain failure.
- Peer pairings: Kotlin to Rust, Rust to Kotlin, Rust to Rust, Kotlin to Kotlin. The lab pre-pairs the peers with the test-only trust import command.
- The invariant checker compares source and destination tree digests, checks canary files, scans for leftover `.wdtpart` files, reads both traces, and samples open files and threads from `/proc`.
- Outputs: a JSON report per run, a Markdown summary, and the traces of failed runs, under `lab-reports/` (ignored by git). The summary of each nightly run is attached to the CI run.

### L3 Platform suites

- Android emulators, API 19 and API 37, nightly: `am force-stop`, `am kill`, `svc wifi disable/enable`, airplane mode, `dumpsys deviceidle force-idle`, `dumpsys battery unplug`, `pm revoke` (the system kills the app), storage filled with a large file, a FAT32 SD card image on API 19, app update with `adb install -r` during a transfer, emulator console `network delay` and `network speed`. The emulator reaches the host peer at `10.0.2.2`; the host reaches the emulator through `adb forward`.
- Windows CI: a helper holds file handles during the final move, reserved names, invalid characters, case collisions, long paths, sleep prevention calls, UI reload during a transfer with tauri-driver.
- Linux CI: the L2 lab itself, plus desktop integration of network change notices.

### L4 Real devices (owner, at checkpoints)

`tools/transfer-lab/device_campaign.py` drives phones over adb and desktops over `wdt-cli`. It prompts for physical actions (walk out of Wi-Fi range, restart the router, pull the SD card, close the laptop lid, switch Wi-Fi networks), collects traces and diagnostics bundles automatically, and writes a report. The steps are in MANUAL_TEST_CHECKLIST.md.

### L5 Soak

- Mixed transfers (large files, folders of small files, clipboard items) in all four pairings, with a random fault every 5 to 15 minutes.
- Nightly on CI for 5 hours, because GitHub-hosted jobs stop after 6 hours.
- 12 hours on the owner's workstation before each promotion to `main`: `python3 tools/transfer-lab/transfer_lab.py soak --hours 12`, started in the background by the checkpoint preparation.

## 6. Observability

Both implementations write the same JSON-lines trace. One object per line, field names as in PROTOCOL.md:

```json
{"monotonicMilliseconds":81234,"epochMilliseconds":1765650000000,"implementation":"kotlin","event":"chunkAcknowledged","transferIdentifier":"6f1c2a9e-5b7d-4e8f-9a0b-1c2d3e4f5a6b","entryIndex":3,"chunkIndex":17,"streamIndex":2,"byteCount":8388608}
```

Events: `sessionOpened`, `sessionClosed` (with `reason`), `handshakeCompleted`, `offerSent`, `decisionReceived`, `manifestBatchSent`, `chunkSent`, `chunkVerified`, `chunkRejected`, `chunkAcknowledged`, `journalCommitted`, `entryEnded`, `entryCompleted`, `entryRestarted`, `entryUnavailable`, `transferPaused` (with `reason`), `reconnectScheduled` (with `attempt` and `delayMilliseconds`), `reconnectSucceeded`, `transferResumed`, `transferCompleted`, `transferCancelled`, `transferFailed` (with `errorCode`), `storageChecked` (with `availableBytes`), `networkChanged`.

- File names never appear in traces. Entries are identified by index. The diagnostics bundle adds names only when the user opts in.
- The S3 prototype (`s3-peer --trace`, the only Rust peer the lab runs until `wdt-cli` has a trace) writes a subset: `sessionOpened`, `handshakeCompleted`, `chunkSent`, `chunkAcknowledged`, `sessionClosed` (with `reason` `completed` or `connectionLost`), `reconnectScheduled` (with `attempt` and `delayMilliseconds`), `reconnectSucceeded`, `transferResumed` and exactly one terminal `transferCompleted` or `transferFailed` as the last line. It writes no `offerSent`, `decisionReceived`, `manifestBatchSent`, `chunkVerified`, `chunkRejected`, `journalCommitted`, `entryEnded`, `entryCompleted`, `entryRestarted`, `entryUnavailable`, `transferPaused`, `transferCancelled`, `storageChecked` or `networkChanged`. Scenarios that need one of these carry `pendingProductionEngine` (section 5, L2).
- Prototype error codes in `transferFailed.errorCode`: `connectionLost`, `storageFailure`, `peerNotReachable`, `digestMismatch`, `protocolViolation`. They are not the error codes of PROTOCOL.md section 9: `storageFailure` covers every failed write or sync, with no distinction between `insufficientStorage`, `storageUnavailable` and `fileTooLargeForDestination`. Scenarios for those expect the PROTOCOL.md code, so they are pending.
- `entryIndex`: the prototype transfers one implicit entry, so `entryIndex` is 0 wherever it appears: on `chunkSent`, `chunkAcknowledged`, `sessionOpened`, `handshakeCompleted`, `reconnectSucceeded` and `transferResumed` of the sender, and on `chunkAcknowledged` of the receiver. The receiver's session events, `sessionClosed`, `reconnectScheduled` and the terminal events carry none. Production traces carry the real index.
- `tools/transfer-lab/trace_diff.py <left> <right>` aligns two traces of the same scenario, for example a Kotlin and a Rust trace, and reports the first divergence. Events are compared per lane (one lane per `streamIndex`, one for events without it), because the interleaving of streams is not deterministic. Timing fields, `implementation`, `transferIdentifier`, `delayMilliseconds` and `availableBytes` are ignored (`--ignore-field` adds more, `--ignore-event` drops event names). Exit code 0 means the traces agree, 1 means they diverge (the report names the lane, the event number, both lines, the differing fields and the preceding equal events), 2 means a trace is unreadable.
- The network self-test (in both apps and in the diagnostics bundle) reports interfaces, the bound Android network, multicast loopback, VPN presence, the Windows network profile and firewall rule, and a two-way reachability test with a chosen peer.

## 7. What the user sees

Provisional copy; the designer finalizes it (DESIGN_INVENTORY.md gaps).

| Situation | Message | Actions |
|---|---|---|
| Peer unreachable, retrying | "Waiting for Pixel 8. The transfer continues on its own." | Cancel |
| Peer unreachable after 15 minutes | "Pixel 8 is not reachable. Open WDT on it and check that both devices are on the same network." | Retry, Cancel |
| Storage full | "Not enough space on this device: 2.1 GB more needed. The transfer continues when space is free." | Choose another folder, Cancel |
| File too large for the card | "Video.mkv is larger than 4 GB. This SD card (FAT32) cannot store it." | Save to internal storage, Skip |
| Storage removed | "The SD card was removed. Insert it to continue." | Choose another folder, Cancel |
| Permission missing | "WDT needs access to local devices to continue." | Grant, Cancel |
| Source changed | "Report.docx changed while sending. Sending it again." | none |
| Source unreadable | "notes.db could not be read. It may be open in another app or deleted." | Retry item, Skip |
| Share grant lost (Android) | "Share these files again to finish sending them." | Share again, Cancel |
| Version mismatch | "ThinkPad uses an older WDT. Update it to continue." | Cancel |
| Peer refuses as untrusted | "Pixel 8 does not accept this device. Check its visibility setting, or pair the devices again." | Cancel |
| Refused for the rate | "Pixel 8 has had too many requests from new devices. The transfer is offered again on its own." | Cancel |
| Network isolates devices | "This network does not let devices talk to each other. Use a hotspot or another network." | Run network test |
| Windows Public network | "Windows blocks incoming transfers on Public networks." | Open network settings, Allow WDT |
| Repeated verification failure | "photo.jpg failed verification three times. The storage may be failing." | Copy diagnostics |
| Partial data expired | "The other device discarded the unfinished transfer after 15 minutes. Send it again." | Send again |

## 8. Service levels

Measured by the lab and reported at every checkpoint and promotion.

| Metric | Target |
|---|---|
| I1, I2, I5 violations | 0 in every layer |
| Automatic recovery from transient faults | At least 999 of 1,000 runs (25 transient scenarios, 4 pairings, 10 runs each). The other runs end in a clear terminal or waiting state, never a hang |
| Time to continue after connectivity returns | 95th percentile at most 10 seconds on the same address, at most 30 seconds after an address change |
| Re-sent data after a resume | At most the unacknowledged window (256 MiB) plus one chunk per stream |
| Engine working memory | Independent of file size and entry count: at most 64 MiB on desktop and 24 MiB on the legacy Android flavor |
| Leaks | Files, sockets and threads back to baseline after each transfer; memory drift under 5% after the first soak hour |
| Soak | 12 hours with zero I1, I2, I5 violations and zero hangs |

## 9. Exit criteria per phase

| When | Criteria |
|---|---|
| Phase 0 exit (WP-0.7) | The lab starts two peers in namespaces, runs one smoke scenario with the S3 prototype in CI, and the trace schema and scenario format are committed |
| Gate G1 (WP-1.11, WP-1.12) | L1 green with 1,000 seeds per push and 10,000 nightly in both languages; every F-R scenario and the network, process and storage scenarios that need no platform are green in all four pairings |
| Checkpoint H1 (WP-2.11) | Android L3 scenarios green on API 19 and API 37; owner's real-device steps for H1 pass |
| Checkpoint H2 (WP-3.9) | Windows and Linux L3 scenarios green |
| Checkpoint H4 (WP-8.2) | Soak and real-device campaign meet section 8 |

## 10. Experiments

Questions the lab answers with data before the architect fixes constants. Each experiment gets a file in `docs/research/experiments/` with hypothesis, setup, raw numbers, result and the decision it changes.

| ID | Question |
|---|---|
| E1 | Chunk size of 1, 4, 8 or 16 MiB: throughput against data re-sent after a fault, on the API 19 device and on desktop |
| E2 | One to four streams on 2.4 GHz, 5 GHz and Ethernet |
| E3 | Cost of flushing per chunk against per acknowledgement batch on eMMC, SD cards and SSDs |
| E4 | Ping interval and silence timeout against false disconnects on congested Wi-Fi |
| E5 | Reconnect backoff against time to continue after roaming between access points |
| E6 | Hashing and encryption throughput on the KitKat CPU, and whether hashing must move to its own thread |

## 11. Work packages

| WP | Content |
|---|---|
| WP-0.7 | Lab foundation: namespaces, Toxiproxy, runner, scenario format, invariant checker, trace schema, smoke scenario in CI |
| WP-1.11 | Simulation suites in both languages and the reliability scenario vectors |
| WP-1.12 | Fault-injection scenarios for the whole catalog that Linux can host, in all four pairings, with the CI and nightly suites |
| WP-2.11 | Android reliability suites on API 19 and API 37 emulators |
| WP-3.9 | Desktop reliability suites on Windows and Linux |
| WP-8.2 | Soak, real-device campaign script, final service level report |
