# Reviews: WP-1.1, Protocol v1 final

What changed:
- PROTOCOL.md is rewritten as the v1 contract, final for implementation. The protocol version stays 1. The architect freezes it at Gate G1.
- 37 JSON Schemas in `docs/protocol/schemas/`.
- `docs/protocol/vectors/README.md` (96 valid and 153 invalid schema cases, plus the reliability, `scenarios/` and `qr/` sets).
- D-76: protocol v1 contents, points 1 to 23.
- D-77: the test-only `core/conformance` module, which settles G1.
- Status notes on D-06, D-08, D-14, D-25, D-28, D-35, D-56, D-64, D-71 and D-73.

## wdt-security-reviewer (opus), round 1, 2026-12-22

VERDICT: REQUEST_CHANGES.

Blocking findings:
1. Transfers were looked up by `transferIdentifier` alone, which allowed cross-peer cancel, resume and collisions. Now everything is keyed by (peer fingerprint, `transferIdentifier`).
2. Open sessions survived trust revocation. A new "Trust changes" rule re-checks the trust store before each message and closes sessions at once.
3. There was no binding deadline for unknown sessions, so their slots could be held forever. Now there is a 10 s deadline.
4. An open pairing screen let strangers send offers on hidden or trusted-only devices. The row is now split.
5. A QR or manual host could be any IPv4 address, which meant a connection outside the local network. Now only 10/8, 172.16/12, 192.168/16 and 169.254/16 are accepted, on connect and on the listener (owner question Q-65).
6. The file size sum could overflow. Now a checked sum at or below 2^53-1 is required, with `limitExceeded`.

The 10 non-blocking findings and 3 threat notes were also fixed:
- QR takeover of an unanswered SAS attempt;
- the earlier trust restored when an attempt fails;
- the SAS required before `trustSender`;
- bidi characters and reserved names in 7.9;
- `openat`, `O_NOFOLLOW` and reparse-point rules in 7.8;
- trace `reason` limited to its enum values;
- log exclusions;
- discovery caps;
- `clipboardFilesRequest` rate limit;
- sanitized peer names;
- a mandatory lexical pass before decoding;
- trust from an offer covers transfers only (owner question Q-64);
- the accepted risks listed in section 10.

## wdt-security-reviewer (opus), round 2

VERDICT: APPROVE. There are no regressions.

Notes carried forward:
- The canonical-path check on Android shared storage depends on research item (b) before WP-1.4 and WP-1.6.
- The refused 100.64/10 and public-address LANs go into the docs as a known limitation.
- WP-1.2 adds a vector with a valid reason on the wrong trace event.

D-76 and D-77 being Accepted is not an owner-irreversible freeze. The v1 freeze happens at Gate G1.

## wdt-code-reviewer (opus), round 1

VERDICT: REQUEST_CHANGES. The 7.14 state machine was not implementable by two teams.

Blocking findings:
- No decision input.
- No transitions and no default reaction.
- Non-determinism: journal record fields, identifiers, jitter, clock, and the value sets.
- Vector formats for the session-layer items.
- `deviceHello` oversize handling.
- The connection-intent case.
- No QR grammar cases.

Five non-blocking findings.

## wdt-code-reviewer (opus), round 2 (WP round 3)

VERDICT: REQUEST_CHANGES. Five transition gaps remained:
- the commit in `deciding`;
- transfer `error` in the receiver;
- cancel in `waitingForSender` and `resuming`;
- `transferCompleted` in sender `resuming`;
- the acknowledged set at the last `resumeState` page.

## Escalation after three rounds (orchestrator rule 8)

The architect assessed that neither the brief nor any decision is wrong. The gaps were the residue of about 160 transition rows written in one round. 7.14 stays in PROTOCOL.md.

Follow-up: WP-1.2 encodes the tables as data and runs a completeness check in CI, so a missing row fails a build (FU-74).

The architect applied the five fixes. A self-check of every state against every input found further hang paths, and those were fixed too:
- pause and continue while waiting or resuming;
- free-space checks outside `paused`;
- port results lost across a disconnect, which risked a double publish;
- peer pause reasons at resume;
- pending completions at resume;
- a single `checkPartialEntries`.

## wdt-code-reviewer (opus), escalation verification

All five fixes were confirmed with the reviewer's transition script. The self-check rows are consistent with 7.3 to 7.6 and with I1, I2, I3 and I6.

One remaining blocking row: `waitingForSender` with `transferOffer` again could enter `receiving` while a pause was in force. The architect fixed it with the reviewer's exact wording and confirmed no other row enters `receiving` with a pause in force. The orchestrator confirmed the fix by grep (PROTOCOL.md 7.14 line 854).

The transition script is kept for WP-1.2 at `scratchpad/transitions-wp11-final.py`.
