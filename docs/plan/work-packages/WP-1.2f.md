# WP-1.2f: Vectors for the FU-78 behaviours

- Owner agent: wdt-test-engineer
- Lane: E exclusive
- Path scope: `tools/vector-generator/`, `docs/protocol/vectors/` (scenarios, README, regenerated revision lines)
- Tags: protocol
- Depends on: WP-1.2e (e0af2ee); the architect's uncommitted PROTOCOL.md revision "2026-12-22, FU-78" and D-78 note (w), which are committed together with this WP.
- Size estimate: S

All work happens uncommitted in the main checkout on `v2.0.0-AI-agents`. You do not commit.

## Scope

Read the PROTOCOL.md revision "2026-12-22, FU-78", then:
1. 7.3 step 8 answers (`scenarios/answers.json`): after every answer that ends the exchange, expect the receiver's graceful close (`completed`). `resumeState`, the stored `accepted` decision and a new offer are the exceptions.
2. A user cancel of a pending clipboard request (`scenarios/clipboard.json`): the requester sends `transferCancel` `userRequested` with the request's `transferIdentifier` on the session that carried the request, then closes a `control` session opened for the request. A presence session stays open. A later offer for that request is declined, and a transfer already started is ended by the cancel. Add cases for both session kinds and for the started transfer.
3. `presenceStatus` (`scenarios/phoneAlerts.json` and every presence scenario): it is the first message on a presence session, before the phone alert messages. It is sent again only when `visibility` or `charging` changes, or the battery differs by 5 or more points from the value last sent. Add cases for a change of 4 points (no message) and of 5 points (message). `capabilitiesUpdate` is sent only when capabilities change.
4. A pairing session closed by a trust change gets only `error untrustedPeer` and the close, with no `pairingResult`. Confirm the existing vector.
5. Regenerate all files (the new `protocolRevision`), and document any new harness key in the README.

## Acceptance criteria

1. The four behaviours are each pinned by at least one case.
2. Regeneration is byte-identical, and `--check`, the unit tests and the style gate are clean.

Report in under 12 lines: CHANGED PATHS, counts, the existing vectors whose expected output changed, and commands.
