# WP-0.S2b reviews

## Engineer report, round 0 (summary, 2026-12-15)

**Change.** A Gradle project of its own in `spikes/S2/android/` (60 files). It has three flavors: `permitted37`, `bare37` and `implicit36`. It includes:
- a beacon sender and receiver: MulticastSocket, MulticastLock, broadcast fallback, unicast reply, own-fingerprint drop, and Wi-Fi binding from API 22;
- a Python host peer and phase scripts that clean up after themselves (the `redir` is removed);
- text results for API 19, API 37 and two emulators.

**Test runs.** API 19 and API 37: loopback 11/11, host 6/6, local network 9/9. Two API 37 emulators: 1/1 on each side. The style gate is clean.

**Results.**
- Loopback discovery works on both API levels, even without the lock, because the emulator does not filter.
- Emulator NAT: device unicast and broadcast reach the host, and replies come back. Multicast does not cross in either direction. Host-to-device traffic needs `adb emu redir`.
- API 37, targeting 37 without the permission:
  - UDP to the group, broadcast or LAN unicast fails with `EPERM`;
  - TCP connect times out silently;
  - inbound traffic is dropped silently;
  - bind and `joinGroup` succeed.
  - Granting the permission fixes everything. Apps targeting 36 work, and report the permission as granted.
- Two API 37 emulators on a shared virtual Wi-Fi exchange multicast and unicast, but not broadcast. API 19 cannot take part.

**Needs checkpoint H1:** real access point multicast, the lock with the screen off, real broadcast, interface choice, the permission dialog and its revocation, and API 19 to 37 discovery on real devices.

**Open issues.**
- One test race (the host answered first) was fixed by matching on fingerprint.
- A one-off "Socket closed" crash was fixed by catching `IOException`; its trace was not kept.

## wdt-code-reviewer, round 1

Verdict: REQUEST_CHANGES

Blocking:
1. `BeaconReceiver.kt:81-83, 88-90`: an `IOException` ends the reader silently while it is still running. Every "nothing arrived" assertion (`LocalNetworkPermissionTest.kt:89`, `HostPeerTest.kt:77`, `LoopbackDiscoveryTest.kt:43, 130`) therefore passes regardless, and the claim "inbound: no error" is unproven. Keep the exception and rethrow it. Count answered queries only after the send.
2. Unnamed lambda parameters: `LoopbackDiscoveryTest.kt:124` and `CrossEmulatorTest.kt:38` (CODING_STYLE.md section 3).

Non-blocking:
- record the send outcome in the permission test;
- the record of the `8.8.8.8` probe;
- hold the lock during real discovery;
- the `IP_MULTICAST_ALL` caveat, which was passed on to WP-0.S2a;
- socket cleanup if `init` throws (a Phase 1 note);
- builder exceptions in spike code.

Verified against `results/`:
- the API 37 matrix;
- NAT;
- two emulators (the eth0 explanation is worded as a guess);
- the beacon contract;
- script cleanup;
- scope.

The style gate is clean and the androidTest APK builds.

## Engineer report, fix round 1 (summary)

- **Reader failures:** an `IOException` that arrives while the reader is running is kept and rethrown from `awaitDatagram` and `close()`. Answered queries are counted after the send.
- **Lambdas:** parameters are named.
- **Permission test:** it records the send outcome.
- **Lock:** a new test holds the lock during a real loopback.
- **README:** notes added.
- **Reruns:** all phases were rerun once per AVD, and all pass. API 19 and 37: loopback 12, local network 9, host 6.

## wdt-code-reviewer, round 2 (confirmation)

Verdict: APPROVE

- Reader failures can no longer make a "nothing arrived" assertion pass.
- The blocked runs still show the inbound traffic dropped silently.
- The `loopbackDelivered` field shows `send=...EPERM delivered=false` when blocked.

Non-blocking, left as is in spike code:
- `use { groupMemberReceiver -> }` is unused; `_ ->` is the better form.
- The old lock test name is still misleading.
