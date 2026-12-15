# WP-0.S2a reviews

## Engineer report, round 0 (summary, 2026-12-15)

**Change.** `s2-peer listen|announce` in `spikes/S2/desktop/` (22 files): socket2, blocking I/O, JSON-line output.
- It joins the group and sends on each interface, with a subnet broadcast fallback, unicast replies, own-fingerprint drop, and `ConnectionReset` ignored on Windows.
- `IP_MULTICAST_ALL` is turned off by default, measured: with Linux's default on, a socket that never joined the group receives group traffic; with it off it does not.
- New dependency: if-addrs 0.16.0, MIT OR BSD-3-Clause.

**Tests.** 29 unit tests and 8 integration tests. clippy, fmt and Windows-target clippy are clean.
- The namespace test runs two hosts without root: `unshare --user --map-root-user --net` plus a veth pair.
- The same-host tests print `SKIPPED` on this workstation, because wlan0 does not loop back its own multicast or broadcast; the suspected cause is rp_filter=2.

**Results.**
- In the namespaces: multicast, query with unicast reply, broadcast, and own-beacon drop all work.
- From the emulator to the host: a unicast beacon arrives and the reply returns. This was checked with `nc`; the S2b app was not run.

**Findings for Phase 1.**
- A broadcast address derived from the netmask is dropped unless the receiver's interface has `brd` set.
- `if-addrs` misses an interface while it briefly shows NO-CARRIER, so Phase 1 must re-enumerate when interfaces change.

**Needs checkpoint H1:** the Windows firewall, several Windows adapters, VPN and virtual adapters, a real access point, interface changes.

## wdt-code-reviewer, round 1

Verdict: REQUEST_CHANGES

Blocking:
1. `tests/support/mod.rs:50-71`: the reachability probe turns real failures (enumeration, bind, join, send, other receive errors) into `SKIPPED`, and it uses the code under test. Use plain sockets; skip only on a clean send followed by timeouts.
2. `tests/support/mod.rs:146`: `finish()` ignores the listener's exit status, so a dead listener passes the "nothing arrived" assertion at `multicast_membership_scope.rs:127`.
3. Builder rule: `ReadyLine`, `AnnouncedLine`, `BeaconListener` and `RunningListener`.
4. `two_namespaces.sh`: `pid` and `pids` are abbreviations.

Non-blocking:
- the script's exit status and cleanup trap, and `$!`;
- the uppercase-hex fingerprint rule goes in the README;
- count `ConnectionReset` in the announcer.

Confirmed:
- the contract bytes match Kotlin and Python;
- the reader loops swallow nothing;
- the README is honest;
- tests, clippy (both targets) and fmt pass.

The style gate excludes `spikes/**`, so the reviewer read the code by hand.

## Engineer report, fix round 1 (summary)

- The probe uses plain socket2 sockets and panics on real errors; it skips only after clean sends followed by timeouts.
- `finish()` asserts the exit status and a summary line.
- Builders are added.
- The script uses full names, `set -eu`, an EXIT trap, `$!`, and checks each exit status.
- A README note on fingerprint validation is added, and `ConnectionReset` is counted.
- All tests pass; same-host tests are still SKIPPED with a printed reason, and the namespace test runs for real.

## wdt-code-reviewer, round 2 (confirmation)

Verdict: APPROVE

All four blocking findings are fixed, with no new defects. Non-blocking: the probe ports are bound without SO_REUSEPORT, so a busy port fails instead of skipping, which is the safe direction.
