# WP-1.4b3 reviews

## Engineer report summary (wdt-android-engineer, 2026-12-29)

- 780 lines added, 175 deleted (limit 700). Overrun accepted by the orchestrator: `detekt.yml` 185, TestKit test 180, measurement test 125, 74 test renames.
- Scope 1 and 2: `ForbiddenMethodCall`, `ForbiddenSuperclass`, `ForbiddenSuppress` for all modules, plain detekt. "Only this caller" is one named rule instance per caller set with `excludes`. Hooks got their own signatures; the `allowed...Lengths` parameters became a builder hook `replacedLengths`; `usingSendKey` and `usingReceiveKey` are gone. `CryptoRulesDetektTest` plants 52 calls, all reported.
- Known limit: `ForbiddenSuppress` compares names exactly while the compiler ignores case. Both usual spellings are listed; mixed case, a constant as argument, an annotation alias and `style:ForbiddenMethodCall/<name>` get through, as does a hook call inside an allowed file.
- Scope 3: `shortDisplayForm` in `DeviceFingerprint` with a test.
- Scope 4: `app` `androidTest` takes the crypto tests as a jar (`deviceTestElements`); the allocation test stays on the JVM. API 19: 99 run (78 crypto), API 37: 88 run (78 crypto), 0 failed, 0 skipped.
- Scope 5: done with tests; survivor: usable again before `counter++` cannot be observed. Planted code defects 4 of 4 caught.
- Measured on the API 19 emulator (x86, debug APK, 5 passes): handshake of both sides 16-17 ms; 16 MiB encrypt 4.64-4.68 s, decrypt 4.61-4.75 s (about 3.4 MiB/s); 10,000 records of 1 byte 0.70-0.75 s and 12,930,024 allocated bytes. API 37: 68-76 ms, 0.77-1.15 s each way, 0.21-0.34 s and 13.8 MB.
- Checks: 365 tests, 0 failed, 0 skipped; static checks, four assemblies, `checkLicenses`, dex report and style gate clean.
- Incident: a timeout left `TransportCipherState.kt` mutated; restored, compared with `git diff`, full crypto tests and detekt passed afterwards.

## Code review (wdt-code-reviewer, opus, 2026-12-29): APPROVE

No blocking findings. Order in `TransportCipherState` right on every path, no mutation left in any main file, every item of scope 2 has a live rule (misspelled signatures fail the TestKit test), 78 of 79 crypto tests run on both emulators, 6 of 6 code mutants caught. Release content judged by class path only.

Non-blocking:
1. `android-emulator.yml:9-18`: push paths lack `android/core/crypto/**` and `android/core/protocol/**` (lane E: WP-0.5h).
2. `SasValues.kt:17` and `DerivedKeys.kt:20`: `wipedOnFailure` twice.
3. `HandshakeResult.kt:21`: `startSasExchange()` calls `SecureRandom()` outside the typed failure.
4. `detekt.yml`: seeding a `SecureRandom` through a `java.util.Random` reference is not reported.
5. `CryptoMeasurementTest.kt`: five passes of 16 MiB cost about 47 s in every API 19 run; the ciphers of the two record tests are never closed.
6. Suppression gaps: acceptable with review; a text check that main sources never contain `Suppress` would close all of them.

`replacedLengths`: simpler, no new risk in production.

## Security review (wdt-security-reviewer, opus, 2026-12-29): APPROVE

- The finding of WP-1.4b2 is closed: real stack overflows inside the cipher left it usable 0 of 126 (sending, before 60) and 0 of 120 (receiving); 18 injected Errors all disabled and wiped. The wipe itself can overflow, so a key can stay until `close()` (demand b of WP-1.4b2 covers it).
- `replacedLengths` cannot be reached from the wire. No test class on a release class path; the app does not depend on `core:crypto` yet, so repeat the dex check of the release APKs when it first does.
- N1 `detekt.yml`: other random generators are not reported (`kotlin.random.Random.nextBytes`, `Random(1)`, `java.util.Random()`, `ThreadLocalRandom`, `Math.random()`). Fixed in this WP, together with code review finding 4.
- N2 `X25519KeyPair.kt`: under a real stack overflow the wipe can overflow too. Accepted, no path for a peer.

Demands for WP-1.4c (a to e of WP-1.4b2 stay):
- f. The reader checks between two records whether the session has ended; a flood of ready records may never suspend the coroutine. Test: a stranger sends 1-byte Pings without pause, and the 10-second binding deadline, a trust removal and a user close each still end the session on time; Pings never extend the deadline.
- g. A Ping costs no log line, trace event, queue place or new coroutine; its Pong is left out when the outbound queue is full (D-93 point 5).
- h. N1 is in place before a token, identifier or nonce is drawn.

Threat model (FU-134, architect): about 264 KB/s of 1-byte records fill one core of the API 19 emulator, about 13 times cheaper for the attacker than full records. Memory stays bounded, no data at risk. Proposed: a line of accepted risk in PROTOCOL.md section 10, no limit now; WP-1.6 measures 4 such sessions on a real API 19 phone.

## Directions for the fix pass (orchestrator)

Code review 2 to 6 and N1 in one pass; code review 1 goes to WP-0.5h (lane E).

## Fix pass (2026-12-29), confirmed by the orchestrator in the code

- All findings fixed except the workflow paths (WP-0.5h). One `wipedOnFailure`; `startSasExchange()` fails typed; rule `otherGenerators` with 7 planted calls reported and `Random.nextInt` free; `CoreSuppressionTest` refuses any `Suppress` in `core/*/src/main`; one measurement pass.
- Accepted: `otherGenerators` excludes `core/simulation/.../SeededRandomSource.kt`, a seeded generator in a module that is not shipped.
- Not reported: `nextBytes` on a value typed `kotlin.random.Random`; left to review.
- 368 tests, 0 failed, 0 skipped; API 19: 100 tests, 0 failed, 0 skipped; style gate clean. API 37 was run before the fix pass only. About 910 lines added, 199 deleted.
