# Reviews: WP-1.1b, protocol follow-up from the decoding and storage research

What changed:
- PROTOCOL.md 1.1: strict RFC 8259 JSON; quoted numbers and booleans are malformed.
- 1.3: the lexical pass covers unknown members, compares names after unescaping, owns the depth rule, and comes with pinned decoder settings and a strict UTF-8 decoder.
- 7.8: the `openat` chain applies to Linux and Windows. An Android rule gives a canonical-path check before every create, `Os.lstat` plus `O_CREAT|O_EXCL|O_NOFOLLOW` from API 21, and the write path per API range. SAF tree operations start at API 21.
- 12 more JSON rule vectors.
- A D-76 status note.
- ANDROID_PLATFORM_MATRIX write paths.
- CROSS_LANGUAGE_NETWORKING lexical-pass row.

## wdt-security-reviewer (opus), 2026-12-22

VERDICT: APPROVE, with a condition on the proposed test exception.

The Android rule is an acceptable replacement for the earlier 7.8 finding:
- The public API has no `openat`.
- No link can exist on shared storage (AOSP source cited in the research).
- The canonical check stays, and on API 19 `createNewFile` never replaces an existing file.
- The JSON changes strengthen the lexical pass.

Condition for skipping the 11 item 6 link cases on API 19: first try to create the link from test code only, with toolbox `ln -s` via `Runtime.exec` or hidden `libcore.io.Libcore.os.symlink`, in app-private storage. Only if neither works, record the skip in DECISIONS_NEEDED.md and link it from vectors/README.md item 6 (CLAUDE.md rule 8).

Non-blocking finding: an instrumented regression test on API 21+ and API 37 asserts that `Os.symlink` on shared storage fails.
